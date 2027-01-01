"""Local Model Tuner: a small local app for tuning, switching and downloading local models safely. Standard library only.

engine.txt in the model folder (%USERPROFILE%\\qwen4) says which engine runs: Basalt (basalt.json) or llama.cpp (models.ini).

Listens on 127.0.0.1 and closes itself a few minutes after its window is closed.
Every save is backed up first, and undone if the model no longer loads.
"""
import ctypes, hashlib, json, os, re, secrets, socket, subprocess, sys, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import catalog, hub

HERE = Path(__file__).resolve().parent
QWEN = Path(os.environ.get("QWEN4_DIR", Path.home() / "qwen4"))   # the scripts, the scheduled task and Hermes' backup use this folder, so it keeps its name
BACKUPS, PRESETS = QWEN / "backups", HERE / "presets.json"
LOG, OUT_LOG = QWEN / "server.log", QWEN / "server.out.log"   # Basalt writes to both
PORT = int(os.environ.get("TUNER_PORT", 18437))
API_PORT = int(os.environ.get("QWEN4_PORT", 18435))
API = f"http://127.0.0.1:{API_PORT}"
TASK = os.environ.get("QWEN4_TASK", "Qwen4 for Hermes")   # without that task, or if empty: run start-qwen4.ps1 directly
TOKEN = secrets.token_urlsafe(24)
NOWIN = 0x08000000
IDLE_EXIT = 240
downloads = hub.Downloads(HERE / "downloads.json")

# Friendlier names, advice and ranges for the settings that matter most here. Every other setting comes from catalog.py.
# A range is what the engine accepts, not what suits one PC or model. "top" ends a slider earlier, "bad" holds values the engine refuses.
M = 1048576
CONTEXTS = [4096, 8192, 16384, 32768, 65536, 98304, 131072, 196608, 262144, 393216, 524288, 786432, M]
TUNED = [
    dict(key="n-cpu-moe", main=True, name="Layers kept in system RAM", min=0, max=999, top=100, step=1, slider=True,
         help="Lower is faster but uses more graphics memory: about 0.5 GB per layer. Raise it if other apps need the card."),
    dict(key="ctx-size", main=True, name="Context length", min=512, max=M, step=1024, unit="tokens", choices=CONTEXTS,
         help="How much the model can hold at once. Longer uses more memory, and each model has its own limit. Hermes has its own context length: keep it at or below this one, or long chats will fail."),
    dict(key="reasoning-budget", main=True, name="Thinking limit", min=-1, max=M, step=512, unit="tokens",
         help="Thinking stops here and the answer starts. 0 turns thinking off, -1 means no limit."),
    dict(key="temp", main=True, name="Temperature", min=0, max=5, top=2, step=0.05, slider=True,
         help="Higher gives more varied answers, lower more predictable ones. Qwen suggests 1.0 with thinking, 0.7 without."),
    dict(key="sleep-idle-seconds", main=True, name="Free the card after", min=-1, max=2592000, bad=[0], step=60, unit="seconds idle",
         help="The next message then takes longer, while the model loads. -1 never frees it."),
    dict(key="cache-ram", name="Prompt cache", min=-1, max=M, step=256, unit="MB",
         help="Lets agents take turns without rereading their whole chat. Uses system RAM. 0 turns it off, -1 means no limit."),
    dict(key="spec-draft-n-max", name="Tokens guessed ahead", min=1, max=64, top=16, step=1, slider=True,
         help="The model guesses this many tokens, then checks them. 2 or 3 suits most models. More helps only when the guesses are good."),
    dict(key="threads", name="Processor threads", min=-1, max=1024, bad=[0], step=1,
         help="Used for the layers kept in system RAM. Your processor's number of fast cores is a good start. -1 lets llama.cpp choose."),
    dict(key="top-p", name="Top P", min=0.01, max=1, step=0.01, slider=True,
         help="Leaves out unlikely words. Qwen suggests 0.95 with thinking, 0.8 without."),
    dict(key="top-k", name="Top K", min=0, max=1000000, step=1,
         help="Picks from this many likely words. Qwen suggests 20. 0 means no limit."),
    dict(key="min-p", name="Min P", min=0, max=1, step=0.01,
         help="Drops words far less likely than the best one. Qwen suggests 0."),
    dict(key="presence-penalty", name="Presence penalty", min=-2, max=2, step=0.1, slider=True,
         help="Discourages repetition. Qwen suggests 0 with thinking. High values can mix languages."),
    dict(key="n-predict", name="Longest reply", min=-1, max=M, bad=[0], step=256, unit="tokens",
         help="Counts thinking and answer together, so keep it above the thinking limit. -1 means no limit."),
    dict(key="image-max-tokens", name="Picture detail", min=1, max=65536, step=256, unit="tokens",
         help="Higher reads small text better but takes longer and uses more graphics memory."),
    dict(key="parallel", name="Chats at once", min=-1, max=256, bad=[0], step=1, help="How many replies the model writes at the same time. They share the context length. -1 lets llama.cpp choose."),
]
TUNED_BASALT = [
    dict(key="vram-reserve-mib", main=True, name="Graphics memory kept free", min=0, max=98304, step=256, unit="MiB",
         help="Basalt fills the rest of the card with the model. Raise this if other apps need the card. Answers then get slower."),
    dict(key="max-context", main=True, name="Context length", min=512, max=M, step=1024, unit="tokens", choices=CONTEXTS,
         help="How much the model can hold at once. Longer uses more memory, and each model has its own limit. Hermes has its own context length: keep it at or below this one, or long chats will fail."),
    dict(key="reasoning-budget-tokens", main=True, name="Thinking limit", min=0, max=M, step=512, unit="tokens",
         help="Thinking stops here and the answer starts. 0 means no limit."),
    dict(key="temperature", main=True, name="Temperature", min=0, max=5, top=2, step=0.05, slider=True,
         help="Higher gives more varied answers, lower more predictable ones. Hermes can send its own value instead."),
    dict(key="idle-unload", main=True, name="Free the card after", min=1, max=2592000, step=60, unit="seconds idle",
         help="The next message then takes longer, while the model loads. Leave it empty to never free it."),
    dict(key="prefill", name="Prompt chunk", ideas=["auto", "2048", "4096", "8192"], help="How many tokens are read at a time. 8192 read long chats fastest on an RTX 3090."),
    dict(key="kv", name="Chat memory format", ideas=["int8", "nvfp4", "fp16"],
         help="How the context is stored on the card. Smaller formats leave room for a longer one: int8 takes about half of fp16, nvfp4 about a quarter. Not every model can use every format."),
    dict(key="resident-budget-gib", name="Model parts kept in RAM", type="float", min=0, max=1024, step=0.5, unit="GiB",
         help="More can speed up writing, but leaves less RAM for other apps."),
    dict(key="conversation-cache-mib", name="Chat cache in RAM", min=0, max=M, step=256, unit="MiB",
         help="Lets agents take turns without rereading their whole chat. 0 turns it off."),
    dict(key="conversation-cache-disk-mib", name="Chat cache on the SSD", min=0, max=4 * M, step=1024, unit="MiB",
         help="Holds the chats that don't fit in RAM, so agents resume in about a second. 0 turns it off."),
    dict(key="top-p", name="Top P", min=0.01, max=1, step=0.01, slider=True, help="Leaves out unlikely words."),
    dict(key="top-k", name="Top K", min=0, max=1000000, step=1, help="Picks from this many likely words. 0 means no limit."),
    dict(key="min-p", name="Min P", min=0, max=1, step=0.01, help="Drops words far less likely than the best one."),
    dict(key="presence-penalty", name="Presence penalty", min=-2, max=2, step=0.1, slider=True, help="Discourages repetition. High values can mix languages."),
    dict(key="max-running", name="Chats at once", min=1, max=64, step=1, help="How many replies the model writes at the same time. The others wait their turn."),
]
NOT_FILES = {"log-file", "lookup-cache-dynamic", "tts-lang"}   # made by llama.cpp, or not a file at all

