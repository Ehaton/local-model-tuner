"""Qwen4 Settings: a small local app for changing models.ini safely. Standard library only.

Listens on 127.0.0.1 and closes itself a few minutes after its window is closed.
Every save is backed up first, and undone if the model no longer loads.
"""
import ctypes, hashlib, json, os, re, secrets, socket, subprocess, sys, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
QWEN = Path(os.environ.get("QWEN4_DIR", Path.home() / "qwen4"))
INI, BACKUPS, PRESETS = QWEN / "models.ini", QWEN / "backups", HERE / "presets.json"
PORT = int(os.environ.get("TUNER_PORT", 18437))
API = "http://127.0.0.1:18435"
TASK = "Qwen4 for Hermes"
TOKEN = secrets.token_urlsafe(24)
NOWIN = 0x08000000
IDLE_EXIT = 240

# One list drives the page, the checks and what may be written to models.ini.
FIELDS = [
    dict(key="n-cpu-moe", group="Speed and memory", name="Layers kept in system RAM", type="int", min=0, max=40, step=1, slider=True,
         help="Lower is faster but uses more graphics memory: about 0.5 GB per layer. Raise it if other apps need the card."),
    dict(key="ctx-size", group="Speed and memory", name="Context length", type="int", min=8192, max=262144, step=1024, unit="tokens",
         choices=[32768, 65536, 98304, 131072],
         help="How much the model can hold at once. Hermes expects 131,072. If you go lower, change it in Hermes too, or long chats will fail."),
    dict(key="cache-ram", group="Speed and memory", name="Prompt cache", type="int", min=0, max=8192, step=256, unit="MB",
         help="Lets agents take turns without rereading their whole chat. Uses system RAM. 0 turns it off."),
    dict(key="spec-draft-n-max", group="Speed and memory", name="Tokens guessed ahead", type="int", min=1, max=4, step=1, slider=True,
         help="The model guesses this many tokens, then checks them. 3 was no faster than 2 on this PC."),
    dict(key="threads", group="Speed and memory", name="Processor threads", type="int", min=1, max=20, step=1,
         help="Used for the layers kept in system RAM. 6 matches this PC's fast cores."),
    dict(key="sleep-idle-seconds", group="Speed and memory", name="Free the card after", type="int", min=60, max=86400, step=60, unit="seconds idle",
         help="The next message then takes about 20 seconds longer, while the model loads."),
    dict(key="temp", group="Answers", name="Temperature", type="float", min=0, max=2, step=0.05, slider=True,
         help="Higher gives more varied answers, lower more predictable ones. Qwen suggests 1.0 with thinking, 0.7 without."),
    dict(key="top-p", group="Answers", name="Top P", type="float", min=0.05, max=1, step=0.01, slider=True,
         help="Leaves out unlikely words. Qwen suggests 0.95 with thinking, 0.8 without."),
    dict(key="top-k", group="Answers", name="Top K", type="int", min=0, max=200, step=1,
         help="Picks from this many likely words. Qwen suggests 20. 0 means no limit."),
    dict(key="min-p", group="Answers", name="Min P", type="float", min=0, max=1, step=0.01,
         help="Drops words far less likely than the best one. Qwen suggests 0."),
    dict(key="presence-penalty", group="Answers", name="Presence penalty", type="float", min=0, max=2, step=0.1, slider=True,
         help="Discourages repetition. Qwen suggests 0 with thinking. High values can mix languages."),
    dict(key="reasoning-budget", group="Limits", name="Thinking limit", type="int", min=0, max=65536, step=512, unit="tokens",
         help="Thinking stops here and the answer starts. 0 turns thinking off."),
    dict(key="n-predict", group="Limits", name="Longest reply", type="int", min=256, max=131072, step=256, unit="tokens",
         help="Counts thinking and answer together, so keep it above the thinking limit."),
    dict(key="image-max-tokens", group="Limits", name="Picture detail", type="int", min=256, max=16384, step=256, unit="tokens",
         help="Higher reads small text better but takes longer and uses more graphics memory."),
]
BY_KEY = {f["key"]: f for f in FIELDS}
BUILTIN = {
    "Recommended": {"about": "Tested on this PC on 29 Dec 2026", "values": {
        "n-cpu-moe": 12, "ctx-size": 131072, "cache-ram": 2048, "spec-draft-n-max": 2, "threads": 6, "sleep-idle-seconds": 900,
        "temp": 1.0, "top-p": 0.95, "top-k": 20, "min-p": 0, "presence-penalty": 0,
        "reasoning-budget": 8192, "n-predict": 32768, "image-max-tokens": 4096}},
    "Fastest": {"about": "A little quicker, but leaves under 1 GB of graphics memory", "values": {"n-cpu-moe": 11}},
    "Share the card": {"about": "Frees about 3 GB for other apps, and is slower", "values": {"n-cpu-moe": 18}},
}
lock = threading.Lock()
job = {"running": False, "title": "", "step": "", "result": None}
last_seen = time.time()


