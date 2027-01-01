"""Turns each engine's own description of its settings into one list, so the app always matches the installed engine.

llama.cpp: the text of `llama-server --help`. Basalt: the schema and flag list that come with it.
Run `python catalog.py` to rewrite the settings tables in README.md. To refresh the kept copies first, add
`--snapshot <llama-server.exe>` or `--snapshot-basalt <Basalt's folder>`.
"""
import json, re, subprocess, sys, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE / "llama-help.txt"

# Settings that can't go in a model's section of models.ini, and why. The app lists them but doesn't edit them.
# The router removes or replaces the first two sets before it starts a model (tools/server/server-models.cpp).
ROUTER = "Belongs to the main server, not one model. Set it in start-qwen4.ps1."
COMMAND = "A command that prints something and exits, not a setting."
OTHER_MODEL = "Downloads and switches to a different ready-made model, so it isn't a setting for this one."
LOCKED = {
    **dict.fromkeys(("host", "port", "ssl-key-file", "ssl-cert-file", "api-key-file", "models-dir", "models-preset", "models-max",
                     "models-memory-margin", "models-autoload", "connect", "mcp-servers-config", "log-colors"), ROUTER),
    **dict.fromkeys(("api-key", "connect-code", "mcp-servers-json"), ROUTER + " It can hold a secret, so this app doesn't show it."),
    "alias": "The server fills this in from the name in square brackets in models.ini, which Hermes asks for.",
    **dict.fromkeys(("help", "version", "cache-list", "completion-bash", "list-devices"), COMMAND),
    "control-vector-layer-range": "Needs two values, which llama.cpp doesn't support in models.ini.",
    "hf-token": "A secret. Set the HF_TOKEN environment variable instead.",
}

# Shown before saving. `when` limits a warning to certain values.
RISKS = {
    "parallel": ("Two or more at once crashed the graphics card with this model (llama.cpp issue 33673). The check after saving won't catch it.", lambda v: v != 1),
    "tools": ("Lets anything that can reach the server read files, and with some tools change files or run commands, on this PC.", None),
    "agent": ("Turns on every built-in tool, including ones that change files and run commands on this PC.", None),
    "ui-agent": ("Lets the built-in chat page use browser tools and MCP servers.", None),
    "allow-unauthenticated-tools": ("Lets programs use the server's tools without a key.", None),
    "ui-mcp-proxy": ("Lets web pages reach other servers through this one.", None),
    "ui-mcp-proxy-allow-private-urls": ("Lets web pages reach devices on your home network through this server.", None),
    "media-allow-private-urls": ("Lets requests fetch files from devices on your home network.", None),
    "media-path": ("Lets requests read files from this folder.", None),
    "cors-origins": ("Websites open in your browser could use the model.", lambda v: str(v) != "localhost"),
    "log-prompts-dir": ("Saves the full text of every chat to disk.", None),
    "slot-save-path": ("Lets requests save chat contents to this folder.", None),
}
SAFE = {"parallel": [None, 1], "cors-origins": ["localhost"]}   # the page's copy of the rules above
DOWNLOADS = {"model-url", "docker-repo", "hf-repo", "hf-file", "mmproj-url", "spec-draft-hf"}

GROUPS = [  # first match wins; order here is only for matching
    ("Guessing ahead", r"^spec-|draft|lookup-"),
    ("Pictures and video", r"mmproj|image-|mtmd|video-|media-"),
    ("Adapters", r"lora|control-vector"),
    ("Thinking and chat format", r"reasoning|chat-template|jinja|skip-chat|prefill|special$|reverse-prompt|escape"),
    ("Embeddings, search and speech", r"embd|embedding|rerank|pooling|tts-|spm-infill"),
    ("Logs", r"log-|verbos|perf$"),
    ("Tools and web page", r"tools|mcp|ui$|ui-|^agent$|allow-unauth"),
    ("Processor", r"threads(-batch)?$|cpu-mask|cpu-range|cpu-strict|prio|poll|numa"),
    ("Graphics card and memory", r"gpu|moe|ffn|kv-offload|tensor|split|device|fit|offload|repack|no-host|rpc|load-mode|lazy|flash-attn|batch|warmup|mlock|mmap|direct-io|op-offload"),
    ("Context and cache", r"ctx-size|cache|keep$|swa|rope|yarn|kv-|checkpoint|context-shift|slot-prompt|slot-save|predict"),
    ("Model files", r"^model|^hf-|docker|ple$|shard|offline|override-kv|^alias|^tags"),
    ("Server", r"host|port|path|cors|api-|ssl|timeout|sse|http|metrics|props|slots|models-|parallel|cont-batching|sleep|connect"),
]
PREFER = {"predict": "n-predict", "gpu-layers": "n-gpu-layers", "top-nsigma": "top-n-sigma", "typical": "typical-p"}   # the names models.ini files usually use
SAMPLING = "Answers"
ORDER = ["Graphics card and memory", "Context and cache", "Answers", "Thinking and chat format", "Guessing ahead", "Processor",
         "Pictures and video", "Model files", "Adapters", "Embeddings, search and speech", "Server", "Tools and web page", "Logs", "Other", "Basalt's own tests"]
