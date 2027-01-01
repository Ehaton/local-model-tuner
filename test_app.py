"""Checks that never touch the real settings, the running model or the internet.
Run: python test_app.py. To run the classes side by side, give each its own port: TEST_PORT=18451 python test_app.py Hub"""
import hashlib, importlib.util, json, os, re, shutil, struct, tempfile, threading, time, unittest, urllib.error, urllib.request
import sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
PORT = int(os.environ.get("TEST_PORT", 18448))
real = Path(__file__).with_name("models.example.ini")
tmp = Path(tempfile.mkdtemp()); shutil.copy(real, tmp / "models.ini")
os.environ["QWEN4_DIR"] = str(tmp); os.environ["TUNER_PORT"] = str(PORT); os.environ["QWEN4_PORT"] = "18498"
import app, catalog, hub
app.downloads = hub.Downloads(tmp / "downloads.json")
app.PRESETS = tmp / "presets.json"

def post(path, body, **h):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/{path}", json.dumps(body).encode(), {"X-Token": app.TOKEN, **h})
    try: return urllib.request.urlopen(r).status, {}
    except urllib.error.HTTPError as e: return e.code, json.load(e)

class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.srv = app.Server(("127.0.0.1", PORT), app.Handler); threading.Thread(target=c.srv.serve_forever, daemon=True).start()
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
        for kind in ("llama", "basalt"): self.assertIn(app.settings_doc(kind), Path(app.HERE / "README.md").read_text("utf-8"), "Run: python catalog.py")
    def test_ranges_reach_what_the_engine_takes(self):
        for v in ({"ctx-size": 1048576}, {"reasoning-budget": -1}, {"cache-ram": -1}, {"n-predict": -1}, {"threads": 128}, {"n-cpu-moe": 200}, {"presence-penalty": -2}, {"sleep-idle-seconds": -1}): self.assertEqual(app.clean(v), v)
        for v in ({"ctx-size": 2097152}, {"parallel": 0}, {"sleep-idle-seconds": 0}, {"threads": 0}, {"n-predict": 0}):
            with self.assertRaises(app.Problem): app.clean(v)
        for f in (*app.TUNED, *app.TUNED_BASALT):
            self.assertLessEqual(f.get("top", 0), f.get("max", 0), f["key"])
            if "choices" in f: self.assertEqual(f["choices"][-1], f["max"])
    def test_turning_on_needs_a_model(self):
        app.INI.write_text("[m]\nctx-size = 8192\n", "utf-8"); c, b = post("power", {"on": True}); self.assertEqual(c, 400); self.assertIn("Choose a model first", b["error"])
    def test_start_runs_the_script_when_there_is_no_task(self):
        done = mock.Mock(returncode=0)
        with mock.patch("app.subprocess.run", return_value=done) as run, mock.patch.object(app, "get"), mock.patch.object(app, "QWEN", Path("C:/it's here")): app.start_server()
        cmd = run.call_args[0][0][-1]; self.assertIn("else { & 'C:\\it''s here\\start-qwen4.ps1' -Port", cmd); self.assertIn("Start-ScheduledTask", cmd)
    def test_setup_scripts_hold_nothing_private(self):
        for f in ("setup.ps1", "AGENTS.md", "scripts/start-qwen4.ps1", "scripts/stop-qwen4.ps1"):
            self.assertNotRegex((app.HERE / f).read_text("utf-8"), r"192\.168\.|C:\\Users\\\w|\.ts\.net", f)
        self.assertIn("$basalt = ''", (app.HERE / "scripts/start-qwen4.ps1").read_text("utf-8"))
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
        with mock.patch.object(app, "BUILD", "newer"), mock.patch.object(app.Handler, "do_GET", lambda h: h.reply(200, {"app": app.FORMER, "build": "older"}) if h.path == "/api/ping" else h.reply(200, f'const TOKEN="{app.TOKEN}"', "text/html")):
            with mock.patch.dict(app.job, running=True): self.assertFalse(app.replace_older(), "busy, so it stays"); self.assertFalse(app.quitting.is_set())
            with mock.patch.object(app.downloads, "active", return_value=True): self.assertFalse(app.replace_older(), "downloading, so it stays")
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

