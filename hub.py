"""Models: which ones are on this PC, and downloading more from Hugging Face. Standard library only.

Only .basalt and .gguf files can be downloaded: they hold data, not programs. Each file goes to NAME.part first and
gets its real name once its size and SHA-256 match what Hugging Face lists. An interrupted download carries on later.
"""
import ctypes, hashlib, http.client, json, os, re, shutil, struct, threading, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

HUB = "https://huggingface.co"
CHUNK = 4 << 20
SPARE = 10 * 10**9            # disk space that always stays free
NAME = r"[A-Za-z0-9][\w.-]{0,95}"
KEEP_AWAKE, NORMAL = 0x80000001, 0x80000000


class HubError(Exception): pass
class Stopped(Exception): pass


# ---------- reading an address ----------
def parse(text):
    """(repo, revision, file or folder) from a Hugging Face address, owner/name, or a pasted `hf download` command."""
    t = str(text).strip().strip("\"'<>")
    if m := re.match(rf"(?:hf|huggingface-cli)\s+download\s+({NAME}/{NAME})(?:\s+([^\s-]\S*))?", t): return m[1], "main", m[2] or ""
    t = re.sub(r"^hf://(models/)?", "", t)
    if re.match(r"(?i)(https?://)?(www\.)?(huggingface\.co|hf\.co)(/|$)", t):
        path = urllib.parse.unquote(urllib.parse.urlsplit(t if "://" in t else "https://" + t).path).strip("/")
    elif "://" in t: raise HubError("That isn't a Hugging Face address. It should start with https://huggingface.co/.")
    else: path = t.strip("/")
    p = path.split("/")
    if p[0] in ("datasets", "spaces", "collections", "papers", "docs", "blog"): raise HubError(f"That address is for {p[0]}, not a model. Open the model's own page and copy that address.")
    if len(p) < 2 or not all(re.fullmatch(NAME, x) and ".." not in x for x in p[:2]): raise HubError("Paste a model's address, such as https://huggingface.co/owner/model.")
    repo = "/".join(p[:2])
    if len(p) > 3 and p[2] in ("tree", "blob", "resolve"): return repo, p[3], "/".join(p[4:])
    return repo, "main", ""


# ---------- talking to Hugging Face ----------
def trusted(url):
    u = urllib.parse.urlsplit(url); base = urllib.parse.urlsplit(HUB); host = u.hostname or ""
    return (u.scheme, u.netloc) == (base.scheme, base.netloc) or u.scheme == "https" and (host == "huggingface.co" or host.endswith((".huggingface.co", ".hf.co")))