NAMES = {"Mmproj": "Picture reader", "Ctx": "Context", "Ngl": "GPU layers", "Kv": "KV", "Gpu": "GPU", "Cpu": "CPU", "Moe": "MoE", "Hf": "Hugging Face", "Ui": "Web page", "Mcp": "MCP", "Cors": "CORS",
         "Api": "API", "Ssl": "SSL", "Lora": "LoRA", "Spec": "Guessing", "Rpc": "RPC", "Numa": "NUMA", "Xtc": "XTC", "Dry": "DRY", "Tts": "Speech", "Url": "address", "Sse": "SSE", "Http": "HTTP", "Swa": "SWA",
         "Embd": "Embedding", "Json": "JSON", "Jsonl": "JSONL", "Prio": "Priority", "Dir": "folder", "Ple": "PLE", "Mtmd": "Media", "Id": "ID", "Yarn": "YaRN", "Rope": "RoPE", "Fps": "frames per second", "Ffn": "FFN"}


def blocks(text):
    """Yield (section, names and value hint, description) for each option in the help text."""
    section, head, desc = "", None, []
    for line in text.splitlines():
        m = re.match(r"-----\s*(.+?)\s*-----", line)
        if m or line.startswith("-"):
            if head: yield section, head, join(desc)
            head, desc = None, []
            if m: section = m[1]; continue
            # Names fill the first 40 columns; longer ones push the description to the next line.
            cut = 40 if len(line) > 40 and line[38:40].strip() == "" else len(line)
            head = line[:cut].strip()
            if line[cut:].strip(): desc.append(line[cut:].strip())
        elif head and line.strip(): desc.append(line.strip())
    if head: yield section, head, join(desc)


def join(desc):
    """One paragraph, with the help text's own bullets kept on their own lines."""
    return re.sub(r"\s*\n", "\n", "".join(("\n" if d.startswith("- ") else " ") + d for d in desc)).strip()


def option(section, head, desc):
    names = []
    rest = head
    while (m := re.match(r"(--?[A-Za-z][\w.-]*),?\s*", rest)):
        names.append(m[1]); rest = rest[m.end():]
    hint = rest.strip()
    pos = [n.lstrip("-") for n in names if not re.match(r"--?no-|-no[a-z]", n)]
    neg = [n.lstrip("-") for n in names if re.match(r"--?no-|-no[a-z]", n)]
    if not pos: pos, neg = neg, []          # such as --no-host, which has no opposite
    long = [n for n in names if n.startswith("--") and n.lstrip("-") in pos]
    key = (long[0] if long else pos[0]).lstrip("-")
    key = PREFER.get(key, key)
    env = re.search(r"\(env: (\w+)\)", desc)
    dflt = re.search(r"\(default: ([^()]*(?:\([^()]*\)[^()]*)*)\)", desc)
    default = dflt[1].strip() if dflt else ""
    helptext = re.sub(r"\s*\(env: \w+\)|\[?\(more info\)\]?\([^)]*\)|\[\(more\s+info\)\]\([^)]*\)", "", desc).strip()
    helptext = helptext[:1].upper() + helptext[1:]
    o = dict(key=key, aliases=sorted({*pos, *neg, *([env[1]] if env else [])} - {key}), neg=neg, hint=hint, default=default, help=helptext, section=section)
    m = re.fullmatch(r"[\[{<](.+)[\]}>]", hint)
    parts = re.split(r"[|,]", m[1]) if m else []
    if hint == "": o["type"] = "bool" if neg else "flag"
    elif re.fullmatch(r"<\d+\.\.\.\d+>", hint):
        lo, hi = re.findall(r"\d+", hint); o.update(type="int", min=int(lo), max=int(hi))
    elif len(parts) > 1 and all(re.fullmatch(r"[\w-]+", p) for p in parts) and not re.search(r"dev\d", hint): o.update(type="choice", choices=parts)
    elif re.fullmatch(r"N|SEED|SECONDS|SIMILARITY|P|F|L|INDEX", hint) and "'auto'" not in desc:
        d = re.match(r"-?\d+(\.\d+)?", default)
        frac = bool(d and d[1]) or hint in ("SIMILARITY", "P", "F") or re.search(r"rope-|yarn-(?!orig)|penalty$|video-fps", key)
        o["type"] = "float" if frac else "int"
    else: o["type"] = "text"
    if o["type"] == "text":   # the help names the usual values for some of these
        m = re.search(r"allowed values: ([\w, ]+)", desc)
        ideas = m[1].replace(" ", "").split(",") if m else re.findall(r"(?:^|\s)- ([a-z][\w-]*):? ", desc) or (hint.split(",") if hint.startswith("none,") else [])
        if len(ideas) > 1: o["ideas"] = ideas
    if "argument has been removed" in desc or "DEPRECATED" in desc: o["old"] = True
    return o