class Basalt(unittest.TestCase):
    """The same app with engine.txt set to basalt."""
    @classmethod
    def setUpClass(c):
        c.dir = Path(tempfile.mkdtemp()); c.model = c.dir / "m.basalt"; c.model.write_text("x")
        c.keep = {k: getattr(app, k) for k in ("QWEN", "BACKUPS", "PRESETS", "LOG", "OUT_LOG")}
        app.QWEN, app.BACKUPS, app.PRESETS, app.LOG, app.OUT_LOG = c.dir, c.dir / "backups", c.dir / "presets.json", c.dir / "server.log", c.dir / "server.out.log"
        c.srv = app.Server(("127.0.0.1", PORT), app.Handler); threading.Thread(target=c.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(c):
        c.srv.shutdown(); c.srv.server_close(); shutil.rmtree(c.dir)
        for k, v in c.keep.items(): setattr(app, k, v)
        app.use("llama")
    def setUp(self):
        (self.dir / "engine.txt").write_text("basalt\r\n"); app.job.update(running=False, result=None); app.follow()
        doc = json.loads(Path(app.HERE / "basalt.example.json").read_text("utf-8")); doc["models"][0]["model"] = self.model.as_posix()
        app.INI.write_text(json.dumps(doc, indent=2) + "\n", "utf-8", newline="\n")
    wait = T.wait
    def test_engine_txt_decides(self):
        self.assertEqual((app.KIND, app.INI.name, app.EXE), ("basalt", "basalt.json", "basalt.exe"))
        (self.dir / "engine.txt").write_text("llama")
        with mock.patch.dict(app.job, running=True): app.follow(); self.assertEqual(app.KIND, "basalt", "not in the middle of a save")
        app.follow(); self.assertEqual(app.INI.name, "models.ini"); self.assertIn("n-cpu-moe", app.BY_KEY)
    def test_edit_changes_only_that_setting(self):
        t = app.read_ini()[1]; self.assertEqual(app.edit(t, {}), t)
        n = json.loads(app.edit(t, {"temperature": 0.5, "kv": None, "vram-reserve-mib": 2048})); old = json.loads(t)
        old["models"][0]["temperature"] = 0.5; del old["models"][0]["kv"]; old["models"][0]["vram-reserve-mib"] = 2048; self.assertEqual(n, old)
        self.assertEqual(app.model_id(t), "qwen4-35b-abliterated"); self.assertEqual(app.model_file(t), self.model)
    def test_every_editable_setting_survives_a_round_trip(self):
        def sample(f): return {"bool": False, "int": f.get("min", 3), "float": 0.5}.get(f["type"]) if f["type"] in ("bool", "int", "float") else f["choices"][-1] if f["type"] == "choice" else "x y=z;#"
        want = {f["key"]: sample(f) for f in app.FIELDS if not f.get("locked")}; bare = '{"models": [{}]}'
        self.assertEqual(app.values_of(app.edit(bare, want)), want); self.assertEqual(json.loads(app.edit(app.edit(bare, want), dict.fromkeys(want))), json.loads(bare))
    def test_fields_and_presets(self):
        self.assertGreater(len(app.FIELDS), 200); self.assertEqual({f["key"] for f in app.TUNED_BASALT} - set(app.BY_KEY), set())
        for p in app.BUILTIN.values(): app.clean(p["values"])
        for f in app.FIELDS: self.assertIn(f["group"], catalog.ORDER); self.assertTrue(f["help"] or f.get("locked"), f["key"])
        for k in ("port", "alias", "diag-rows", "idle-sleep"): self.assertTrue(app.BY_KEY[k].get("locked"), k)
        for k in ("prefill", "kv", "expert-cache"): self.assertFalse(app.BY_KEY[k].get("locked"), k)
    def test_bad_input_and_warnings(self):
        for v in ({"model": None}, {"model": "C:\\none.basalt"}, {"port": 1}, {"alias": "x"}, {"temp": 1}, {"temperature": 9}, {"max-running": 1.5}, {"terse": "on"}, {"script-filter": "maybe"}):
            with self.assertRaises(app.Problem): app.clean(v)
        with mock.patch.object(app, "server_state", return_value="off"):
            for v in ({"max-running": 2}, {"draft-log": "x.log"}, {"conversation-cache-disk-mib": 1024}): self.assertIn("Confirm", post("apply", {"values": v})[1]["error"])
        for v in ({"max-context": 1048576}, {"conversation-cache-mib": 65536}, {"max-running": 64}, {"rope-scaling": "yarn"}): self.assertEqual(app.clean(v), v)
        self.assertTrue(app.risky("rope-scaling", "yarn")); self.assertIn("vram-elastic", app.fitted_basalt())
        self.assertFalse(app.risky("max-running", 1) or app.risky("conversation-cache-disk-mib", 0) or app.risky("lptune", False) or app.risky("temperature", 1))
    def test_save_backup_and_restore(self):
        before = app.INI.read_bytes()
        with mock.patch.object(app, "server_state", return_value="off"):
            self.assertEqual(post("apply", {"values": {"temperature": 0.5}})[0], 200); self.assertTrue(self.wait()["ok"])
            b = app.list_backups()[0]; self.assertEqual((b["usable"], b["changes"]), (True, {"temperature": 0.9})); self.assertTrue(b["name"].startswith("basalt.json."))
            self.assertEqual(post("restore", {"name": b["name"]})[0], 200); self.assertTrue(self.wait()["ok"])
        self.assertEqual(app.INI.read_bytes(), before)
        (app.BACKUPS / "basalt.json.broken").write_text("{"); self.assertNotIn("basalt.json.broken", [b["name"] for b in app.list_backups()]); self.assertEqual(post("restore", {"name": "basalt.json.broken"})[0], 400)
    def test_basalt_checks_before_a_restart(self):
        before = app.INI.read_bytes(); bad = mock.Mock(returncode=1, stdout=json.dumps({"errors": [{"path": "--gpu", "message": "no such card"}]}))
        with mock.patch.multiple(app, ENGINE=self.dir, run=lambda *a, **k: bad, server_state=lambda m: "ready"):
            c, b = post("apply", {"values": {"gpu": "7"}})
        self.assertEqual(c, 400); self.assertIn("gpu: no such card", b["error"]); self.assertEqual(app.INI.read_bytes(), before); self.assertFalse(list(self.dir.glob("*.tmp")))
    def test_reading_while_saving(self):
        raw = app.INI.read_bytes(); stop = threading.Event(); bad = []
        def reader():
            while not stop.is_set():
                try: app.read_ini()
                except OSError as e: bad.append(e)
        ts = [threading.Thread(target=reader) for _ in range(3)]
        for t in ts: t.start()
        try:
            for _ in range(200): app.write_ini(raw)
        finally:
            stop.set()
            for t in ts: t.join()
        self.assertEqual(bad, [])
    def test_server_state(self):
        for h, want in (({"loaded": False}, "asleep"), ({"loading": True}, "loading"), ({"loaded": True}, "busy")):
            with mock.patch.object(app, "get", lambda p, *a: h if p == "/health" else [{"is_processing": True}]), mock.patch.object(app.socket, "create_connection"): self.assertEqual(app.server_state("m"), want)
    def test_page_and_own_presets(self):
        html = urllib.request.urlopen(f"http://127.0.0.1:{PORT}/").read().decode(); self.assertIn('"engine": "Basalt"', html); self.assertNotIn("__APP__", html)
        self.assertEqual(post("preset", {"name": "Mine", "values": {"temperature": 0.3}})[0], 200); self.assertIn("Mine", app.user_presets()); self.assertFalse((self.dir / "presets.json").exists())
    def test_real_checker(self):
        home = Path.home() / "basalt-ampere/engine/basalt-v0.12.0-ampere.2-windows-x64"
        if not home.exists(): self.skipTest("Basalt isn't on this PC")
        with mock.patch.object(app, "ENGINE", home):
            app.engine_check(app.INI.read_bytes())
            with self.assertRaises(app.Problem) as e: app.engine_check(app.edit(app.read_ini()[1], {"top-p": 7.5}).encode())
        self.assertIn("Basalt won't accept", str(e.exception))
    def test_log_reason_without_colours(self):
        app.OUT_LOG.write_text("\x1b[31m[server] error: out of memory\x1b[0m\n", "utf-8"); self.assertEqual(app.why(), "[server] error: out of memory")
    def test_switching_engines(self):
        shutil.copy(real, self.dir / "models.ini"); ready = {"basalt": True, "llama": True}; calls = []
        def load(_):
            calls.append(app.KIND)
            if self.fail and len(calls) == 1: raise app.Problem("The model wouldn't load.")
        with mock.patch.multiple(app, engines=lambda: ready, server_state=lambda m: "ready", stop_server=lambda: None, start_server=lambda: None, load_check=load), mock.patch("app.time.sleep"):
            self.fail = True; self.assertEqual(post("engine", {"to": "llama"})[0], 200); r = self.wait()
            self.assertFalse(r["ok"]); self.assertIn("Basalt is back", r["message"]); self.assertEqual((app.KIND, app.chosen(), calls), ("basalt", "basalt", ["llama", "basalt"]))
            self.fail = False; post("engine", {"to": "llama"}); self.assertTrue(self.wait()["ok"]); self.assertEqual((app.KIND, app.chosen()), ("llama", "llama"))
        for to in ("basalt", "llama", "other"): self.assertEqual(post("engine", {"to": to})[0], 400)     # not set up here, already in use, unknown
    def test_switching_needs_the_name_hermes_asks_for(self):
        (self.dir / "models.ini").write_text("[other]\nmodel = x\n")
        with mock.patch.multiple(app, engines=lambda: {"llama": True}, server_state=lambda m: "off"): self.assertIn("Hermes asks for", post("engine", {"to": "llama"})[1]["error"])
        self.assertEqual(app.chosen(), "basalt")
    def test_another_kind_of_model_drops_fitted_settings(self):
        fams = [dict(id="Qwen4-35B-A3B", maxContext=1048576, recommend={"kv": ["int8"]}), dict(id="Tiny-1B", maxContext=65536, recommend={"kv": ["fp8"]})]
        now = {"model": "C:/m/Qwen4-35B-A3B-x.basalt", "kv": "int8", "prefill": "8192", "max-context": 131072}
        with mock.patch.object(app, "families", return_value=fams):
            for want, model in ((1048576, "Qwen4-35B-A3B-x"), (65536, "Tiny-1B-y"), (1048576, "Unknown-9B")): app.too_long({"model": f"C:/m/{model}.basalt", "max-context": want})
            app.too_long({"model": "C:/m/Tiny-1B-y.basalt", "max-context": 262144, "rope-scaling": "yarn"})
            with self.assertRaises(app.Problem): app.too_long({"model": "C:/m/Tiny-1B-y.basalt", "max-context": 131072})
            self.assertEqual(app.switch_to(dict(engine="basalt", name="Tiny-1B-NVFP4.basalt", path="C:/m/t.basalt"), now, None), {"model": "C:/m/t.basalt", "kv": "fp8", "prefill": None, "max-context": 65536})
            self.assertEqual(app.switch_to(dict(engine="basalt", name="Qwen4-35B-A3B-y.basalt", path="C:/m/y.basalt"), now, None), {"model": "C:/m/y.basalt"})
    def test_live_readings(self):
        d = {"live": {"tok_s": 212.5, "phase": "thinking", "kv": {"used_tokens": 5, "capacity_tokens": 9}}, "hardware": {"gpus": [{"mem_used": 3 << 20, "mem_total": 9 << 20, "temp": 50}]}, "requests": [{"id": "r", "secret": "x"}]}
        with mock.patch.object(app, "get", return_value=d): v = app.live("m", "busy")
        self.assertEqual((v["speed"], v["used"], v["gpu"]), (212.5, 5, {"used": 3, "total": 9})); self.assertNotIn("secret", v["recent"][0])
        with mock.patch.object(app, "get", side_effect=OSError): self.assertIsNone(app.live("m", "busy"))
        with mock.patch.object(app, "get") as g: self.assertIsNone(app.live("m", "asleep")); g.assert_not_called()

class Hub(unittest.TestCase):
    """Downloads, against a pretend Hugging Face on this PC."""
    BODY = os.urandom(3_000_000); SHA = hashlib.sha256(BODY).hexdigest()
    @classmethod
    def setUpClass(c):
        c.cuts, c.ranges = [], []
        class H(BaseHTTPRequestHandler):
            def log_message(s, *a): pass
            def do_GET(s):
                if s.path.startswith("/away"): s.send_response(302); s.send_header("Location", "http://evil.example/x"); s.end_headers(); return
                at = int((s.headers.get("Range") or "bytes=0-")[6:-1]); c.ranges.append(at); s.send_response(206 if at else 200); s.send_header("Content-Length", str(len(c.BODY) - at)); s.end_headers()
                s.wfile.write(c.BODY[at:c.cuts.pop(0)] if c.cuts else c.BODY[at:])
        c.srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=c.srv.serve_forever, daemon=True).start()
        c.patch = mock.patch.object(hub, "HUB", f"http://127.0.0.1:{c.srv.server_port}"); c.patch.start()
    @classmethod
    def tearDownClass(c): c.patch.stop(); c.srv.shutdown(); c.srv.server_close()
    def setUp(self): self.dir = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.dir); self.d = hub.Downloads(self.dir / "d.json"); self.ranges.clear(); self.cuts.clear()
    def pick(self, sha=None, size=None, name="m.gguf"): return hub.variants([dict(path=name, size=size or len(self.BODY), sha=sha or self.SHA)])
    def test_addresses(self):
        for t, want in {"https://huggingface.co/a/b": ("a/b", "main", ""), "hf.co/a/b/tree/dev/sub": ("a/b", "dev", "sub"), "https://huggingface.co/a/b/blob/main/x/y.gguf?download=true": ("a/b", "main", "x/y.gguf"),
                        " a/b.c-1 ": ("a/b.c-1", "main", ""), "hf download a/b f.basalt --local-dir models": ("a/b", "main", "f.basalt")}.items(): self.assertEqual(hub.parse(t), want, t)
        for t in ("", "a", "https://evil.com/a/b", "https://huggingface.co.evil.com/a/b", "https://huggingface.co/datasets/a/b", "../..", "a/..", "file:///c:/x"):
            with self.assertRaises(hub.HubError, msg=t): hub.parse(t)
    def test_only_models_are_offered_and_parts_belong_together(self):
        f = lambda p, sha="s": dict(path=p, size=5, sha=sha)
        got = hub.variants([f("run.py"), f("x.exe"), f("q/M-00002-of-00002.gguf"), f("q/M-00001-of-00002.gguf"), f("half-00001-of-00002.gguf"), f("B-01.basalt"), f("B-02.basalt"), f("B2-02.basalt"), f("nosha.gguf", ""), f("mmproj-F16.gguf"), f("..\\up.gguf")])
        self.assertEqual({v["name"]: (len(v["files"]), v["engine"], v["reader"]) for v in got}, {"M.gguf": (2, "llama", False), "B.basalt": (2, "basalt", False), "mmproj-F16.gguf": (1, "llama", True)})
    def test_dropped_connection_carries_on(self):
        self.cuts[:] = [1_000_000]
        with mock.patch.object(self.d.stop, "wait", return_value=False): self.d.add("a/b", "r", self.pick(), self.dir); self.d.thread.join(20)
        self.assertEqual((self.dir / "m.gguf").read_bytes(), self.BODY); self.assertEqual(self.ranges, [0, 1_000_000]); self.assertEqual(self.d.items, {}); self.assertFalse(list(self.dir.glob("*.part")))
        with self.assertRaisesRegex(hub.HubError, "already have"): self.d.add("a/b", "r", self.pick(), self.dir)
    def test_resume_after_the_app_closed(self):
        with mock.patch.object(hub.threading.Thread, "start"): self.d.add("a/b", "r", self.pick(), self.dir)
        (self.dir / "m.gguf.part").write_bytes(self.BODY[:7]); again = hub.Downloads(self.dir / "d.json"); s = again.state()[0]; self.assertEqual((s["state"], s["done"]), ("paused", 7))
        again.resume(s["id"]); again.thread.join(20); self.assertEqual(self.ranges, [7]); self.assertEqual((self.dir / "m.gguf").read_bytes(), self.BODY)
    def test_damaged_file_never_gets_its_name(self):
        self.d.add("a/b", "r", self.pick(sha="0" * 64), self.dir); self.d.thread.join(20)
        s = self.d.state()[0]; self.assertEqual((s["state"], s["done"]), ("failed", 0)); self.assertIn("damaged", s["error"]); self.assertEqual([p.name for p in self.dir.iterdir()], ["d.json"])
        self.d.discard(s["id"]); self.assertEqual(self.d.state(), [])
    def test_disk_space_and_other_files(self):
        with self.assertRaisesRegex(hub.HubError, "disk space"): self.d.add("a/b", "r", self.pick(size=1 << 60), self.dir)
        self.assertEqual(self.d.items, {}); (self.dir / "m.gguf").write_text("mine")
        with self.assertRaisesRegex(hub.HubError, "different file"): self.d.add("a/b", "r", self.pick(), self.dir)
        self.assertEqual((self.dir / "m.gguf").read_text(), "mine")
    def test_never_follows_a_redirect_elsewhere(self):
        with self.assertRaisesRegex(hub.HubError, "unknown server"): hub.fetch("/away")
        self.assertTrue(hub.trusted("https://us.aws.cdn.hf.co/x")); self.assertFalse(hub.trusted("http://cdn.hf.co/x") or hub.trusted("https://hf.co.evil.com/x"))
    def test_library_reads_gguf(self):
        t = lambda s: struct.pack("<Q", len(s)) + s
        head = b"GGUF" + struct.pack("<IQQ", 3, 0, 3) + t(b"general.architecture") + struct.pack("<I", 8) + t(b"abc") + t(b"general.tags") + struct.pack("<IIQ", 9, 8, 1) + t(b"x") + t(b"abc.context_length") + struct.pack("<II", 4, 4096)
        (self.dir / "M-00001-of-00002.gguf").write_bytes(head); (self.dir / "N-00001-of-00002.gguf").write_bytes(head); (self.dir / "M-00002-of-00002.gguf").write_bytes(b"12"); (self.dir / "mmproj-BF16.gguf").write_bytes(b"1"); (self.dir / "x.gguf.part").write_bytes(b"1"); (self.dir / "bad.basalt").write_bytes(b"1")
        got = hub.library([self.dir, self.dir / "none"]); self.assertEqual([m["name"] for m in got], ["bad.basalt", "M.gguf"])
        self.assertEqual((got[1]["arch"], got[1]["context"], got[1]["size"], Path(got[1]["reader"]).name), ("abc", 4096, len(head) + 2, "mmproj-BF16.gguf"))
    def test_only_what_was_looked_up_can_be_downloaded(self):
        for b in ({}, {"repo": "a/b", "rev": "x", "ids": ["m.gguf"]}):
            with self.assertRaisesRegex(app.Problem, "Look up"): app.do_download(b)
        with self.assertRaises(app.Problem): app.do_transfer({"do": "erase"})
if __name__ == "__main__": unittest.main()
