"""Checks that never touch the real settings or the Qwen4 server. Run: python test_app.py"""
import json, os, shutil, tempfile, threading, unittest, urllib.error, urllib.request
from pathlib import Path
from unittest import mock
real = Path(__file__).with_name("models.example.ini")
tmp = Path(tempfile.mkdtemp()); shutil.copy(real, tmp / "models.ini")
os.environ["QWEN4_DIR"] = str(tmp); os.environ["TUNER_PORT"] = "18448"
import app
app.PRESETS = tmp / "presets.json"

def post(path, body, **h):
    r = urllib.request.Request(f"http://127.0.0.1:18448/api/{path}", json.dumps(body).encode(), {"X-Token": app.TOKEN, **h})
    try: return urllib.request.urlopen(r).status, {}
    except urllib.error.HTTPError as e: return e.code, json.load(e)

class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.srv = app.Server(("127.0.0.1", 18448), app.Handler); threading.Thread(target=c.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(c): c.srv.shutdown(); c.srv.server_close(); shutil.rmtree(tmp)
    def setUp(self): shutil.copy(real, app.INI); app.job.update(running=False, result=None)
    def wait(self):
        while app.job["running"]: pass
        return app.job["result"]
    def test_edit_changes_only_that_line(self):
        _, t = app.read_ini(); n = app.edit(t, {"temp": 0.65, "n-cpu-moe": 17})
        diff = [(a, b) for a, b in zip(t.splitlines(), n.splitlines()) if a != b]
        self.assertEqual(len(t.splitlines()), len(n.splitlines())); self.assertEqual(len(diff), 2)
        self.assertEqual(app.values_of(n)["temp"], 0.65); self.assertEqual(app.model_file(n), app.model_file(t))
    def test_same_values_change_nothing(self):
        _, t = app.read_ini(); self.assertEqual(app.values_of(app.edit(t, app.values_of(t))), app.values_of(t))
    def test_every_field_and_preset_is_valid(self):
        self.assertEqual(set(app.values_of(app.read_ini()[1])), set(app.BY_KEY))
        for p in app.BUILTIN.values(): app.clean(p["values"])
    def test_bad_input(self):
        for v in ({"model": 1}, {"parallel": 2}, {"temp": 9}, {"temp": "1\nmodel=x"}, {"n-cpu-moe": 1.5}, {"temp": float("nan")}, {"temp": True}):
            with self.assertRaises(app.Problem): app.clean(v)
    def test_access(self):
        self.assertEqual(post("apply", {}, **{"X-Token": "wrong"})[0], 403)
        self.assertEqual(post("apply", {}, Host="evil.example")[0], 403)
        self.assertEqual(post("restore", {"name": "..\\models.ini"})[0], 400)
    def test_save_when_off(self):
        with mock.patch.object(app, "server_state", return_value="off"):
            self.assertEqual(post("apply", {"values": {"temp": 0.5}})[0], 200); self.assertTrue(self.wait()["ok"])
        self.assertEqual(app.values_of(app.read_ini()[1])["temp"], 0.5); self.assertTrue(list(app.BACKUPS.glob("*-before-app*")))
    def test_busy_and_stale(self):
        with mock.patch.object(app, "server_state", return_value="busy"):
            c, b = post("apply", {"values": {"temp": 0.5}}); self.assertEqual((c, b["busy"]), (409, True))
        self.assertEqual(post("apply", {"values": {"temp": 0.5}, "hash": "old"})[0], 409)
    def test_other_model_cannot_be_restored(self):
        app.BACKUPS.mkdir(exist_ok=True); t = app.read_ini()[1]
        (app.BACKUPS / "models.ini.other").write_text(t.replace(f"[{app.model_id(t)}]", "[other]"), "utf-8")
        self.assertEqual(post("restore", {"name": "models.ini.other"})[0], 400)
    def test_failed_load_goes_back(self):
        before = app.INI.read_bytes(); calls = []
        def load(_):
            calls.append(1)
            if len(calls) == 1: raise app.Problem("The model wouldn't load.")
        with mock.patch.multiple(app, server_state=lambda m: "ready", stop_server=lambda: None, start_server=lambda: None, load_check=load), mock.patch("app.time.sleep"):
            post("apply", {"values": {"n-cpu-moe": 0}}); r = self.wait()
        self.assertFalse(r["ok"]); self.assertIn("back and working", r["message"]); self.assertEqual(app.INI.read_bytes(), before)
if __name__ == "__main__": unittest.main()