class Problem(Exception):
    def __init__(self, msg, code=400, busy=False):
        super().__init__(msg); self.code, self.busy = code, busy


# ---------- models.ini ----------
def line_re(key):
    return re.compile(rf"(?m)^({re.escape(key)}[ \t]*=[ \t]*)([^\r\n]*)")

def read_ini():
    raw = INI.read_bytes()
    return raw, raw.decode("utf-8-sig")

def values_of(text):
    out = {}
    for f in FIELDS:
        m = line_re(f["key"]).search(text)
        if m:
            try: out[f["key"]] = (int if f["type"] == "int" else float)(m[2].strip())
            except ValueError: pass
    return out

def model_id(text):
    m = re.search(r"(?m)^\[([^\]\r\n]+)\]", text)
    return m[1] if m else ""

def model_file(text):
    m = line_re("model").search(text)
    return Path(m[2].strip()) if m else None

def clean(values):
    if not isinstance(values, dict): raise Problem("No settings were sent.")
    out = {}
    for k, v in values.items():
        f = BY_KEY.get(k)
        if not f: raise Problem(f"{k} can't be changed here.")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v: raise Problem(f"{f['name']} needs a number.")
        if f["type"] == "int":
            if v != int(v): raise Problem(f"{f['name']} needs a whole number.")
            v = int(v)
        if not f["min"] <= v <= f["max"]: raise Problem(f"{f['name']} must be from {f['min']:,} to {f['max']:,}.")
        out[k] = round(v, 4) if f["type"] == "float" else v
    return out

def edit(text, values):
    nl = "\r\n" if "\r\n" in text else "\n"
    for k, v in values.items():
        v = f"{v:g}" if isinstance(v, float) else str(v)
        rx = line_re(k)
        text = rx.sub(lambda m: m[1] + v, text, count=1) if rx.search(text) else text.rstrip() + f"{nl}{k} = {v}{nl}"
    return text

def write_ini(raw):
    tmp = INI.with_suffix(".ini.tmp")
    tmp.write_bytes(raw); os.replace(tmp, INI)

def backup(raw):
    BACKUPS.mkdir(exist_ok=True)
    stem = f"models.ini.{time.strftime('%Y%m%d-%H%M%S')}-before-app"
    p, n = BACKUPS / stem, 2
    while p.exists(): p, n = BACKUPS / f"{stem}-{n}", n + 1
    p.write_bytes(raw)

def usable(text):
    """A backup must use a model file that exists and offer the model name Hermes asks for."""
    f = model_file(text)
    return bool(f and f.exists()) and model_id(text) == model_id(read_ini()[1])

def list_backups():
    out = []
    dated = lambda p: (m[0] if (m := re.search(r"\d{8}-\d{6}", p.name)) else "", p.name)
    for p in sorted(BACKUPS.glob("models.ini*"), key=dated, reverse=True)[:30]:
        try: text = p.read_bytes().decode("utf-8-sig")
        except (OSError, UnicodeDecodeError): continue
        out.append(dict(name=p.name, usable=usable(text), values=values_of(text)))
    return out


# ---------- this PC and the Qwen4 server ----------
def run(*args, timeout=30):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN)

def ps(cmd, timeout=60):
    return run("powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd, timeout=timeout)

def gpu():
    try:
        u, t = run("nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits", timeout=8).stdout.strip().splitlines()[0].split(",")
        return dict(used=int(u), total=int(t))
    except Exception: return None

class MemStatus(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "avail", "ctotal", "cavail", "vt", "va", "ve")]

def ram():
    m = MemStatus(); m.len = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return dict(total=m.total >> 20, free=m.avail >> 20, commit_free=m.cavail >> 20)

def get(path, timeout=3):
    with urllib.request.urlopen(API + path, timeout=timeout) as r: return json.load(r)

def chat(mid, text, max_tokens, timeout=180, **kw):
    body = dict(model=mid, messages=[{"role": "user", "content": text}], max_tokens=max_tokens, **kw)
    req = urllib.request.Request(API + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)

def server_state(mid):
    """off, asleep, loading, ready, busy or failed. Never wakes the model."""
    try:   # Windows takes over 2 seconds to report a closed port, so give up sooner
        socket.create_connection(("127.0.0.1", 18435), 0.4).close()
        models = get("/models")["data"]
    except Exception: return "off"
    st = next((m.get("status", {}) for m in models if m["id"] == mid), {})
    v = st.get("value", "unloaded")
    if v == "loading": return "loading"
    if v != "loaded": return "failed" if st.get("failed") else "asleep"
    try:
        slots = get(f"/slots?model={mid}&autoload=false")
        return "busy" if any(s.get("is_processing") for s in slots) else "ready"
    except Exception: return "ready"