def build_fields(engine, kind="llama"):
    mine = TUNED_BASALT if kind == "basalt" else TUNED
    found, live = catalog.load_basalt(engine) if kind == "basalt" else catalog.load(engine)
    tuned = {f["key"]: f for f in mine}
    out = [{**o, **({"more": o["help"]} if o["key"] in tuned else {}), **tuned.get(o["key"], {})} for o in found]
    rank = {f["key"]: i for i, f in enumerate(mine)}
    return sorted(out, key=lambda f: (catalog.ORDER.index(f["group"]), "locked" in f, rank.get(f["key"], 99))), live

BUILTIN_BASALT = {
    "Recommended": {"about": "Tested on an RTX 3090 on 30 Dec 2026", "speed": "About 300", "memory": "23.5 GB at most", "values": {
        "max-context": 131072, "vram-reserve-mib": None, "resident-budget-gib": 1, "prefill": "8192", "conversation-cache-mib": 1536, "conversation-cache-disk-mib": 8192,
        "idle-unload": 900, "temperature": 0.9, "top-p": 0.95, "top-k": 20, "min-p": 0, "presence-penalty": 0, "reasoning-budget-tokens": 4096}},
    "Share the card": {"about": "Frees graphics memory for other apps", "speed": "About 260", "memory": "About 2.5 GB less", "values": {"vram-reserve-mib": 4096}},
}
BUILTIN_LLAMA = {
    "Recommended": {"about": "Tested on an RTX 3090 on 29 Dec 2026", "speed": "71 to 85", "memory": "23.4 GB at most", "values": {
        "n-cpu-moe": 12, "ctx-size": 131072, "cache-ram": 2048, "spec-draft-n-max": 2, "threads": 6, "sleep-idle-seconds": 900,
        "temp": 1.0, "top-p": 0.95, "top-k": 20, "min-p": 0, "presence-penalty": 0,
        "reasoning-budget": 8192, "n-predict": 32768, "image-max-tokens": 4096}},
    "Fastest": {"about": "Leaves under 1 GB of graphics memory", "speed": "85 to 92", "memory": "23.9 GB at most", "values": {"n-cpu-moe": 11}},
    "Share the card": {"about": "Frees about 3 GB for other apps", "speed": "About 66", "memory": "About 3 GB less", "values": {"n-cpu-moe": 18}},
}

def chosen():
    """The engine named in engine.txt. Without that file it's llama.cpp, as in start-qwen4.ps1."""
    try: return "basalt" if (QWEN / "engine.txt").read_text("utf-8-sig").strip().lower() == "basalt" else "llama"
    except (OSError, ValueError): return "llama"

def basalt_home():
    """Basalt's folder, as written in start-qwen4.ps1."""
    try: m = re.search(r"'([A-Za-z]:\\[^'\r\n]*basalt[^'\r\n]*)'", (QWEN / "start-qwen4.ps1").read_text("utf-8-sig"), re.I)
    except (OSError, ValueError): return None
    return Path(m[1]) if m and (Path(m[1]) / "bin" / "basalt.exe").is_file() else None

def use(kind):
    """Point everything at one engine: its file, its settings and its presets."""
    global KIND, NAME, INI, ENGINE, EXE, FIELDS, LIVE_LIST, BY_KEY, ALIAS, NEGATIVE, BUILTIN
    basalt = kind == "basalt"; engine = basalt_home() if basalt else QWEN / "engine" / "llama-server.exe"
    # One list drives the page, the checks and what may be written to the settings file. It takes a moment to read, so read it before changing anything.
    fields, live = build_fields(engine, kind)
    KIND, ENGINE, FIELDS, LIVE_LIST = kind, engine, fields, live
    NAME, INI, EXE = ("Basalt", QWEN / "basalt.json", "basalt.exe") if basalt else ("llama.cpp", QWEN / "models.ini", "llama-server.exe")
    BY_KEY = {f["key"]: f for f in FIELDS}
    ALIAS = {a: f["key"] for f in FIELDS for a in (f["key"], *f["aliases"])}
    NEGATIVE = {n for f in FIELDS for n in f["neg"]}
    BUILTIN = BUILTIN_BASALT if basalt else BUILTIN_LLAMA

