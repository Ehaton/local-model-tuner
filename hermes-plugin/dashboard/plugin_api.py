"""Passes requests from the Hermes page to the Local Model Tuner app, and starts the app when it isn't running.

The app stays the only thing that edits basalt.json and models.ini, so the desktop window and Hermes can't disagree.
install-hermes-plugin.ps1 writes app.json, which says where the app and Python are.
"""
import hashlib, json, os, re, subprocess, threading, time, urllib.error, urllib.request
from pathlib import Path

from fastapi import APIRouter

router = APIRouter()
HERE = Path(__file__).resolve().parent
PORT = 18437
URL = f"http://127.0.0.1:{PORT}"
ACTIONS = {"apply", "restore", "power", "test", "preset", "engine", "lookup", "download", "transfer"}
MARK = 'const TOKEN="'
CSP = "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">"
# The app gets only these, never Hermes' keys or its own Python settings.
KEEP = {"SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "PATH", "PATHEXT", "COMSPEC", "TEMP", "TMP", "USERPROFILE", "USERNAME", "USERDOMAIN", "HOMEDRIVE", "HOMEPATH",
        "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "PSMODULEPATH", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS"}
_open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
_lock = threading.Lock()
_token = ""


class Trouble(Exception): pass


def _get(path, timeout=20):
    with _open(URL + path, timeout=timeout) as r: return r.read().decode("utf-8")

def _running():
    """The running app's build, or None."""
    build = ""
    try: d = json.loads(_get("/api/ping", 3)); name, build = d.get("app"), d.get("build", "")
    except urllib.error.HTTPError: name = None
    except (OSError, ValueError, AttributeError) as e:
        if isinstance(e, OSError): return None
        name = None
    if name != "local-model-tuner": raise Trouble(f"Another program is using port {PORT}, so Local Model Tuner can't start.")
    return build

def _ensure(newest=False):
    """Start the app if it isn't running. With newest, also swap an older copy for the current files; app.py does that itself."""
    if _running() is not None and not newest: return
    with _lock:
        try: where = json.loads((HERE / "app.json").read_text("utf-8-sig"))
        except (OSError, ValueError): raise Trouble("The plugin doesn't know where the app is. Run install-hermes-plugin.ps1 again.")
        app, python = Path(where.get("app", "")), Path(where.get("python", ""))
        if not app.is_file() or not python.is_file(): raise Trouble("The Local Model Tuner app or Python has moved. Run install-hermes-plugin.ps1 again.")
        now = hashlib.sha256(b"".join((app.parent / f).read_bytes() for f in ("app.py", "catalog.py", "hub.py", "index.html"))).hexdigest()[:16]
        old = _running()
        if old is not None and (old == now or not newest): return
        subprocess.Popen([str(python), str(app), "--no-window"], cwd=str(app.parent), env={k: v for k, v in os.environ.items() if k.upper() in KEEP}, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for _ in range(40):
            time.sleep(0.25)
            if _running() == now: return
        if _running() is None: raise Trouble("The Local Model Tuner app didn't start.")
        raise Trouble("An older Local Model Tuner is still running. If it's saving something, let it finish. It closes by itself within about 4 minutes, and this page then opens.")

def _page():
    """The app's own page, without its token: that stays here."""
    global _token
    html = _get("/"); m = re.search(re.escape(MARK) + r'([^"]+)"', html)
    if not m: raise Trouble("The Local Model Tuner app sent an unexpected page.")
    _token = m.group(1)
    return html.replace(m.group(0), MARK + '"', 1).replace('<meta charset="utf-8">', '<meta charset="utf-8">' + CSP, 1)

def _answer(fn, newest=False):
    """Always a normal reply, because Hermes keeps only the text of a failed one."""
    try: _ensure(newest); return fn()
    except Trouble as e: return {"lost": str(e)}
    except (OSError, ValueError): return {"lost": "Couldn't reach the Local Model Tuner app."}


@router.get("/page")
def page():
    def go():
        return {"html": _page()}
    return _answer(go, newest=True)

@router.get("/state")
def state():
    def go():
        try: return {"ok": True, "d": json.loads(_get("/api/state"))}
        except urllib.error.HTTPError as e: return {"ok": False, "d": json.loads(e.read())}
    return _answer(go)

@router.post("/action/{name}")
def action(name: str, body: dict):
    if name not in ACTIONS: return {"ok": False, "d": {"error": "Not found."}}
    def post():
        r = urllib.request.Request(f"{URL}/api/{name}", json.dumps(body).encode(), {"Content-Type": "application/json", "X-Token": _token})
        try:
            with _open(r, timeout=30) as x: return x.status, json.loads(x.read())
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read())
    def go():
        if not _token: _page()
        code, d = post()
        if code == 403: _page(); code, d = post()   # the app restarted, so it has a new token
        return {"ok": code == 200, "d": d}
    return _answer(go)