class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not trusted(newurl): raise HubError("Hugging Face pointed to an unknown server, so the download was stopped.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch(path, headers={}, timeout=30):
    req = urllib.request.Request(HUB + path, headers={"User-Agent": "local-model-tuner", **headers})
    try: return urllib.request.build_opener(Redirects).open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        e.close()
        if e.code in (401, 403): raise HubError("Hugging Face won't show this without signing in. It's private, needs approval, or doesn't exist. This app doesn't sign in, so look for an open copy.")
        if e.code == 404: raise HubError("Hugging Face has no model at that address.")
        if e.code == 429: raise HubError("Hugging Face is limiting requests right now. Try again in a few minutes.")
        raise HubError(f"Hugging Face answered with error {e.code}.")


# ---------- what a repository offers ----------
def split_name(name):
    """(name without its part number, part, parts). Basalt parts don't say how many there are."""
    if m := re.fullmatch(r"(.+)-(\d{5})-of-(\d{5})\.gguf", name, re.I): return m[1] + ".gguf", int(m[2]), int(m[3])
    if m := re.fullmatch(r"(.+)-(\d{2})\.basalt", name, re.I): return m[1] + ".basalt", int(m[2]), 0
    return name, 1, 1

def is_reader(name): return name.lower().endswith(".gguf") and "mmproj" in name.lower()

def variants(files):
    """Group a repository's files into models to pick from. A model in parts is one choice."""
    sets = {}
    for f in files:
        name = f["path"].rsplit("/", 1)[-1]
        if not name.lower().endswith((".gguf", ".basalt")) or not re.fullmatch(r"[\w.+() -]{1,180}", name) or name.startswith("."): continue
        base, part, parts = split_name(name)
        sets.setdefault((f["path"][:-len(name)], base), []).append((part, parts, f))
    out = []
    for (folder, base), got in sorted(sets.items(), key=lambda x: (x[0][0].count("/"), sum(g[2]["size"] for g in x[1]))):
        got.sort(key=lambda g: g[0]); parts = got[0][1]
        if [g[0] for g in got] != list(range(1, len(got) + 1)) or parts and parts != len(got): continue      # a part is missing
        if any(not g[2].get("sha") for g in got): continue
        out.append(dict(id=got[0][2]["path"], name=base, folder=folder.strip("/"), engine="basalt" if base.lower().endswith(".basalt") else "llama", reader=is_reader(base),
                        size=sum(g[2]["size"] for g in got), files=[g[2] for g in got]))
    return out

def look(text):
    """A repository's models, pinned to the commit they were read from."""
    repo, rev, path = parse(text)
    try:
        with fetch(f"/api/models/{repo}/revision/{urllib.parse.quote(rev, safe='')}?blobs=true") as r: d = json.load(r)
    except (OSError, ValueError) as e: raise HubError(f"Couldn't reach Hugging Face ({type(e).__name__}). Check the internet connection.")
    if d.get("gated"): raise HubError("This model's owner asks people to sign in and accept terms first. This app doesn't sign in, so look for an open copy.")
    files = [dict(path=s["rfilename"], size=s.get("size") or 0, sha=(s.get("lfs") or {}).get("sha256", "")) for s in d.get("siblings", [])]
    found = variants(files); want = [v for v in found if path and (v["folder"] == path.strip("/") or any(f["path"] == path for f in v["files"]))]
    if not found: raise HubError("This repository has no .basalt or .gguf files, so neither engine can run it. Look for a version with Basalt or GGUF in its name.")
    tags = [t for t in d.get("tags", []) if isinstance(t, str)]
    return dict(repo=str(d.get("id") or repo), rev=str(d.get("sha") or rev), likes=d.get("likes") or 0, downloads=d.get("downloads") or 0, updated=str(d.get("lastModified") or "")[:10],
                license=next((t[8:] for t in tags if t.startswith("license:")), ""), base=next((t.rsplit(":", 1)[1] for t in tags if t.startswith("base_model:")), ""),
                variants=found, picked=want[0]["id"] if want else "")


# ---------- downloading ----------
class Downloads:
    """One download at a time. The list is kept in a file, so it survives closing the app."""
    def __init__(self, store):
        self.store, self.lock, self.stop, self.thread = Path(store), threading.Lock(), threading.Event(), None
        self.live = dict(id="", state="", done=0, total=0, rate=0, file="")
        try: self.items = json.loads(self.store.read_text("utf-8"))
        except (OSError, ValueError): self.items = {}

    def active(self): return bool(self.thread and self.thread.is_alive())

    def save(self):
        tmp = self.store.with_suffix(".tmp"); tmp.write_text(json.dumps(self.items, indent=1), "utf-8"); os.replace(tmp, self.store)

    def have(self, item):
        """Bytes on disk for a download, finished files and parts together."""
        n = 0
        for f in item["files"]:
            for p in (Path(f["to"]), Path(f["to"] + ".part")):
                if p.is_file(): n += min(p.stat().st_size, f["size"]); break
        return n

    def add(self, repo, rev, picked, folder):
        folder = Path(folder); files = [dict(path=f["path"], size=f["size"], sha=f["sha"], to=str(folder / f["path"].rsplit("/", 1)[-1])) for v in picked for f in v["files"]]
        if len({f["to"].lower() for f in files}) != len(files): raise HubError("Two of these files have the same name. Download them one at a time.")
        for f in files:
            p = Path(f["to"])
            if p.is_file() and p.stat().st_size != f["size"]: raise HubError(f"{p.name} is already in {folder}, but it's a different file. Move or rename that one first.")
        if all(Path(f["to"]).is_file() for f in files): raise HubError("You already have this model.")
        main = next((v for v in picked if not v["reader"]), picked[0]); key = hashlib.sha256(files[0]["to"].lower().encode()).hexdigest()[:12]
        with self.lock:
            if self.active(): raise HubError("Another download is still running. Pause it or let it finish first.")
            self.items[key] = dict(name=main["name"], repo=repo, rev=rev, engine=main["engine"], files=files, added=time.strftime("%Y-%m-%d %H:%M"))
            self._start(key)

    def resume(self, key):
        with self.lock:
            if key not in self.items: raise HubError("That download isn't in the list any more.")
            if self.active(): raise HubError("Another download is still running. Pause it or let it finish first.")
            self._start(key)

    def _start(self, key):
        item = self.items[key]; folder = Path(item["files"][0]["to"]).parent; folder.mkdir(parents=True, exist_ok=True)
        total = sum(f["size"] for f in item["files"]); need = total - self.have(item); free = shutil.disk_usage(folder).free
        if need > free - SPARE:
            if not self.have(item): self.items.pop(key)
            raise HubError(f"Not enough disk space. This needs {need / 1e9:.1f} GB and the disk has {free / 1e9:.1f} GB free. {SPARE / 1e9:.0f} GB always stays free.")
        item.pop("error", None); self.save(); self.stop.clear()
        self.live = dict(id=key, state="starting", done=self.have(item), total=total, rate=0, file="")
        self.thread = threading.Thread(target=self._run, args=(key,), daemon=True); self.thread.start()

    def pause(self):
        self.stop.set(); t = self.thread
        if t: t.join(15)

    def discard(self, key):
        """Forget an unfinished download and delete its .part files. Finished files stay."""
        with self.lock:
            if self.active() and self.live["id"] == key: raise HubError("Pause this download first.")
            item = self.items.pop(key, None)
            if not item: raise HubError("That download isn't in the list any more.")
            for f in item["files"]: Path(f["to"] + ".part").unlink(missing_ok=True)
            self.save()

    def _run(self, key):
        item = self.items[key]; awake = getattr(getattr(ctypes, "windll", None), "kernel32", None)
        if awake: awake.SetThreadExecutionState(KEEP_AWAKE)       # don't let the PC sleep halfway
        try:
            for f in item["files"]:
                if not Path(f["to"]).is_file(): self._file(item, f)
            self.items.pop(key); self.live.update(state="done", rate=0, done=self.live["total"])
        except Stopped: self.live.update(state="paused", rate=0)
        except HubError as e: item["error"] = str(e); self.live.update(state="failed", rate=0)
        except Exception as e: item["error"] = f"The download stopped: {type(e).__name__}. What's here is kept, so you can resume."; self.live.update(state="failed", rate=0)
        finally:
            if awake: awake.SetThreadExecutionState(NORMAL)
            self.save()

    def _file(self, item, f):
        part, sha = Path(f["to"] + ".part"), hashlib.sha256(); name = Path(f["to"]).name; before = self.live["done"] - (min(part.stat().st_size, f["size"]) if part.is_file() else 0)
        self.live.update(file=name, state="checking"); n = 0
        with open(part, "ab+") as out:
            if out.tell() > f["size"]: out.truncate(0)
            out.seek(0)
            while b := out.read(CHUNK):       # what an earlier try left behind counts towards the checksum
                if self.stop.is_set(): raise Stopped
                sha.update(b); n += len(b)
            tries, marks = 0, [(time.monotonic(), n)]; self.live["state"] = "downloading"
            while n < f["size"]:
                got = n
                try:
                    with fetch(f"/{item['repo']}/resolve/{urllib.parse.quote(item['rev'], safe='')}/{urllib.parse.quote(f['path'])}", {"Range": f"bytes={n}-"} if n else {}) as r:
                        if n and r.status != 206: raise HubError("Hugging Face wouldn't continue this download. Discard it and start again.")
                        while n < f["size"] and (b := r.read(min(CHUNK, f["size"] - n))):
                            if self.stop.is_set(): raise Stopped
                            out.write(b); sha.update(b); n += len(b); now = time.monotonic()
                            marks = [m for m in marks if now - m[0] < 8] + [(now, n)]
                            self.live.update(done=before + n, rate=(n - marks[0][1]) / (now - marks[0][0]) if now > marks[0][0] else 0)
                except (OSError, http.client.HTTPException) as e:      # a dropped connection: carry on where it stopped
                    if getattr(e, "errno", None) == 28: raise HubError("The disk is full.")
                if n > got: tries = 0
                elif n < f["size"]:
                    tries += 1; self.live["rate"] = 0
                    if tries > 6: raise HubError("The connection keeps dropping. What's here is kept, so you can resume later.")
                    if self.stop.wait(min(30, 2 ** tries)): raise Stopped
            self.live["state"] = "checking"; out.flush(); os.fsync(out.fileno())
        if sha.hexdigest() != f["sha"]:
            part.unlink(missing_ok=True); self.live["done"] = before; raise HubError(f"{name} arrived damaged, so it was deleted. Resume to download it again.")
        os.replace(part, f["to"])

    def state(self):
        out = []
        for k, i in list(self.items.items()):
            mine = self.live["id"] == k and self.live["state"]; total = sum(f["size"] for f in i["files"])
            out.append(dict(id=k, name=i["name"], repo=i["repo"], engine=i["engine"], added=i["added"], total=total, error=i.get("error", ""),
                            done=self.live["done"] if mine else self.have(i), state=self.live["state"] if mine else "paused", rate=round(self.live["rate"]) if mine else 0, file=self.live["file"] if mine else ""))
        return out


# ---------- models on this PC ----------
KINDS = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}

