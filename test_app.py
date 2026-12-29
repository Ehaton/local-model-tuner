"""Checks that never touch the real settings or the Qwen4 server. Run: python test_app.py"""
import importlib.util, json, os, re, shutil, tempfile, threading, unittest, urllib.error, urllib.request
import sys
from pathlib import Path
from unittest import mock
real = Path(__file__).with_name("models.example.ini")
tmp = Path(tempfile.mkdtemp()); shutil.copy(real, tmp / "models.ini")
os.environ["QWEN4_DIR"] = str(tmp); os.environ["TUNER_PORT"] = "18448"; os.environ["QWEN4_PORT"] = "18498"
import app, catalog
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
        have = app.values_of(app.read_ini()[1])
        self.assertLessEqual({f["key"] for f in app.TUNED}, set(have)); self.assertLessEqual({f["key"] for f in app.TUNED}, set(app.BY_KEY))
        for p in app.BUILTIN.values(): app.clean(p["values"])
    def test_bad_input(self):
        for v in ({"model": 1}, {"model": None}, {"model": "C:\\none.gguf"}, {"nope": 2}, {"port": "1"}, {"api-key": "x"}, {"samplers": "top_k;top_p"}, {"tags": "a#b"}, {"tags": "a\nmodel=x"}, {"fit": "maybe"}, {"jinja": 1}, {"temp": 9}, {"temp": "1\nmodel=x"}, {"n-cpu-moe": 1.5}, {"temp": float("nan")}, {"temp": True}):
            with self.assertRaises(app.Problem): app.clean(v)
    def test_every_option_in_the_help_is_listed(self):
        raw = [l for l in catalog.SNAPSHOT.read_text("utf-8").splitlines() if re.match(r"--?[A-Za-z]", l)]
        self.assertEqual(len(app.FIELDS), len(raw)); self.assertGreater(len(raw), 250)
        for l in raw:
            for name in re.findall(r"(?<![\w-])--([a-z][\w.-]*)", l[:40] if len(l) > 40 and not l[38:40].strip() else l): self.assertIn(name, app.ALIAS)
        for f in app.FIELDS: self.assertTrue(f["help"] or f.get("locked"), f["key"]); self.assertIn(f["group"], catalog.ORDER)
    def test_every_editable_setting_survives_a_round_trip(self):
        def sample(f): return {"bool": False, "flag": True, "int": f.get("min", 3), "float": 0.5}.get(f["type"]) if f["type"] in ("bool", "flag", "int", "float") else f["choices"][-1] if f["type"] == "choice" else "x y=z"
        want = {f["key"]: sample(f) for f in app.FIELDS if not f.get("locked")}
        self.assertEqual(app.values_of(app.edit("[m]\n", want)), want)
        self.assertEqual(app.edit(app.edit("[m]\n", want), dict.fromkeys(want)), "[m]\n")
    def test_other_names_and_sections(self):
        t = "[*]\ntemp = 0.1\n[m]\nc = 4096 ; short name\nno-warmup = true\nLLAMA_ARG_TOP_K = 5\n\n[other]\ntemp = 0.2\n"
        self.assertEqual(app.values_of(t), {"ctx-size": 4096, "warmup": False, "top-k": 5}); self.assertEqual(app.model_id(t), "m")
        n = app.edit(t, {"ctx-size": 8192, "warmup": True, "top-k": None, "temp": 0.7})
        self.assertEqual(n, "[*]\ntemp = 0.1\n[m]\nc = 8192 ; short name\nno-warmup = off\ntemp = 0.7\n\n[other]\ntemp = 0.2\n")
    def test_warnings_must_be_confirmed(self):
        for v in ({"parallel": 2}, {"tools": "all"}, {"cors-origins": None}, {"hf-repo": "a/b"}):
            with mock.patch.object(app, "server_state", return_value="off"):
                c, b = post("apply", {"values": v}); self.assertEqual(c, 400); self.assertIn("Confirm", b["error"])
        with mock.patch.object(app, "server_state", return_value="off"): self.assertEqual(post("apply", {"values": {"parallel": 2}, "accept": True})[0], 200); self.wait()
        self.assertFalse(catalog.risky("parallel", 1) or catalog.risky("cors-origins", "localhost") or catalog.risky("tools", None))
    def test_readme_tables_are_current(self):
        with mock.patch.object(app, "FIELDS", app.build_fields(None)[0]): doc = app.settings_doc()
        self.assertIn(doc, Path(app.HERE / "README.md").read_text("utf-8"), "Run: python catalog.py")
    def test_reason_comes_from_the_log(self):
        app.LOG.write_text("0.1 I loading\n0.2 E error while handling argument \"--x\": bad\n", "utf-8"); self.assertIn("handling argument", app.why())
    def test_hermes_backend(self):
        class Router:
            get = post = lambda self, path: (lambda f: f)
        with mock.patch.dict(sys.modules, {"fastapi": mock.Mock(APIRouter=Router)}):
            spec = importlib.util.spec_from_file_location("plugin_api", app.HERE / "hermes-plugin/dashboard/plugin_api.py"); api = importlib.util.module_from_spec(spec); spec.loader.exec_module(api)
        api.URL = f"http://127.0.0.1:{app.PORT}"
        api.HERE = Path(app.QWEN); (api.HERE / "app.json").write_text(json.dumps({"app": str(app.HERE / "app.py"), "python": sys.executable}))
        html = api.page()["html"]
        self.assertNotIn(app.TOKEN, html); self.assertIn('const TOKEN=""', html); self.assertIn("Content-Security-Policy", html)
        self.assertEqual(api.state()["d"]["model"], app.model_id(app.read_ini()[1]))
        self.assertEqual(api.action("nope", {}), {"ok": False, "d": {"error": "Not found."}})
        api._token = "from-before-a-restart"; r = api.action("apply", {"values": {"temp": 9}})
        self.assertFalse(r["ok"]); self.assertNotIn("out of date", r["d"]["error"]); self.assertEqual(api._token, app.TOKEN)
        self.assertEqual(api._running(), app.build())
        api.URL = "http://127.0.0.1:9"; api.HERE = Path(app.QWEN) / "nowhere"
        self.assertIn("install-hermes-plugin.ps1", api.state()["lost"])
        self.assertFalse({k for k in api.KEEP if "KEY" in k or "TOKEN" in k or k.startswith(("HERMES", "PYTHON"))})
    def test_a_newer_copy_replaces_an_older_one(self):
        self.assertFalse(app.replace_older(), "same files, so it stays")
        with mock.patch.object(app, "BUILD", "newer"), mock.patch.object(app.Handler, "do_GET", lambda h: h.reply(200, {"app": "qwen4-tuner", "build": "older"}) if h.path == "/api/ping" else h.reply(200, f'const TOKEN="{app.TOKEN}"', "text/html")):
            with mock.patch.dict(app.job, running=True): self.assertFalse(app.replace_older(), "busy, so it stays"); self.assertFalse(app.quitting.is_set())
            self.assertTrue(app.replace_older()); self.assertTrue(app.quitting.is_set()); app.quitting.clear()
        self.assertEqual(post("quit", {}, **{"X-Token": "wrong"})[0], 403); self.assertFalse(app.quitting.is_set())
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
        self.assertFalse(r["ok"]); self.assertIn("back and working", r["message"]); self.assertTrue(r["next"]); self.assertEqual(app.job["steps"][-1], app.UNDO); self.assertEqual(app.INI.read_bytes(), before)
if __name__ == "__main__": unittest.main()