def group_of(o):
    if o["section"] == "sampling params": return SAMPLING
    return next((g for g, rx in GROUPS if re.search(rx, o["key"])), "Other")


def nice(key, more={}):
    w = [more.get(p) or NAMES.get(p.capitalize(), p) for p in key.split("-")]
    s = " ".join(w); return s[0].upper() + s[1:]


def parse(text):
    out, seen = [], set()
    for sec, head, desc in blocks(text):
        o = option(sec, head, desc)
        if o["key"] in seen: continue
        seen.add(o["key"])
        o["group"] = group_of(o); o["name"] = nice(o["key"])
        if o["key"] in LOCKED: o["locked"] = LOCKED[o["key"]]
        elif o["type"] == "flag" and "can download weights" in desc: o["locked"] = OTHER_MODEL
        elif o.pop("old", None): o["locked"] = "Removed or replaced in this version of llama.cpp. " + o["help"]
        if o["key"] in RISKS:
            o["risk"] = RISKS[o["key"]][0]
            if o["key"] in SAFE: o["safe"] = SAFE[o["key"]]
        elif o["key"] in DOWNLOADS: o["risk"] = "Downloads a file from the internet the next time the model loads."
        out.append(o)
    return out


def risky(key, value):
    if value is None: return key == "cors-origins"       # llama.cpp's own default allows every website
    if value is False or value == "none": return False
    r = RISKS.get(key)
    return bool(r and (r[1] is None or r[1](value))) or key in DOWNLOADS