def gguf_info(path):
    """Architecture, name, context length and layers from the start of a GGUF file."""
    out = {}
    try:
        with open(path, "rb") as f:
            if f.read(4) != b"GGUF" or struct.unpack("<I", f.read(4))[0] < 2: return out
            _, count = struct.unpack("<QQ", f.read(16))
            def text():
                n = struct.unpack("<Q", f.read(8))[0]
                if n > 1 << 20: raise ValueError
                return f.read(n).decode("utf-8", "replace")
            for _ in range(min(count, 400)):
                key = text(); kind = struct.unpack("<I", f.read(4))[0]
                if kind == 9:
                    inner, size = struct.unpack("<IQ", f.read(12))
                    if size > 1000: break                 # the vocabulary, which comes after what we need
                    if inner == 8: [text() for _ in range(size)]
                    else: f.seek(size * struct.calcsize(KINDS[inner]), 1)
                    continue
                v = text() if kind == 8 else struct.unpack(KINDS[kind], f.read(struct.calcsize(KINDS[kind])))[0]
                if key == "general.architecture": out["arch"] = v
                elif key == "general.name": out["title"] = v[:80]
                elif key.endswith(".context_length"): out["context"] = v
                elif key.endswith(".block_count"): out["layers"] = v
    except (OSError, ValueError, KeyError, struct.error): pass
    return out