use(chosen())
lock = threading.Lock()
job = {"running": False, "title": "", "step": "", "steps": [], "started": 0, "ended": 0, "usual": 0, "result": None}
last_seen = time.time()


class Problem(Exception):
    def __init__(self, msg, code=400, busy=False, **more):
        super().__init__(msg); self.code, self.busy, self.more = code, busy, more


def follow():
    """Switch along when engine.txt changes, but never in the middle of a save."""
    with lock:
        if not job["running"] and (k := chosen()) != KIND: use(k)


# ---------- basalt.json ----------
def entry(doc):
    """The first real model. Entries with a base are adapters on top of one."""
    found = next((m for m in doc["models"] if "base" not in m), None) if isinstance(doc, dict) and isinstance(doc.get("models"), list) else None
    if not isinstance(found, dict): raise ValueError("basalt.json has no model")
    return found

def from_json(f, v):
    if f["type"] == "bool" and isinstance(v, bool): return v
    if f["type"] in ("int", "float"):
        if isinstance(v, str):
            try: v = float(v)
            except ValueError: return v
        return int(v) if isinstance(v, float) and v == int(v) else v
    return ",".join(map(str, v)) if isinstance(v, list) else v if isinstance(v, str) else json.dumps(v)

def edit_json(text, values):
    doc = json.loads(text); m = entry(doc)
    for k, v in values.items():
        if v is None: m.pop(k, None)
        else: m[k] = {"true": True, "false": False}.get(v, v) if isinstance(v, str) and BY_KEY[k]["type"] == "text" else v
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"

def engine_check(raw):
    """Let Basalt itself read the new file before anything restarts."""
    if KIND != "basalt" or not ENGINE: return
    tmp = INI.with_suffix(".check.tmp"); tmp.write_bytes(raw)
    try:
        r = run(str(ENGINE / "bin" / EXE), "config", "check", str(tmp), "--json")
        if r.returncode: raise Problem("Basalt won't accept this. " + " ".join(f"{e['path'].lstrip('-')}: {e['message']}." for e in json.loads(r.stdout)["errors"])[:400])
    except (OSError, ValueError, KeyError, subprocess.SubprocessError): raise Problem("Basalt couldn't check the new settings, so nothing was saved.")
    finally: tmp.unlink(missing_ok=True)


# ---------- models.ini ----------
LINE = re.compile(r"^([ \t]*)([A-Za-z_][\w.-]*)([ \t]*=[ \t]*)([^\r\n;#]*?)([ \t]*(?:[;#][^\r\n]*)?)(\r?\n?)$")
YES, NO = {"on", "enabled", "true", "1"}, {"off", "disabled", "false", "0"}   # the words llama.cpp accepts

def patiently(fn):
    """Windows refuses to open or replace a file at the instant something else has it, so try again for a moment."""
    for _ in range(20):
        try: return fn()
        except PermissionError: time.sleep(0.05)
    return fn()

def read_ini():
    raw = patiently(INI.read_bytes)
    return raw, raw.decode("utf-8-sig")

def model_lines(text):
    """(all lines, where the first model's section starts, where it ends). [*] holds shared defaults, so it is skipped."""
    lines = text.splitlines(keepends=True); start, end = None, len(lines)
    for i, l in enumerate(lines):
        if m := re.match(r"[ \t]*\[[ \t]*([^\]\r\n]+?)[ \t]*\]", l):
            if start is not None: end = i; break
            if m[1] != "*": start = i + 1
    return (lines, start, end) if start is not None else (lines, 0, len(lines))

def to_value(f, name, word):
    if f["type"] in ("bool", "flag"):
        on = word.lower() in YES
        if not on and word.lower() not in NO: return word
        return on != (name in NEGATIVE)
    try: return int(word) if f["type"] == "int" else float(word) if f["type"] == "float" else word
    except ValueError: return word

def values_of(text):
    if KIND == "basalt": return {k: from_json(BY_KEY[k], v) for k, v in entry(json.loads(text)).items() if k in BY_KEY and not BY_KEY[k].get("locked")}
    lines, a, b = model_lines(text); found = {}
    for l in lines[a:b]:
        m = LINE.match(l)
        # llama.cpp keeps the alphabetically last name if one setting appears under two names
        if m and m[2] in ALIAS and m[4] and m[2] >= found.get(ALIAS[m[2]], ("",))[0]: found[ALIAS[m[2]]] = (m[2], m[4])
    return {k: to_value(BY_KEY[k], *v) for k, v in found.items() if not BY_KEY[k].get("locked")}

def model_id(text):
    if KIND == "basalt": return str(entry(json.loads(text)).get("alias", ""))
    return next((m[1] for m in re.finditer(r"(?m)^[ \t]*\[[ \t]*([^\]\r\n]+?)[ \t]*\]", text) if m[1] != "*"), "")

def model_file(text):
    p = values_of(text).get("model")
    return Path(p) if p else None

def clean(values):
    """Check values from the page. None means: take it out of the file and use the engine's own default."""
    if not isinstance(values, dict): raise Problem("No settings were sent.")
    out = {}
    for k, v in values.items():
        f = BY_KEY.get(k)
        if not f: raise Problem(f"{k} isn't a setting this version of {NAME} knows.")
        name = f["name"]
        if f.get("locked"): raise Problem(f"{name} can't be changed here. {f['locked']}")
        if v is None:
            if k == "model": raise Problem("The model file can't be left empty.")
        elif f["type"] in ("bool", "flag"):
            if not isinstance(v, bool): raise Problem(f"{name} needs to be on or off.")
            if f["type"] == "flag" and not v: v = None      # no "off" form: leaving it out is off
        elif f["type"] in ("int", "float"):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or abs(v) > 1e12: raise Problem(f"{name} needs a number.")
            if f["type"] == "int":
                if v != int(v): raise Problem(f"{name} needs a whole number.")
                v = int(v)
            else: v = round(v, 6)
            lo, hi = f.get("min", -1e12), f.get("max", 1e12)
            if not lo <= v <= hi: raise Problem(f"{name} must be from {lo:,} to {hi:,}.")
            if v in f.get("bad", ()): raise Problem(f"{name} can't be {v}.")
        else:
            v = v.strip() if isinstance(v, str) else ""
            if not v or len(v) > 4000: raise Problem(f"{name} needs some text.")
            if re.search(r"[\x00-\x1f\x7f]", v): raise Problem(f"{name} must fit on one line.")
            if KIND == "llama" and re.search(r"[;#]", v):
                raise Problem(f"{name} can't contain ; or #, because llama.cpp ignores everything after them." + (" Use Sampler seq instead." if k == "samplers" else ""))
            if f["type"] == "choice" and v not in f["choices"]: raise Problem(f"{name} must be one of: {', '.join(f['choices'])}.")
            if (re.fullmatch(r"FNAME|FILE|JINJA_TEMPLATE_FILE", f["hint"]) or k == "model") and k != "draft-log" and k not in NOT_FILES and not (Path(v).is_absolute() and Path(v).is_file()):
                raise Problem(f"{name}: that file doesn't exist. Use its full path.")
        out[k] = v
    return out

