"""Passes requests from the Hermes page to the Qwen4 Settings app, and starts the app when it isn't running.

The app stays the only thing that edits models.ini, so the desktop window and Hermes can't disagree.
install-hermes-plugin.ps1 writes app.json, which says where the app and Python are.
"""
import json, os, re, subprocess, threading, time, urllib.error, urllib.request
from pathlib import Path

from fastapi import APIRouter

router = APIRouter()
HERE = Path(__file__).resolve().parent
PORT = 18437
URL = f"http://127.0.0.1:{PORT}"
ACTIONS = {"apply", "restore", "power", "test", "preset"}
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
    try: name = json.loads(_get("/api/ping", 3)).get("app")
    except urllib.error.HTTPError: name = None
    except (OSError, ValueError, AttributeError) as e:
        if isinstance(e, OSError): return False
        name = None
    if name != "qwen4-tuner": raise Trouble(f"Another program is using port {PORT}, so Qwen4 Settings can't start.")
    return True

def _ensure():
    if _running(): return
    with _lock:
        if _running(): return
        try: where = json.loads((HERE / "app.json").read_text("utf-8-sig"))
        except (OSError, ValueError): raise Trouble("The plugin doesn't know where the app is. Run install-hermes-plugin.ps1 again.")
        app, python = Path(where.get("app", "")), Path(where.get("python", ""))
        if not app.is_file() or not python.is_file(): raise Trouble("The Qwen4 Settings app or Python has moved. Run install-hermes-plugin.ps1 again.")
        subprocess.Popen([str(python), str(app), "--no-window"], cwd=str(app.parent), env={k: v for k, v in os.environ.items() if k.upper() in KEEP}, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for _ in range(40):
            time.sleep(0.25)
            if _running(): return
        raise Trouble("The Qwen4 Settings app didn't start.")

def _page():
    """The app's own page, without its token: that stays here."""
    global _token
    html = _get("/"); m = re.search(re.escape(MARK) + r'([^"]+)"', html)
    if not m: raise Trouble("The Qwen4 Settings app sent an unexpected page.")
    _token = m.group(1)
    return html.replace(m.group(0), MARK + '"', 1).replace('<meta charset="utf-8">', '<meta charset="utf-8">' + CSP, 1)

def _answer(fn):
    """Always a normal reply, because Hermes keeps only the text of a failed one."""
    try: _ensure(); return fn()
    except Trouble as e: return {"lost": str(e)}
    except (OSError, ValueError): return {"lost": "Couldn't reach the Qwen4 Settings app."}


@router.get("/page")
def page():
    def go():
        html = _page()
        if "HOSTED" not in html: raise Trouble("An older Qwen4 Settings is still open. Close its window, wait about 4 minutes, then try again.")
        return {"html": html}
    return _answer(go)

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