def load(exe=None):
    """Read the installed engine's own list. Fall back to the copy kept in this folder."""
    if exe and Path(exe).exists():
        try:
            r = subprocess.run([str(exe), "--help"], capture_output=True, timeout=30, cwd=Path(exe).parent, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            got = parse((r.stdout or r.stderr).decode("utf-8", "replace"))
            if len(got) > 100: return got, True
        except (OSError, subprocess.SubprocessError): pass
    return parse(SNAPSHOT.read_text("utf-8")), False


# ---------- Basalt ----------
BASALT_SNAPSHOT = HERE / "basalt-settings.json"
B_WORDS = {"vram": "VRAM", "ram": "RAM", "mtp": "MTP", "dmtp": "DMTP", "lptune": "LPTune", "loopcd": "LoopCD", "io": "reading", "cors": "CORS", "exe": "program", "eos": "end-of-turn", "ppl": "PPL"}
B_UNITS = {"mib": "MiB", "gib": "GiB", "seconds": "seconds", "ms": "ms"}
B_GROUPS = [
    ("Basalt's own tests", r"^(diag-|dump-|ppl-|tokens|serve$|exp$|gpu-plan$|plan-reclaim|image|prefill-until|spec-(corrupt|oracle)|max-new$|ple-delay|greedy$|stop-eos|eos-ids|no-capture|stage-timing|graph-only|gpu-only-full|gpu-stages|force-zero|no-pool$|vision-external|reproducible)"),
    ("Pictures and video", r"^vision|video|media"),
    ("Adapters", r"^loop|^ablate|^lptune|^adapter"),
    ("Thinking and chat format", r"reason|think|terse|answer-room|grammar|chat-template|script-filter|role-token|turn-token"),
    ("Guessing ahead", r"^spec$|draft|mtp"),
    ("Logs", r"trace|-log$|timing|stats|^profile$|gap-warn"),
    ("Model files", r"^model$|^alias$|expert-profile"),
    ("Processor", r"^pool-|^adapt|cpu-share"),
    ("Graphics card and memory", r"gpu|vram|expert|resident|peer|^prefill$|^idle-|max-running|stall|ram-reserve"),
    ("Context and cache", r"context|cache|kv|checkpoint|prompt|rope|yarn|conversation|^ple|short-read"),
]
B_LOCKED = {
    "alias": "Hermes asks for the model by this name, so changing it here would cut Hermes off.",
    "adapter": "Can hold several values, so edit it in basalt.json.",
    "idle-sleep": "Works only on Linux. Use the idle setting that unloads the model instead.",
}
CHATS = "Keeps chat contents on your SSD, where anything running as you can read them."
CHANGES = "Changes the model's answers. It hasn't been tested here."
B_RISKS = {   # warning, and the values that don't need it
    "max-running": ("More than one chat at once hasn't been tested with this model on this card, and it uses more graphics memory.", [None, 1]),
    "conversation-cache-disk-mib": (CHATS, [None, 0]), "kv-disk": (CHATS, [None]),
    "draft-log": ("Writes details of every chat to disk.", [None]),
    **dict.fromkeys(("loop", "ablate", "lptune", "script-filter"), (CHANGES, [None, False, "off"])),
}
OTHERS = r"Flash-Next|Qwen3|DeepSeek|Mistral|Inkling|ERNIE|Hy4|Muse|GLM|Gemma"


def read_basalt(folder):
    """Basalt's own list: names and types from its schema, defaults and units from its flag list."""
    schema = json.loads((Path(folder) / "docs/configuration/basalt_config.schema.json").read_text("utf-8"))
    flags = tomllib.loads((Path(folder) / "data/flags.toml").read_text("utf-8"))
    entry = schema["properties"]["models"]["items"]["else"]["properties"]; out = {}
    for part, props in (("model", entry), ("model", schema["$defs"]["modelSettings"]["properties"]), ("model", schema["$defs"]["engineFlags"]["properties"]), ("server", schema["properties"]["server"]["properties"])):
        for k, p in props.items():
            if k in out: continue
            f = flags["server"].get(k) or flags["engine"].get(k) or {}
            out[k] = dict(part=part, types=p.get("type") or "", choices=p.get("enum") or [], kind=f.get("flag", {}).get("type") or "", hint=f.get("flag", {}).get("value") or "",
                          default=str(f.get("doc", {}).get("default") or ""), help=p.get("description") or "")
    return out


def parse_basalt(raw):
    out = []
    for key, r in raw.items():
        text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", r["help"]).replace("**", "").strip()
        words = key.split("-"); unit = B_UNITS.get(words[-1], "") if len(words) > 1 else ""
        o = dict(key=key, aliases=[], neg=[], hint=r["hint"], default=r["default"].replace("`", ""), help=text, section=r["part"],
                 name=nice("-".join(words[:-1]) if unit else key, B_WORDS))
        if unit: o["unit"] = unit
        if r["types"] == "boolean": o["type"] = "bool"
        elif r["choices"]: o.update(type="choice", choices=r["choices"])
        elif r["kind"] in ("int", "i64", "count", "budget", "running-count", "video-tokens") or key in ("top-k", "penalty-last-n", "seed"): o["type"] = "int"
        elif r["kind"] in ("float", "f64", "sampling"): o["type"] = "float"
        else: o["type"] = "text"
        o["group"] = "Server" if r["part"] == "server" else SAMPLING if r["kind"] == "sampling" or key == "fit-max-tokens" else next((g for g, rx in B_GROUPS if re.search(rx, key)), "Other")
        first = re.split(r"(?<!\d)[.:] ", text)[0]
        if r["part"] == "server": o["locked"] = "Belongs to the main server, not one model. Set it under server in basalt.json."
        elif key in B_LOCKED: o["locked"] = B_LOCKED[key]
        elif o["group"] == "Basalt's own tests": o["locked"] = "For testing Basalt itself, not for everyday use."
        elif re.match(OTHERS, first) and "Qwen4" not in first: o["only"], o["risk"], o["safe"] = True, "Only works with the models named in its description. Others may ignore it or not load.", [None, False]
        if key in B_RISKS: o["risk"], o["safe"] = B_RISKS[key]
        elif "**Changes output.**" in r["help"] and not o.get("only"): o["risk"], o["safe"] = CHANGES, [None, "off", "0"]
        out.append(o)
    return out


def load_basalt(folder=None):
    if folder:
        try: return parse_basalt(read_basalt(folder)), True
        except (OSError, ValueError, KeyError): pass
    return parse_basalt(json.loads(BASALT_SNAPSHOT.read_text("utf-8"))), False


if __name__ == "__main__":
    if "--snapshot-basalt" in sys.argv:
        BASALT_SNAPSHOT.write_text(json.dumps(read_basalt(sys.argv[sys.argv.index("--snapshot-basalt") + 1]), indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")
    if "--snapshot" in sys.argv:
        exe = Path(sys.argv[sys.argv.index("--snapshot") + 1])
        r = subprocess.run([str(exe), "--help"], capture_output=True, cwd=exe.parent)
        SNAPSHOT.write_text((r.stdout or r.stderr).decode("utf-8", "replace").replace("\r\n", "\n"), "utf-8", newline="\n")
    import app
    readme = HERE / "README.md"; text = readme.read_text("utf-8")
    for kind in ("basalt", "llama"):
        a, b = f"<!-- {kind}:start -->", f"<!-- {kind}:end -->"
        text = text[:text.index(a) + len(a)] + "\n" + app.settings_doc(kind) + text[text.index(b):]
    readme.write_text(text, "utf-8", newline="\n")
    print("README.md settings tables written")