def edit(text, values):
    """Change only the lines for these settings. Comments, order and everything else stay."""
    if KIND == "basalt": return edit_json(text, values)
    nl = "\r\n" if "\r\n" in text else "\n"
    lines, a, b = model_lines(text); left = dict(values); out = []
    for l in lines[a:b]:
        m = LINE.match(l); k = ALIAS.get(m[2]) if m else None
        if k not in values: out.append(l); continue
        v = values[k]; left.pop(k, None)
        if v is None: continue
        if isinstance(v, bool): v = v != (m[2] in NEGATIVE)
        out.append(m[1] + m[2] + m[3] + as_text(v) + m[5] + m[6])
    new = [f"{k} = {as_text(v)}{nl}" for k, v in left.items() if v is not None]
    if new:
        at = len(out)
        while at and not out[at - 1].strip(): at -= 1
        if at and not out[at - 1].endswith("\n"): out[at - 1] += nl
        elif not at and a and not lines[a - 1].endswith("\n"): lines[a - 1] += nl
        out[at:at] = new
    return "".join(lines[:a] + out + lines[b:])

def as_text(v):
    return ("on" if v else "off") if isinstance(v, bool) else f"{v:g}" if isinstance(v, float) else str(v)

def write_ini(raw):
    tmp = INI.with_name(INI.name + ".tmp")
    tmp.write_bytes(raw); patiently(lambda: os.replace(tmp, INI))

def backup(raw):
    BACKUPS.mkdir(exist_ok=True)
    stem = f"{INI.name}.{time.strftime('%Y%m%d-%H%M%S')}-before-app"
    p, n = BACKUPS / stem, 2
    while p.exists(): p, n = BACKUPS / f"{stem}-{n}", n + 1
    p.write_bytes(raw)

def usable(text):
    """A backup must use a model file that exists and offer the model name Hermes asks for."""
    try: f = model_file(text); return bool(f and f.exists()) and model_id(text) == model_id(read_ini()[1])
    except ValueError: return False

def list_backups():
    out, now = [], values_of(read_ini()[1])
    dated = lambda p: (m[0] if (m := re.search(r"\d{8}-\d{6}", p.name)) else "", p.name)
    for p in sorted(BACKUPS.glob(INI.name + "*"), key=dated, reverse=True)[:30]:
        try: text = p.read_bytes().decode("utf-8-sig"); then, ok = values_of(text), usable(text)
        except (OSError, ValueError): continue
        out.append(dict(name=p.name, usable=ok,
                        changes={k: then.get(k) for k in {*now, *then} if now.get(k) != then.get(k)} if ok else {}))
    return out


# ---------- this PC and the engine ----------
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
        socket.create_connection(("127.0.0.1", API_PORT), 0.4).close()
        if KIND == "basalt": h = get("/health"); st = {"value": "loading" if h.get("loading") else "loaded" if h.get("loaded") else "unloaded"}
        else: st = next((m.get("status", {}) for m in get("/models")["data"] if m["id"] == mid), {})
    except Exception: return "off"
    v = st.get("value", "unloaded")
    if v == "loading": return "loading"
    if v != "loaded": return "failed" if st.get("failed") else "asleep"
    try:
        slots = get(f"/slots?model={mid}&autoload=false")
        return "busy" if any(s.get("is_processing") for s in slots) else "ready"
    except Exception: return "ready"

def live(mid, st):
    """What the engine is doing right now: speed, context in use, recent answers. Only reads, so it never wakes the model."""
    global _count
    try:
        if st in ("off", "asleep", "failed"): return None
        if KIND == "basalt":
            d = get("/metrics"); now, kv = d.get("live") or {}, (d.get("live") or {}).get("kv") or {}
            card = ((d.get("hardware") or {}).get("gpus") or [{}])[0]
            return dict(speed=now.get("tok_s") or 0, phase=now.get("phase") or now.get("state") or "", used=kv.get("used_tokens") or 0, room=kv.get("capacity_tokens") or 0, queued=now.get("queued") or 0,
                        best=((d.get("best") or {}).get("decode") or {}).get("tok_s"), gpu=dict(used=card["mem_used"] >> 20, total=card["mem_total"] >> 20) if card.get("mem_total") else None,
                        temp=card.get("temp"), recent=[{k: r.get(k) for k in ("id", "time", "finish", "prompt_tokens", "reused", "output_tokens", "decode_tok_s", "ttft_s")} for r in (d.get("requests") or [])[:8]])
        slots = get(f"/slots?model={mid}&autoload=false") if st == "busy" else []; s = next((x for x in slots if x.get("is_processing")), None)
        if not s: _count = None; return None
        n = s.get("next_token"); n = (n[0] if isinstance(n, list) else n or {}).get("n_decoded", 0); t = time.monotonic(); old, _count = _count, (s.get("id_task"), n, t)
        return dict(speed=round((n - old[1]) / (t - old[2]), 1) if old and old[0] == _count[0] and t - old[2] > .2 and n >= old[1] else 0, phase="", used=0, room=s.get("n_ctx") or 0, queued=0, best=None, gpu=None, temp=None, recent=[])
    except Exception: return None