def stop_server(): ps(f"& '{QWEN / 'stop-qwen4.ps1'}'")

def start_server():
    r = ps(f"Start-ScheduledTask -TaskName '{TASK}' -ErrorAction Stop")
    if r.returncode: raise Problem("Windows couldn't start the Qwen4 task.")
    for _ in range(60):
        try: get("/health", 2); return
        except Exception: time.sleep(1)
    raise Problem("Qwen4 didn't start within a minute.")

def load_check(mid):
    try: r = chat(mid, "Reply with OK.", 16, reasoning_effort="none")
    except urllib.error.HTTPError as e: raise Problem(f"The model wouldn't load ({e.code}).")
    except Exception as e: raise Problem(f"The model didn't answer ({type(e).__name__}).")
    if not r.get("choices"): raise Problem("The model gave no answer.")


# ---------- jobs ----------
def step(s): job["step"] = s

def start_job(title, fn):
    with lock:
        if job["running"]: raise Problem("Something else is still running. Wait for it to finish.", 409)
        job.update(running=True, title=title, step="Starting", result=None)
    def go():
        try: res = dict(ok=True, **fn())
        except Problem as e: res = dict(ok=False, message=str(e))
        except Exception as e: res = dict(ok=False, message=f"Something went wrong: {type(e).__name__}: {e}")
        job.update(running=False, step="", result=res)
    threading.Thread(target=go).start()

def install(new, old, mid, was_on):
    """Write new settings. If Qwen4 was on, restart it, check the model loads, and go back if not."""
    step("Backing up"); backup(old); write_ini(new)
    if not was_on: return dict(message="Saved. Qwen4 is off, so this applies when you turn it on.")
    try:
        step("Restarting Qwen4"); stop_server(); time.sleep(2); start_server()
        step("Loading the model, about 20 seconds"); load_check(mid)
    except Exception as e:
        step("That didn't work. Putting the old settings back")
        write_ini(old); stop_server(); time.sleep(2)
        try: start_server(); load_check(mid)
        except Exception as e2: raise Problem(f"{e} The old settings are back in the file, but Qwen4 still isn't answering: {e2}")
        raise Problem(f"{e} Your old settings are back and working.")
    g = gpu(); free = g and g["total"] - g["used"]
    if free is not None and free < 800:
        return dict(message=f"Saved and working, but only {free} MB of graphics memory is free. Other apps could slow it down.", warn=True)
    return dict(message="Saved. Qwen4 restarted and is answering.")

def guard(force, expected=None):
    raw, text = read_ini()
    if expected and hashlib.sha256(raw).hexdigest() != expected:
        raise Problem("models.ini was changed by something else. The page now shows the latest values.", 409)
    mid = model_id(text); st = server_state(mid)
    if st in ("busy", "loading") and not force: raise Problem("Qwen4 is in use. Restarting now would cut that off.", 409, busy=True)
    return raw, text, mid, st