_seen = {}
def library(folders):
    """Every complete model in these folders. A model in parts is listed once, by its first part."""
    files = {}
    for root in folders:
        root = Path(root)
        if root.is_dir():
            for p in root.rglob("*"):
                if p.suffix.lower() in (".gguf", ".basalt"):
                    try: files[p] = p.stat()
                    except OSError: pass
    out = []
    for p, st in files.items():
        if is_reader(p.name): continue
        base, part, parts = split_name(p.name)
        if part != 1: continue
        rest = [q for q in files if q.parent == p.parent and q != p and split_name(q.name)[0] == base and split_name(q.name)[1] > 1]
        if parts and len(rest) + 1 != parts: continue
        key = (str(p), st.st_mtime_ns, st.st_size); gguf = p.suffix.lower() == ".gguf"
        if key not in _seen: _seen[key] = gguf_info(p) if gguf else {}
        readers = sorted((q for q in files if q.parent == p.parent and is_reader(q.name)), key=lambda q: ("bf16" not in q.name.lower(), "f16" not in q.name.lower(), q.name))
        out.append(dict(_seen[key], name=base, path=str(p), engine="llama" if gguf else "basalt", size=st.st_size + sum(files[q].st_size for q in rest), reader=str(readers[0]) if gguf and readers else ""))
    return sorted(out, key=lambda m: m["name"].lower())