_count = None

def quoted(path): return "'" + str(path).replace("'", "''") + "'"
def stop_server(): ps(f"& {quoted(QWEN / 'stop-qwen4.ps1')}")

def alive():
    try: return EXE in run("tasklist", "/FI", f"IMAGENAME eq {EXE}", "/NH", timeout=10).stdout
    except Exception: return True

def start_server():
    script = QWEN / "start-qwen4.ps1"
    cmd = f"& {quoted(script)} -Port {API_PORT}"
    if TASK: cmd = f"if (Get-ScheduledTask -TaskName '{TASK}' -ErrorAction SilentlyContinue) {{ try {{ Start-ScheduledTask -TaskName '{TASK}' -ErrorAction Stop }} catch {{ exit 9 }} }} else {{ {cmd} }}"
    # No pipes here: the engine would inherit them, and this would wait until it stops.
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90, creationflags=NOWIN)
    if r.returncode == 9: raise Problem("Windows couldn't start the task that runs the model.")
    for i in range(60):
        try: get("/health", 2); return
        except Exception: time.sleep(1)
        if i > 5 and i % 3 == 0 and not alive(): break
    raise Problem(f"{NAME} stopped while starting.", detail=why())

def why():
    """The server log's own words for the last failure."""
    lines = []
    for p in (LOG, OUT_LOG) if KIND == "basalt" else (LOG,):
        try: lines += re.sub(r"\x1b\[[\d;]*m", "", p.read_bytes()[-60000:].decode("utf-8", "replace")).splitlines()
        except OSError: pass
    bad = [re.sub(r"^[\d.: ]*(\[\d+\])?[\d.: ]*[EW]? ?", "", l).strip() for l in lines if re.search(r"out of memory|invalid|error|failed|not recognized|unable to|exiting", l, re.I)]
    best = [l for l in bad if re.search(r"out of memory|invalid|not recognized|error while handling|unable to allocate|failed to (open|load|create)", l, re.I)]
    return (best or bad or [""])[0][:300]

def load_check(mid):
    try: r = chat(mid, "Reply with OK.", 16, reasoning_effort="none")
    except urllib.error.HTTPError as e: raise Problem(f"The model wouldn't load (error {e.code}).", detail=why())
    except Exception as e: raise Problem(f"The model didn't answer ({type(e).__name__}).", detail=why())
    if not r.get("choices"): raise Problem("The model gave no answer.")


# ---------- models ----------
def basalt_models():
    """Where Basalt's models are: beside the one in basalt.json, or else in the models folder next to Basalt."""
    try: return Path(entry(json.loads((QWEN / "basalt.json").read_text("utf-8-sig")))["model"]).parent
    except (OSError, ValueError, KeyError, TypeError): pass
    home = basalt_home(); return home.parents[1] / "models" if home else QWEN / "models"

def folder_for(engine, repo): return basalt_models() if engine == "basalt" else QWEN / "models" / repo.split("/")[-1]

_families = {}
def families():
    """The model families this Basalt can run, from its own list."""
    home = basalt_home()
    if home and home not in _families:
        try: _families[home] = json.loads((home / "docs/models/models.json").read_text("utf-8"))["models"]
        except (OSError, ValueError, KeyError): _families[home] = []
    return _families.get(home, [])

def family(name):
    plain = lambda t: re.sub(r"[^a-z0-9]", "", t.lower()); n = plain(name)
    return max((f for f in families() if plain(f["id"]) in n or any(plain(p) == n for p in f.get("packs", []))), key=lambda f: len(f["id"]), default=None)

# Settings that suit one model and can stop another from loading. A different kind of model starts without them.
FITTED_LLAMA = ("n-cpu-moe", "n-gpu-layers", "fit", "override-tensor", "lazy-mode", "spec-type", "spec-draft-n-max")
FITTED_BASALT = ("kv", "ple-io", "vision", "prefill")
def fitted_basalt(): return (*FITTED_BASALT, *(f["key"] for f in FIELDS if f.get("only")))

def too_long(values):
    """Basalt refuses a context above the model's own limit, unless RoPE scaling stretches it. Say so before a restart."""
    if KIND != "basalt" or values.get("rope-scaling") not in (None, "none"): return
    f = family(Path(values.get("model") or "").name); limit, want = (f or {}).get("maxContext"), values.get("max-context")
    if limit and isinstance(want, int) and want > limit: raise Problem(f"{f['id']} holds at most {limit:,} tokens. Choose a shorter context length.")

def switch_to(m, now, arch):
    """The settings to change to run this model instead of the current one."""
    if m["engine"] == "basalt":
        new, old = family(m["name"]), family(Path(now.get("model", "")).name); out = {"model": Path(m["path"]).as_posix()}; size, limit = "max-context", (new or {}).get("maxContext")
        if not new or not old or new["id"] != old["id"]: out.update(dict.fromkeys(fitted_basalt())); out["kv"] = next(iter(((new or {}).get("recommend") or {}).get("kv") or []), None)
    else:
        out = {"model": m["path"], "mmproj": m["reader"] or None}; size, limit = "ctx-size", m.get("context")
        if not arch or m.get("arch") != arch: out.update(dict.fromkeys(FITTED_LLAMA))
    if limit and isinstance(now.get(size), int) and now[size] > limit: out[size] = limit
    return {k: v for k, v in out.items() if k in BY_KEY and now.get(k) != v}

def models(now):
    found = hub.library([basalt_models(), QWEN / "models"]); same = lambda a, b: bool(a and b) and os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
    current = next((m for m in found if same(m["path"], now.get("model"))), None); kind = "basalt" if KIND == "basalt" else "llama"
    return [dict(m, current=m is current, known=m["engine"] == "llama" or bool(family(m["name"])) or not families(),
                 use=switch_to(m, now, (current or {}).get("arch")) if m["engine"] == kind and m is not current else {}) for m in found]

def engines():
    """Which engines are set up here, so the page only offers a switch that can work."""
    return {"basalt": bool(basalt_home()) and (QWEN / "basalt.json").is_file(), "llama": (QWEN / "engine/llama-server.exe").is_file() and (QWEN / "models.ini").is_file()}