def do_apply(b):
    vals = clean(b.get("values"))
    raw, text, mid, st = guard(b.get("force"), b.get("hash"))
    merged = {**values_of(text), **vals}
    if merged.get("n-predict", 1 << 30) <= merged.get("reasoning-budget", 0):
        raise Problem("Longest reply must be higher than the thinking limit, or there's no room for an answer.")
    new = (b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + edit(text, vals).encode()
    if new == raw: raise Problem("Nothing has changed.")
    start_job("Saving settings", lambda: install(new, raw, mid, st != "off"))

def do_restore(b):
    p = BACKUPS / Path(str(b.get("name", ""))).name
    if not p.name.startswith("models.ini") or not p.is_file(): raise Problem("That backup isn't there any more.")
    new = p.read_bytes()
    if not usable(new.decode("utf-8-sig")): raise Problem("That backup is for a different model, or its file is gone.")
    raw, _, _, st = guard(b.get("force"))
    if new == raw: raise Problem("That backup is the same as your current settings.")
    start_job("Restoring settings", lambda: install(new, raw, model_id(new.decode("utf-8-sig")), st != "off"))

def do_power(b):
    if b.get("on"):
        def on(): step("Starting Qwen4"); start_server(); return dict(message="Qwen4 is on. The model loads with the first message.")
        start_job("Turning on", on)
    else:
        guard(b.get("force"))
        def off(): step("Turning off"); stop_server(); return dict(message="Qwen4 is off. Hermes can't use it until you turn it on.")
        start_job("Turning off", off)

def do_test(_):
    _, _, mid, st = guard(False)
    if st == "off": raise Problem("Turn Qwen4 on first.")
    def go():
        step("Loading the model"); load_check(mid)
        rates, read = [], 0
        for i in (0, 1, 2):   # run 0 warms up: the first one after a load is slower
            step(f"Writing test {i} of 2" if i else "Warming up")
            t = chat(mid, "Write a Python class for an LRU cache with TTL, with docstrings and a short usage example.", 600, seed=i, reasoning_effort="none")["timings"]
            if i: rates.append(t["predicted_per_second"])
        step("Reading test")
        notes = f"Run {time.time()}.\n" + "\n".join(f"Note {i}: host h{i*7%991} runs service {i*13%9973} on port {1000+i*17%8999}." for i in range(300))
        read = chat(mid, notes + "\nReply with OK.", 8, reasoning_effort="none")["timings"]["prompt_per_second"]
        g = gpu()
        return dict(message=f"Writes {sum(rates)/2:.0f} and reads {read:,.0f} tokens per second.",
                    speed=dict(write=round(sum(rates) / 2, 1), read=round(read), free=g and g["total"] - g["used"], at=time.strftime("%H:%M"), values=values_of(read_ini()[1])))
    start_job("Speed test", go)

def user_presets():
    try: return json.loads(PRESETS.read_text("utf-8"))
    except (OSError, ValueError): return {}

def do_preset(b):
    name = str(b.get("name", "")).strip()[:40]
    if not name: raise Problem("Give the preset a name.")
    if name in BUILTIN: raise Problem("That name belongs to a built-in preset.")
    with lock:
        p = user_presets()
        if b.get("delete"): p.pop(name, None)
        else: p[name] = dict(about=f"Saved {time.strftime('%d %b %Y')}", values=clean(b.get("values")))
        tmp = PRESETS.with_suffix(".tmp"); tmp.write_text(json.dumps(p, indent=2), "utf-8"); os.replace(tmp, PRESETS)

ACTIONS = {"apply": do_apply, "restore": do_restore, "power": do_power, "test": do_test, "preset": do_preset}

def state():
    raw, text = read_ini(); mid = model_id(text)
    return dict(model=mid, server=server_state(mid), gpu=gpu(), ram=ram(), values=values_of(text), hash=hashlib.sha256(raw).hexdigest(), job=dict(job),
                backups=list_backups(), presets=[dict(name=n, builtin=True, **p) for n, p in BUILTIN.items()] + [dict(name=n, **p) for n, p in user_presets().items()])


# ---------- web ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def reply(self, code, body, kind="application/json"):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(code)
        for k, v in {"Content-Type": kind + "; charset=utf-8", "Content-Length": len(data), "Cache-Control": "no-store", "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff",
                     "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"}.items(): self.send_header(k, str(v))
        self.end_headers(); self.wfile.write(data)
    def allowed(self):
        # The Host check stops a website from reaching this app through a trick DNS name.
        global last_seen
        if self.headers.get("Host") not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"): self.reply(403, {"error": "Not allowed."}); return False
        last_seen = time.time(); return True
    def do_GET(self):
        if not self.allowed(): return
        if self.path == "/":
            page = (HERE / "index.html").read_text("utf-8")
            return self.reply(200, page.replace("__TOKEN__", TOKEN).replace("__FIELDS__", json.dumps(FIELDS)), "text/html")
        if self.path == "/api/ping": return self.reply(200, {"app": "qwen4-tuner"})
        if self.path == "/api/state":
            try: return self.reply(200, state())
            except Exception as e: return self.reply(500, {"error": f"Couldn't read the settings: {e}"})
        self.reply(404, {"error": "Not found."})
    def do_POST(self):
        if not self.allowed(): return
        if not secrets.compare_digest(self.headers.get("X-Token", "").encode(), TOKEN.encode()): return self.reply(403, {"error": "This window is out of date. Close it and open the app again."})
        fn = ACTIONS.get(self.path.removeprefix("/api/"))
        if not fn: return self.reply(404, {"error": "Not found."})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 65536: raise Problem("That's too much data.", 413)
            b = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(b, dict): raise Problem("Unexpected data.")
            fn(b); self.reply(200, {"ok": True})
        except Problem as e: self.reply(e.code, {"error": str(e), "busy": e.busy})
        except ValueError: self.reply(400, {"error": "Unexpected data."})
        except Exception as e: self.reply(500, {"error": f"Something went wrong: {type(e).__name__}"})

class Server(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

def open_window():
    url = f"http://127.0.0.1:{PORT}/"
    for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", "")):
        edge = Path(base) / "Microsoft/Edge/Application/msedge.exe"
        if edge.exists(): subprocess.Popen([str(edge), f"--app={url}", "--window-size=1080,900"]); return
    os.startfile(url)

def main():
    show = "--no-window" not in sys.argv
    try: srv = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        if show: open_window()   # already running
        return
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    if show: open_window()
    while job["running"] or time.time() - last_seen < IDLE_EXIT: time.sleep(2)

if __name__ == "__main__": main()