_looked = {}
def hubbed(fn, *a):
    try: return fn(*a)
    except hub.HubError as e: raise Problem(str(e))

def do_lookup(b):
    d = hubbed(hub.look, str(b.get("url", ""))[:500]); _looked.clear(); _looked[d["repo"], d["rev"]] = d; out = []
    for v in d["variants"]:
        to = folder_for(v["engine"], d["repo"]); there = [to / f["path"].rsplit("/", 1)[-1] for f in v["files"]]
        disk = next(p for p in (to, *to.parents) if p.exists())
        out.append(dict({k: v[k] for k in ("id", "name", "folder", "engine", "reader", "size")}, parts=len(v["files"]), have=all(p.is_file() and p.stat().st_size == f["size"] for p, f in zip(there, v["files"])),
                        fits=v["size"] < hub.shutil.disk_usage(disk).free - hub.SPARE, known=v["engine"] == "llama" or bool(family(v["name"]) or family(d["repo"]) or family(d["base"])) or not families(), to=str(to)))
    return dict(d, variants=out)

def do_download(b):
    d = _looked.get((b.get("repo"), b.get("rev"))); ids = b.get("ids")
    if not d or not isinstance(ids, list): raise Problem("Look up the address again first.")
    picked = [v for v in d["variants"] if v["id"] in ids]
    if not picked or len({v["engine"] for v in picked}) != 1: raise Problem("Pick a model first.")
    hubbed(downloads.add, d["repo"], d["rev"], picked, folder_for(picked[0]["engine"], d["repo"]))

def do_transfer(b):
    """Pause, resume or discard a download."""
    act = {"pause": lambda k: downloads.pause(), "resume": downloads.resume, "discard": downloads.discard}.get(b.get("do"))
    if not act: raise Problem("Unexpected data.")
    hubbed(act, str(b.get("id", "")))


# ---------- jobs ----------
SAVE, RESTART, CHECK, UNDO = "Back up and save", "Restart the engine", "Load the model and check it answers", "Put the old settings back"

def step(s):
    if s not in job["steps"]: job["steps"] = job["steps"] + [s]
    job["step"] = s

def start_job(title, fn, steps=(), usual=0):
    with lock:
        if job["running"]: raise Problem("Something else is still running. Wait for it to finish.", 409)
        job.update(running=True, title=title, steps=list(steps), step=steps[0] if steps else "", started=time.time(), usual=usual, result=None)
    def go():
        try: res = dict(ok=True, **fn())
        except Problem as e: res = dict(ok=False, message=str(e), **e.more)
        except Exception as e: res = dict(ok=False, message=f"Something went wrong: {type(e).__name__}: {e}")
        job.update(running=False, step="", result=res, ended=time.time())
    threading.Thread(target=go).start()

def install(new, old, mid, was_on):
    """Write new settings. If it was on, restart it, check the model loads, and go back if not."""
    step(SAVE); backup(old); write_ini(new)
    if not was_on: return dict(message="Saved. The model is off, so this applies when you turn it on.")
    try:
        step(RESTART); stop_server(); time.sleep(2); start_server()
        step(CHECK); load_check(mid)
    except Exception as e:
        detail = getattr(e, "more", {}).get("detail", "")
        step(UNDO); write_ini(old); stop_server(); time.sleep(2)
        try: start_server(); load_check(mid)
        except Exception as e2:
            raise Problem(f"{e} The old settings are back in the file, but the model still isn't answering: {e2}", detail=detail, next="Try Turn off, then Turn on. If that fails, restart the PC.")
        raise Problem(f"{e} None of your changes were kept. Your old settings are back and working.", detail=detail, next="Change fewer settings at a time to find the one that fails.")
    g = gpu(); free = g and g["total"] - g["used"]
    if free is not None and free < 800:
        return dict(message=f"Saved and working, but only {free} MB of graphics memory is free. Other apps could slow it down.", warn=True)
    return dict(message="Saved. The model restarted and is answering.")

def guard(force, expected=None):
    raw, text = read_ini()
    if expected and hashlib.sha256(raw).hexdigest() != expected:
        raise Problem(f"{INI.name} was changed by something else. The page now shows the latest values.", 409)
    mid = model_id(text); st = server_state(mid)
    if st in ("busy", "loading") and not force: raise Problem("The model is in use. Restarting now would cut that off.", 409, busy=True)
    return raw, text, mid, st

def save_steps(st): return dict(steps=[SAVE] if st == "off" else [SAVE, RESTART, CHECK], usual=0 if st == "off" else 45 if KIND == "basalt" else 30)

def risky(k, v):
    if KIND == "llama": return catalog.risky(k, v)
    return "risk" in BY_KEY[k] and v not in BY_KEY[k]["safe"]

def do_apply(b):
    vals = clean(b.get("values"))
    raw, text, mid, st = guard(b.get("force"), b.get("hash"))
    if not b.get("accept") and (bad := [BY_KEY[k]["name"] for k, v in vals.items() if risky(k, v)]):
        raise Problem(f"Confirm the warning for {', '.join(bad)} first.")
    merged = {**values_of(text), **vals}; longest, think = merged.get("n-predict"), merged.get("reasoning-budget")
    if isinstance(longest, int) and isinstance(think, int) and 0 <= longest <= think:
        raise Problem("Longest reply must be higher than the thinking limit, or there's no room for an answer.")
    too_long(merged)
    new = (b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + edit(text, vals).encode()
    if new == raw: raise Problem("Nothing has changed.")
    engine_check(new)
    start_job("Saving settings", lambda: install(new, raw, mid, st != "off"), **save_steps(st))

def do_restore(b):
    p = BACKUPS / Path(str(b.get("name", ""))).name
    if not p.name.startswith(INI.name) or not p.is_file(): raise Problem("That backup isn't there any more.")
    new = p.read_bytes()
    if not usable(new.decode("utf-8-sig")): raise Problem("That backup is for a different model, or its file is gone.")
    raw, _, _, st = guard(b.get("force"))
    if new == raw: raise Problem("That backup is the same as your current settings.")
    engine_check(new)
    start_job("Restoring settings", lambda: install(new, raw, model_id(new.decode("utf-8-sig")), st != "off"), **save_steps(st))

def do_power(b):
    if b.get("on"):
        if not {"model", "hf-repo"} & set(values_of(read_ini()[1])): raise Problem("Choose a model first. Open Models, then download one or press Use this model.")
        def on(): start_server(); return dict(message="It's on. The model loads with the first message.")
        start_job("Turning on", on, ["Start the engine"], 5)
    else:
        guard(b.get("force"))
        def off(): stop_server(); return dict(message="The model is off. Hermes can't use it until you turn it on.")
        start_job("Turning off", off, ["Stop the engine"], 3)

def do_engine(b):
    """Switch between Basalt and llama.cpp. If the other one won't load its model, switch back."""
    to = b.get("to"); before = KIND
    if to not in ("basalt", "llama"): raise Problem("Pick Basalt or llama.cpp.")
    if to == before: raise Problem(f"{NAME} is already in use.")
    label = {"basalt": "Basalt", "llama": "llama.cpp"}; file = QWEN / "engine.txt"
    if not engines()[to]: raise Problem(f"{label[to]} isn't set up on this PC.")
    _, _, mid, st = guard(b.get("force")); was = file.read_bytes() if file.exists() else None
    text = (QWEN / ("basalt.json" if to == "basalt" else "models.ini")).read_text("utf-8-sig")
    try: other = str(entry(json.loads(text)).get("alias", "")) if to == "basalt" else next((m for m in re.findall(r"(?m)^[ \t]*\[[ \t]*([^\]\r\n]+?)[ \t]*\]", text) if m != "*"), "")
    except ValueError: raise Problem("basalt.json can't be read, so nothing was switched.")
    if other != mid: raise Problem(f"{label[to]} calls its model {other or 'nothing'}, but Hermes asks for {mid}. Give both the same name first.")
    pick, restart, back = f"Switch to {label[to]}", RESTART, f"Switch back to {label[before]}"
    def go():
        step(pick)
        if st != "off": stop_server(); time.sleep(2)
        file.write_text(to + "\n", "ascii"); use(to)
        if st == "off": return dict(message=f"Switched to {NAME}. The model is off, so this applies when you turn it on.")
        try: step(restart); start_server(); step(CHECK); load_check(mid)
        except Exception as e:
            detail = getattr(e, "more", {}).get("detail", ""); step(back); stop_server(); time.sleep(2)
            file.write_bytes(was) if was is not None else file.unlink(missing_ok=True); use(before)
            try: start_server(); load_check(mid)
            except Exception as e2: raise Problem(f"{e} {NAME} is selected again, but it isn't answering either: {e2}", detail=detail, next="Try Turn off, then Turn on. If that fails, restart the PC.")
            raise Problem(f"{label[to]} didn't work: {e} {NAME} is back and working.", detail=detail)
        return dict(message=f"Switched to {NAME}. It's answering.")
    start_job("Switching engines", go, [pick] if st == "off" else [pick, restart, CHECK], 0 if st == "off" else 50)

def do_test(_):
    _, _, mid, st = guard(False)
    if st == "off": raise Problem("Turn the model on first.")
    names = ["Load the model", "Warm up", "Write, first run", "Write, second run", "Read a long text"]
    def go():
        step(names[0]); load_check(mid); rates = []
        for i in (0, 1, 2):   # run 0 warms up: the first one after a load is slower
            step(names[i + 1])
            t = chat(mid, "Write a Python class for an LRU cache with TTL, with docstrings and a short usage example.", 600, seed=i, reasoning_effort="none")["timings"]
            if i: rates.append(t["predicted_per_second"])
        step(names[4])
        notes = f"Run {time.time()}.\n" + "\n".join(f"Note {i}: host h{i*7%991} runs service {i*13%9973} on port {1000+i*17%8999}." for i in range(300))
        read = chat(mid, notes + "\nReply with OK.", 8, reasoning_effort="none")["timings"]["prompt_per_second"]
        g = gpu()
        return dict(message=f"Writes {sum(rates)/2:.0f} and reads {read:,.0f} tokens per second.",
                    speed=dict(write=round(sum(rates) / 2, 1), read=round(read), free=g and g["total"] - g["used"], at=time.strftime("%H:%M"), engine=NAME, values=values_of(read_ini()[1])))
    start_job("Speed test", go, names, 30)

def presets_file(): return PRESETS.with_name("presets-basalt.json") if KIND == "basalt" else PRESETS

def user_presets():
    try: return json.loads(presets_file().read_text("utf-8"))
    except (OSError, ValueError): return {}

def do_preset(b):
    name = str(b.get("name", "")).strip()[:40]
    if not name: raise Problem("Give the preset a name.")
    if name in BUILTIN: raise Problem("That name belongs to a built-in preset.")
    with lock:
        p = user_presets()
        if b.get("delete"): p.pop(name, None)
        else: p[name] = dict(about=f"Saved {time.strftime('%d %b %Y')}", values={k: v for k, v in clean(b.get("values")).items() if BY_KEY[k]["group"] != "Model files" and k != "mmproj"})
        tmp = presets_file().with_suffix(".tmp"); tmp.write_text(json.dumps(p, indent=2), "utf-8"); os.replace(tmp, presets_file())

ACTIONS = {"apply": do_apply, "restore": do_restore, "power": do_power, "test": do_test, "preset": do_preset, "engine": do_engine, "lookup": do_lookup, "download": do_download, "transfer": do_transfer}

def state():
    follow(); raw, text = read_ini(); mid = model_id(text); now = values_of(text); st = server_state(mid); doing = live(mid, st)
    return dict(model=mid, engine=NAME, server=st, live=doing, gpu=(doing or {}).get("gpu") or gpu(), ram=ram(), values=now, models=models(now), downloads=downloads.state(), engines=engines(), hash=hashlib.sha256(raw).hexdigest(),
                job=dict(job, seconds=round(time.time() - job["started"]) if job["running"] else 0, age=round(time.time() - job["ended"])),
                backups=list_backups(), presets=[dict(name=n, builtin=True, **p) for n, p in BUILTIN.items()] + [dict(name=n, **p) for n, p in user_presets().items()])

def settings_doc(kind):
    """One engine's settings tables for README.md, one per group. Uses the kept copy, so every PC writes the same."""
    fields = build_fields(None, kind)[0]; engine = "Basalt" if kind == "basalt" else "llama.cpp"
    esc = lambda t: re.sub(r"\s+", " ", str(t)).replace("|", "\\|").replace("<", "&lt;")
    kinds = {"int": "Whole number", "float": "Number", "bool": "On or off", "flag": "On, or leave out", "text": "Text"}
    out = []
    for g in catalog.ORDER:
        rows = [f for f in fields if f["group"] == g]
        if not rows: continue
        out.append(f"<details><summary><b>{g}</b> ({len(rows)})</summary>\n\n| Key | Name in the app | Takes | {engine} default | What it does |\n|---|---|---|---|---|")
        for f in rows:
            takes = "Not editable" if f.get("locked") else ", ".join(f["choices"]) if f["type"] == "choice" else kinds[f["type"]] + (f", {f['min']:,} to {f['max']:,}" if "max" in f else "")
            text = f["help"] if len(f["help"]) < 320 else f["help"][:300].rsplit(" ", 1)[0] + " ..."
            notes = [text] + ([f"**{f['locked']}**"] if f.get("locked") and f["locked"] not in text and not f["locked"].endswith(f["help"]) else []) + ([f"**Warning: {f['risk']}**"] if f.get("risk") else [])
            out.append(f"| `{f['key']}` | {esc(f['name'])} | {esc(takes)} | {esc(f['default'])[:60]} | {' '.join(map(esc, notes))} |")
        out.append("\n</details>\n")
    return "\n".join(out) + "\n"


# ---------- web ----------
def build():
    """Changes whenever the app's files do, so a newer copy can tell that an older one is running."""
    return hashlib.sha256(b"".join((HERE / f).read_bytes() for f in ("app.py", "catalog.py", "hub.py", "index.html"))).hexdigest()[:16]
BUILD = build()
APP, FORMER = "local-model-tuner", "qwen4-tuner"   # its name until 2026-12-30
quitting = threading.Event()
PAGE = (HERE / "index.html").read_text("utf-8")   # read once, so an update never mixes a new page with an old running app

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
        global last_seen   # a ping only asks, so it doesn't keep the app open
        if self.headers.get("Host") not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"): self.reply(403, {"error": "Not allowed."}); return False
        if self.path != "/api/ping": last_seen = time.time()
        return True
    def do_GET(self):
        if not self.allowed(): return
        if self.path == "/":
            follow(); about = dict(engine=NAME, file=INI.name, llama=KIND == "llama", kind=KIND, extra=["prefill", "Prompt chunk"] if KIND == "basalt" else ["n-cpu-moe", "RAM layers"],
                                   main=[f["key"] for f in (TUNED_BASALT if KIND == "basalt" else TUNED) if f.get("main")])
            return self.reply(200, PAGE.replace("__TOKEN__", TOKEN).replace("__APP__", json.dumps(about)).replace("__FIELDS__", json.dumps(FIELDS).replace("<", "\\u003c")), "text/html")
        if self.path == "/api/ping": return self.reply(200, {"app": APP, "build": BUILD})
        if self.path == "/api/state":
            try: return self.reply(200, state())
            except Exception as e: return self.reply(500, {"error": f"Couldn't read the settings: {e}"})
        self.reply(404, {"error": "Not found."})
    def do_POST(self):
        if not self.allowed(): return
        if not secrets.compare_digest(self.headers.get("X-Token", "").encode(), TOKEN.encode()): return self.reply(403, {"error": "This window is out of date. Close it and open the app again."})
        if self.path == "/api/quit":
            with lock:
                if job["running"] or downloads.active(): return self.reply(409, {"error": "Busy."})
                quitting.set()
            return self.reply(200, {"ok": True})
        fn = ACTIONS.get(self.path.removeprefix("/api/"))
        if not fn: return self.reply(404, {"error": "Not found."})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 65536: raise Problem("That's too much data.", 413)
            b = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(b, dict): raise Problem("Unexpected data.")
            self.reply(200, {**(fn(b) or {}), "ok": True})
        except Problem as e: self.reply(e.code, {"error": str(e), "busy": e.busy, **e.more})
        except ValueError: self.reply(400, {"error": "Unexpected data."})
        except Exception as e: self.reply(500, {"error": f"Something went wrong: {type(e).__name__}"})

class Server(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

def open_window():
    url = f"http://127.0.0.1:{PORT}/"
    for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", "")):
        edge = Path(base) / "Microsoft/Edge/Application/msedge.exe"
        if edge.exists(): subprocess.Popen([str(edge), f"--app={url}", "--window-size=1240,940"]); return
    os.startfile(url)

def replace_older():
    """Close a running copy that has older files. False if it's current, busy, or too old to be asked."""
    ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open; url = f"http://127.0.0.1:{PORT}/"
    try:
        old = json.loads(ask(url + "api/ping", timeout=3).read())
        if old.get("app") not in (APP, FORMER) or old.get("build", BUILD) == BUILD: return False
        token = re.search(r'const TOKEN="([^"]+)"', ask(url, timeout=5).read().decode("utf-8")).group(1)
        ask(urllib.request.Request(url + "api/quit", b"{}", {"X-Token": token}), timeout=5).read(); return True
    except (OSError, ValueError, AttributeError): return False

def serve():
    try: return Server(("127.0.0.1", PORT), Handler)
    except OSError:
        if not replace_older(): return None
    for _ in range(40):
        time.sleep(0.25)
        try: return Server(("127.0.0.1", PORT), Handler)
        except OSError: pass

def main():
    show = "--no-window" not in sys.argv
    srv = serve()
    if not srv:
        if show: open_window()   # already running
        return
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    if show: open_window()
    while job["running"] or downloads.active() or (time.time() - last_seen < IDLE_EXIT and not quitting.wait(2)): time.sleep(0.2)
    srv.shutdown(); srv.server_close()

if __name__ == "__main__": main()
