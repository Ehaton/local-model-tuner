# Local Model Tuner

A local Windows app for the models on your own graphics card: tune them, switch between them, and download new ones. It works with [Basalt](https://github.com/dunkman/Basalt-Ampere) and llama.cpp. Until 30 December 2026 it was called Qwen4 Settings (`qwen4-tuner`).

![The app: live speed and graphics memory on a tuner dial, presets and the latest answers](docs/overview.jpg)

- **Live dial.** Tokens a second and graphics memory while the model works. A dashed line shows where memory would go before you save.
- **Paste a Hugging Face address** and download a model into the right folder. Downloads can be paused, survive a dropped connection or a restart, and are checked before they're used.
- **Switch engine or model** with a click. If the new one won't load, the old one comes back.
- **Every option your engine has:** 232 for Basalt, 268 for llama.cpp. It reads them from the engine itself, so an update brings its new settings along.
- **Edits only what you change**, in `basalt.json` or `models.ini`, and backs up every save first.
- Runs on `127.0.0.1:18437`, only while its window is open or a download is running. It closes itself about 4 minutes after.
- Needs only Python 3.11 or newer and an engine. No other packages.

## Using it

| Tab | What's there |
|---|---|
| **Now** | Presets, the latest answers (Basalt only) and a speed test |
| **Models** | Download from Hugging Face, running downloads, and every model on this PC |
| **Settings** | The essentials first, then all settings in groups. Search by name, key or description, or show only what's in your file, changed, or has a warning |
| **Backups** | Earlier settings, and what would change if you restore them |

| Screenshot | What it shows |
|---|---|
| ![Download](docs/download.jpg) | **Download.** Pick a file. The app says what fits on the disk, what you already have and what Basalt may not support |
| ![Settings](docs/settings.jpg) | **Settings.** Changes wait at the bottom until you review them |
| ![Review](docs/review.jpg) | **Review.** Before and after, and what gets interrupted. Risky settings need a tick first |
| ![Light mode](docs/light.jpg) | **Light mode**, with a download running. Follows Windows |

The screenshots use sample data. The speed and memory figures on the built-in presets were measured on one PC: a 24 GB RTX 3090 with 32 GB of RAM. Run a speed test for your own.

## Install
For Windows 10 or 11. An NVIDIA card works best; AMD and Intel cards work with llama.cpp, without the graphics memory reading.

### Let an AI do it
Give this to an AI assistant that can run commands on your PC, such as Claude Code:

> Install Local Model Tuner on this PC. Follow https://github.com/chad-fiaschetti/-local-model-tuner/blob/main/AGENTS.md and ask me before you download anything.

### Do it yourself
1. **Install Python** 3.11 or newer, and Git. Then open a new PowerShell window.
   ```powershell
   winget install -e --id Python.Python.3.13
   winget install -e --id Git.Git
   ```
2. **Get the app.**
   ```powershell
   git clone https://github.com/chad-fiaschetti/-local-model-tuner.git "$env:USERPROFILE\local-model-tuner"
   cd "$env:USERPROFILE\local-model-tuner"
   ```
3. **Get llama.cpp.** On its [releases page](https://github.com/ggml-org/llama.cpp/releases), open the newest release whose name starts with `b` and download the files for your card. Unpack them all into one folder.

   | Card | Files |
   |---|---|
   | NVIDIA, driver 580 or newer | `llama-b…-bin-win-cuda-13.5-x64.zip` and `cudart-llama-bin-win-cuda-13.5-x64.zip` |
   | NVIDIA, older driver | The same two with `cuda-12.4` |
   | AMD or Intel | `llama-b…-bin-win-vulkan-x64.zip` |

4. **Run setup** with that folder. It checks your PC, copies llama.cpp, makes the settings and adds a desktop shortcut.
   ```powershell
   powershell -ExecutionPolicy Bypass -File setup.ps1 -LlamaPath "C:\path\to\llama.cpp"
   ```
5. **Choose a model.** Open **Local Model Tuner** from the desktop. Under **Models**, paste a Hugging Face address, download a `.gguf` file a few GB smaller than your card's memory, and press **Use this model**.
6. Press **Turn on**. The model loads with the first message.

Other programs can now use it at `http://127.0.0.1:18435/v1` (OpenAI-compatible), under the name `local-model`.

**Basalt instead, or as well.** It needs an NVIDIA RTX 30 or 40 card. Install it with the quick start of [Basalt-Ampere](https://github.com/dunkman/Basalt-Ampere), then run setup with `-Engine basalt -BasaltPath "C:\path\to\basalt-…"`. Keep the word `basalt` in the path. With both set up, switch at the top of the app.

### Update or remove
- **Update:** run `git pull` in the app's folder, then `setup.ps1` again with the same options. Your settings stay. Open the app again: the new copy replaces an older one, unless that one is saving or downloading.
- **Remove:** press **Turn off**, then delete the desktop shortcut, the app's folder and `%USERPROFILE%\qwen4`. That last folder also holds your llama.cpp models.

## The model folder
`setup.ps1` makes the folder `%USERPROFILE%\qwen4`. The name dates from the app's first model; any model works.

| Item | Purpose |
|---|---|
| `engine.txt` | One word: `basalt` or `llama`. Without it, llama.cpp is used. The engine switch writes it |
| `basalt.json` | Basalt's settings. See `basalt.example.json` |
| `models.ini` | llama.cpp's settings. See `models.example.ini` |
| `engine\llama-server.exe` | llama.cpp. Its `--help` supplies the list of settings |
| `models` | llama.cpp's models. Each download gets its own folder |
| `start-qwen4.ps1`, `stop-qwen4.ps1` | Start and stop the chosen engine on port 18435. The start script also says where Basalt is, in single quotes. Setup updates them, unless you remove their first line |
| `server.log`, `server.out.log` | Read after a failed save, to say why |
| Scheduled task `Qwen4 for Hermes` | Optional. If it exists, the app starts the model through it. `setup.ps1` doesn't make it |

Basalt's models go in the folder of the model named in `basalt.json`.

## Downloading a model
1. Open **Models** and paste an address. All of these work: `https://huggingface.co/owner/model`, a link to one file or folder, `owner/model`, or a copied `hf download` command.
2. Pick a file and press Download. For a .gguf model, the picture reader (`mmproj`) can come along.
3. When it's done, press **Use this model**, check the changes and save.

- Only `.basalt` and `.gguf` files are offered. They hold data, not programs.
- Models in parts count as one, and are offered only if every part is there.
- Each file is `NAME.part` until its size and SHA-256 match what Hugging Face lists. A damaged file is deleted.
- 10 GB of disk space always stays free, and Windows doesn't go to sleep during a download.
- One download at a time. Unfinished ones are kept in `downloads.json` and can be resumed later.
- **Models that need a Hugging Face sign-in can't be downloaded.** The app has no account and never asks for a token.

**Long context.** The list goes up to 1,048,576 tokens (1M). Each model has its own limit: llama.cpp's are shown under **Models**, and for Basalt the app refuses a longer one. Long context needs a lot of memory. On Basalt, **Chat memory format** `nvfp4` uses about half of what `int8` does, if the model supports it.

**Using a different kind of model.** The name Hermes asks for stays the same, so Hermes needs no change. Settings made for the old model go back to automatic: `kv`, `ple-io`, `vision` and `prefill` for Basalt; layer placement and guessing ahead for llama.cpp. If the model holds less than your context length, that's lowered too, and Hermes needs the same number.

## In Hermes
The same page can sit inside the Hermes desktop app, with its own sidebar button.

1. Run `powershell -ExecutionPolicy Bypass -File install-hermes-plugin.ps1`.
2. Add `local-model-tuner` under `plugins`, `enabled` in Hermes' `config.yaml`, and restart the gateway.
3. In Hermes, press the search button and run Reload desktop plugins. Then search for Local Model Tuner and turn on Desktop. Turn off Qwen4 Settings the same way if you had it.

- It uses Hermes' colours, and falls back to its own where a theme would be hard to read.
- Opening the page starts the app if needed. The desktop shortcut still works, and both show the same thing.
- It works from Odin, the main agent. Other agents show a message instead.
- **Agents get no tools from it.** Only you can change settings or download models.
- The page runs in a sealed frame without network access. `plugin_api.py` passes on only the app's own requests and keeps its access token.

After changing `hermes-plugin`, run the script again. A changed `plugin_api.py` needs Hermes to be restarted.

## How it works

```mermaid
flowchart LR
  page["Page<br>index.html"] -- "changes" --> app["app.py<br>127.0.0.1:18437"]
  pick["engine.txt"] <--> app
  help["Basalt's schema, or<br>llama-server --help"] --> cat["catalog.py"] --> app
  hf["huggingface.co"] --> hub["hub.py"] --> app
  hub -- "checked files" --> files["model folders"]
  app -- "backup, then edit" --> ini["basalt.json or models.ini"]
  app -- "restart and check" --> server["Basalt or llama-server<br>127.0.0.1:18435"]
  server -- "live readings" --> app
  ini --> server
```

| File | Job |
|---|---|
| `app.py` | The local server: reading and saving settings, restarts, presets, engine switch, speed test |
| `hub.py` | Hugging Face lookups, downloads, and the list of models on this PC |
| `catalog.py` | Turns each engine's own description into the list of settings, with groups and warnings |
| `index.html` | The whole page |
| `hermes-plugin` | The page inside Hermes |
| `setup.ps1`, `scripts` | Setup, and the start and stop scripts it puts in the model folder |
| `test_app.py` | Tests. They never touch the real settings, the running model or the internet |

**Saving**
1. Check every value: type, range, allowed choices, and that files exist.
2. Refuse if the settings file changed since the page loaded. Ask first if the model is answering something. With Basalt, also have `basalt config check` read the new file.
3. Copy the settings file to `backups`, then replace it in one step.
4. Restart the engine and send a one-line message to prove the model loads.
5. If that fails, put the old file back, restart, and check again.

If the model is off, it stops after step 3.

**Switching engines** works the same way with `engine.txt`: stop, switch, start, check, and switch back if it fails. It's refused if the other engine calls its model something else, because Hermes asks for it by name.

**Requests**

| Request | What it does |
|---|---|
| `GET /api/ping` | The app's name and build |
| `GET /api/state` | Everything the page shows. Never wakes the model |
| `POST /api/apply`, `restore`, `preset` | Save settings, restore a backup, add or remove a preset |
| `POST /api/power`, `engine`, `test` | Turn on or off, switch engine, speed test |
| `POST /api/lookup`, `download`, `transfer` | Look up an address, start a download, pause, resume or discard one |

Every `POST` needs the token of the open page.

**How settings map to `basalt.json`**
- A setting goes into the first real model under `models`. The `server` and `engine` sections are left alone.
- "Use default" removes it, so Basalt uses its own default.
- Each engine has its own presets and backups.

**How settings map to `models.ini`**
- A key is a llama.cpp option without its leading dashes: `--ctx-size 131072` becomes `ctx-size = 131072`.
- Short names (`c`), `no-` forms (`no-warmup`) and environment names (`LLAMA_ARG_CTX_SIZE`) also work in the file. The app understands them and keeps the one you used.
- "Use default" removes the line, so llama.cpp uses its own default.
- The app edits the first model in the file. Shared defaults in `[*]` and other models are left alone.
- **llama.cpp ignores everything after `;` or `#` in a value**, so the app refuses them. That means `samplers` can hold only one name: use `sampler-seq` for several.

**Listed but not editable**, with the reason shown in the app:
- Options the main server controls, such as `host`, `port` and `models-max`. llama.cpp drops them from a model's section, so they belong in `start-qwen4.ps1`.
- Secrets, such as `api-key` and `hf-token`. The app never shows or stores them.
- For Basalt: settings for testing Basalt itself, and the model name Hermes asks for.
- Commands such as `version`, options llama.cpp has removed, and shortcuts that switch to a different model.

**Safety**
- Listens on this PC only. A check on the address and a new random token each launch keep websites from using it.
- The page itself loads nothing from the internet, and its security policy blocks it from trying. Only `hub.py` goes online, only to Hugging Face, and only when you look something up or download it.
- A backup for a different model, or whose model file is gone, can't be restored.

## Design
A hi-fi tuner: a plain faceplate with one backlit glass dial. The dial dims when the model is asleep.

| Part | Choice |
|---|---|
| Colours | Named variables at the top of `index.html`, in a light and a dark set. The dial stays dark in both |
| Type | Bahnschrift for headings and the dial, Segoe UI Variable for text, Cascadia Mono for keys |
| Motion | Only for things that change. Off when Windows' animation effects are off |
| Keyboard | Everything can be reached with Tab, arrow keys move between tabs, Escape closes a review |
| Phone width | One column under 640 pixels |

## Develop

| File | What it does |
|---|---|
| `app.py` | Local web server, edits, backups, restarts. `TUNED` and `TUNED_BASALT` hold the friendlier names, advice and safe ranges |
| `catalog.py` | Turns the engine's own description into the list of settings: types, groups, warnings, and what can't be edited |
| `index.html` | The page |
| `hermes-plugin`, `install-hermes-plugin.ps1` | The Hermes page, its small backend, and the script that installs both |
| `llama-help.txt`, `basalt-settings.json` | Copies of each engine's list, used by the tests and when the engine can't be read |
| `test_app.py` | Checks, on copies of the example files. They never touch Qwen4 |

- Run the checks: `python test_app.py`
- After an engine update, refresh its copy and the tables below: `python catalog.py --snapshot-basalt <Basalt's folder>`, or `python catalog.py --snapshot %USERPROFILE%\qwen4\engine\llama-server.exe`
- Changes to any file take effect the next time the app or the Hermes page is opened.

To try it without touching the real server, point these at a copy:

| Variable | Default | Meaning |
|---|---|---|
| `QWEN4_DIR` | `%USERPROFILE%\qwen4` | The folder above |
| `QWEN4_PORT` | `18435` | The model server's port |
| `QWEN4_TASK` | `Qwen4 for Hermes` | The scheduled task. Without it, or if empty, the app runs `start-qwen4.ps1` directly |
| `TUNER_PORT` | `18437` | The app's port |

## License

[MIT](LICENSE). The settings descriptions come from Basalt and llama.cpp, which are MIT too: see [THIRD_PARTY_LICENSES](THIRD_PARTY_LICENSES).

## Every setting and its key

Descriptions are the engines' own, except for the settings this app explains itself. Made by `catalog.py`, so don't edit the tables by hand.

### llama.cpp

<!-- llama:start -->
<details><summary><b>Graphics card and memory</b> (28)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `n-cpu-moe` | Layers kept in system RAM | Whole number, 0 to 999 |  | Lower is faster but uses more graphics memory: about 0.5 GB per layer. Raise it if other apps need the card. |
| `batch-size` | Batch size | Whole number | 2048 | Logical maximum batch size (default: 2048) |
| `ubatch-size` | Ubatch size | Whole number | 512 | Physical maximum batch size (default: 512) |
| `flash-attn` | Flash attn | on, off, auto |  | Set Flash Attention use ('on', 'off', or 'auto', default: 'auto') |
| `kv-offload` | KV offload | On or off | enabled | Whether to enable KV cache offloading (default: enabled) |
| `repack` | Repack | On or off | enabled | Whether to enable weight repacking (default: enabled) |
| `no-host` | No host | On, or leave out |  | Bypass host buffer allowing extra buffers to be used |
| `rpc` | RPC | Text |  | Comma-separated list of RPC servers (host:port) |
| `load-mode` | Load mode | Text | auto | Model loading mode (default: auto) - auto: mmap, unless a device does not support it - none: no special loading mode - mmap: memory-map model (if mmap disabled, slower load but may reduce pageouts if not using mlock) - mlock: force system to keep model in RAM rather than swapping or compressing - ... |
| `lazy-mode` | Lazy mode | Text | auto | On-demand reading of certain tensors, for example per-layer embeddings (default: auto) - on: read the rows of such tensors from disk on demand instead of keeping them resident (requires mmap) - auto: on, but only for tensors larger than 4 GiB - off: always keep them resident |
| `device` | Device | Text |  | Comma-separated list of devices to use for offloading (none = don't offload) use --list-devices to see a list of available devices |
| `override-tensor` | Override tensor | Text |  | Override tensor buffer type |
| `cpu-moe` | CPU MoE | On, or leave out |  | Keep all Mixture of Experts (MoE) weights in the CPU |
| `moe-cache-mib` | MoE cache mib | Whole number | 0, disabled | GPU cache size in MiB for the MoE experts kept in the CPU. with multiple GPUs, it is split among them like the layers (--tensor-split) (default: 0, disabled) |
| `moe-cache-cpu-share` | MoE cache CPU share | Number | 0.00 | Share of the MoE cache misses that the CPU computes from the host experts instead of uploading them to the GPU once the cache is full, from 0 to 1 (default: 0.00) |
| `n-cpu-ffn` | N CPU FFN | Whole number |  | Keep the dense FFN weights of the first N layers in the CPU (dense models; for MoE expert weights use --n-cpu-moe) |
| `n-gpu-layers` | N GPU layers | Text | auto | Max. number of layers to store in VRAM, either an exact number, 'auto', or 'all' (default: auto) |
| `split-mode` | Split mode | none, layer, row, tensor |  | How to split the model across multiple GPUs, one of: - none: use one GPU only - layer (default): split layers and KV across GPUs (pipelined) - row: split weight across GPUs by rows (parallelized) - tensor: split weights and KV across GPUs (parallelized, EXPERIMENTAL) |
| `tensor-split` | Tensor split | Text |  | Fraction of the model to offload to each GPU, comma-separated list of proportions, e.g. 3,1 |
| `main-gpu` | Main GPU | Whole number | 0 | The GPU to use for the model (with split-mode = none), or for intermediate results and KV (with split-mode = row) (default: 0) |
| `fit` | Fit | on, off |  | Whether to adjust unset arguments to fit in device memory ('on' or 'off', default: 'on') |
| `fit-target` | Fit target | Text |  | Target margin per device for --fit, comma-separated list of values, single value is broadcast across all devices, default: 1024 |
| `fit-ctx` | Fit Context | Whole number |  | Minimum ctx size that can be set by --fit option, default: 4096 |
| `check-tensors` | Check tensors | On, or leave out | false | Check model tensor data for invalid values (default: false) |
| `op-offload` | Op offload | On or off | true | Whether to offload host tensor operations to device (default: true) |
| `warmup` | Warmup | On or off | enabled | Whether to perform warmup with an empty run (default: enabled) |
| `cont-batching` | Cont batching | On or off | enabled | Whether to enable continuous batching (a.k.a dynamic batching) (default: enabled) |
| `list-devices` | List devices | Not editable |  | Print list of available devices and exit **A command that prints something and exits, not a setting.** |

</details>

<details><summary><b>Context and cache</b> (27)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `ctx-size` | Context length | Whole number, 512 to 1,048,576 | 0, 0 = loaded from model | How much the model can hold at once. Longer uses more memory, and each model has its own limit. Hermes has its own context length: keep it at or below this one, or long chats will fail. |
| `cache-ram` | Prompt cache | Whole number, -1 to 1,048,576 | 8192, 0 for decision models, -1 - no limit, 0 - disable | Lets agents take turns without rereading their whole chat. Uses system RAM. 0 turns it off, -1 means no limit. |
| `n-predict` | Longest reply | Whole number, -1 to 1,048,576 | -1, -1 = infinity | Counts thinking and answer together, so keep it above the thinking limit. -1 means no limit. |
| `keep` | Keep | Whole number | 0, -1 = all | Number of tokens to keep from the initial prompt (default: 0, -1 = all) |
| `swa-full` | SWA full | On, or leave out | false | Use full-size SWA cache (default: false) |
| `rope-scaling` | RoPE scaling | none, linear, yarn |  | RoPE frequency scaling method, defaults to linear unless specified by the model |
| `rope-scale` | RoPE scale | Number |  | RoPE context scaling factor, expands context by a factor of N |
| `rope-freq-base` | RoPE freq base | Number | loaded from model | RoPE base frequency, used by NTK-aware scaling (default: loaded from model) |
| `rope-freq-scale` | RoPE freq scale | Number |  | RoPE frequency scaling factor, expands context by a factor of 1/N |
| `yarn-orig-ctx` | YaRN orig Context | Whole number | 0 = model training context size | YaRN: original context size of model (default: 0 = model training context size) |
| `yarn-ext-factor` | YaRN ext factor | Number | -1.00, 0.0 = full interpolation | YaRN: extrapolation mix factor (default: -1.00, 0.0 = full interpolation) |
| `yarn-attn-factor` | YaRN attn factor | Number | -1.00 | YaRN: scale sqrt(t) or attention magnitude (default: -1.00) |
| `yarn-beta-slow` | YaRN beta slow | Number | -1.00 | YaRN: high correction dim or alpha (default: -1.00) |
| `yarn-beta-fast` | YaRN beta fast | Number | -1.00 | YaRN: low correction dim or beta (default: -1.00) |
| `cache-type-k` | Cache type k | Text | f16 | KV cache data type for K allowed values: f32, f16, bf16, f8_e4m3, q8_0, q4_0, q4_1, iq4_nl, q5_0, q5_1 (default: f16) |
| `cache-type-v` | Cache type v | Text | f16 | KV cache data type for V allowed values: f32, f16, bf16, f8_e4m3, q8_0, q4_0, q4_1, iq4_nl, q5_0, q5_1 (default: f16) |
| `kv-unified-per-slot` | KV unified per slot | Whole number | unset, behavior unchanged | Context limit per parallel slot (default: unset, behavior unchanged). when set without -c/--ctx-size, the shared KV pool is sized to n_parallel*N |
| `ctx-checkpoints` | Context checkpoints | Whole number | 32 | Max number of context checkpoints to create per slot (default: 32) |
| `checkpoint-min-step` | Checkpoint min step | Whole number | 8192, 0 = no minimum | Minimum spacing between context checkpoints in tokens (default: 8192, 0 = no minimum) |
| `kv-unified` | KV unified | On or off | enabled if number of slots is auto | Use single unified KV buffer shared across all sequences (default: enabled if number of slots is auto) |
| `cache-idle-slots` | Cache idle slots | On or off | enabled, requires cache-ram | Save idle slots to the prompt cache on new task, and clear them when using unified KV (default: enabled, requires cache-ram) |
| `context-shift` | Context shift | On or off | disabled | Whether to use context shift on infinite text generation (default: disabled) |
| `cache-prompt` | Cache prompt | On or off | enabled | Whether to enable prompt caching (default: enabled) |
| `cache-reuse` | Cache reuse | Whole number | 0 | Min chunk size to attempt reusing from the cache via KV shifting, requires prompt caching to be enabled (default: 0) [(card)](https://ggml.ai/f0.png) |
| `slot-save-path` | Slot save path | Text | disabled | Path to save slot kv cache (default: disabled) **Warning: Lets requests save chat contents to this folder.** |
| `slot-prompt-similarity` | Slot prompt similarity | Number | 0.10, 0.0 = disabled | How much the prompt of a request must match the prompt of a slot in order to use that slot (default: 0.10, 0.0 = disabled) |
| `cache-list` | Cache list | Not editable |  | Show list of models in cache **A command that prints something and exits, not a setting.** |

</details>

<details><summary><b>Answers</b> (34)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `temp` | Temperature | Number, 0 to 5 | 0.80 | Higher gives more varied answers, lower more predictable ones. Qwen suggests 1.0 with thinking, 0.7 without. |
| `top-p` | Top P | Number, 0.01 to 1 | 0.95, 1.0 = disabled | Leaves out unlikely words. Qwen suggests 0.95 with thinking, 0.8 without. |
| `top-k` | Top K | Whole number, 0 to 1,000,000 | 40, 0 = disabled | Picks from this many likely words. Qwen suggests 20. 0 means no limit. |
| `min-p` | Min P | Number, 0 to 1 | 0.05, 0.0 = disabled | Drops words far less likely than the best one. Qwen suggests 0. |
| `presence-penalty` | Presence penalty | Number, -2 to 2 | 0.00, 0.0 = disabled | Discourages repetition. Qwen suggests 0 with thinking. High values can mix languages. |
| `samplers` | Samplers | Text | penalties;dry;top_n_sigma;top_k;typ_p;top_p;min_p;xtc;temper | Samplers that will be used for generation in the order, separated by ';' (default: penalties;dry;top_n_sigma;top_k;typ_p;top_p;min_p;xtc;temperature) |
| `seed` | Seed | Whole number | -1, use random seed for -1 | RNG seed (default: -1, use random seed for -1) |
| `sampler-seq` | Sampler seq | Text | edskypmxt | Simplified sequence for samplers that will be used (default: edskypmxt) |
| `ignore-eos` | Ignore eos | On, or leave out |  | Ignore end of stream token and continue generating (implies --logit-bias EOS-inf) |
| `top-n-sigma` | Top n sigma | Number | -1.00, -1.0 = disabled | Top-n-sigma sampling (default: -1.00, -1.0 = disabled) |
| `xtc-probability` | XTC probability | Number | 0.00, 0.0 = disabled | Xtc probability (default: 0.00, 0.0 = disabled) |
| `xtc-threshold` | XTC threshold | Number | 0.10, 1.0 = disabled | Xtc threshold (default: 0.10, 1.0 = disabled) |
| `typical-p` | Typical p | Number | 1.00, 1.0 = disabled | Locally typical sampling, parameter p (default: 1.00, 1.0 = disabled) |
| `repeat-last-n` | Repeat last n | Whole number | 64, 0 = disabled | Last n tokens to consider for penalize (default: 64, 0 = disabled) |
| `repeat-penalty` | Repeat penalty | Number | 1.00, 1.0 = disabled | Penalize repeat sequence of tokens (default: 1.00, 1.0 = disabled) |
| `frequency-penalty` | Frequency penalty | Number | 0.00, 0.0 = disabled | Repeat alpha frequency penalty (default: 0.00, 0.0 = disabled) |
| `dry-multiplier` | DRY multiplier | Number | 0.00, 0.0 = disabled | Set DRY sampling multiplier (default: 0.00, 0.0 = disabled) |
| `dry-base` | DRY base | Number | 1.75 | Set DRY sampling base value (default: 1.75) |
| `dry-allowed-length` | DRY allowed length | Whole number | 2 | Set allowed length for DRY sampling (default: 2) |
| `dry-penalty-last-n` | DRY penalty last n | Whole number | 64, 0 = disable | Set DRY penalty for the last n tokens (default: 64, 0 = disable) |
| `dry-sequence-breaker` | DRY sequence breaker | Text |  | Add sequence breaker for DRY sampling, clearing out default breakers ('\n', ':', '"', '*') in the process; use "none" to not use any sequence breakers |
| `adaptive-target` | Adaptive target | Number | -1.00 | Adaptive-p: select tokens near this probability (valid range 0.0 to 1.0; negative = disabled) (default: -1.00) |
| `adaptive-decay` | Adaptive decay | Number | 0.90 | Adaptive-p: decay rate for target adaptation over time. lower values are more reactive, higher values are more stable. (valid range 0.0 to 0.99) (default: 0.90) |
| `dynatemp-range` | Dynatemp range | Number | 0.00, 0.0 = disabled | Dynamic temperature range (default: 0.00, 0.0 = disabled) |
| `dynatemp-exp` | Dynatemp exp | Number | 1.00 | Dynamic temperature exponent (default: 1.00) |
| `mirostat` | Mirostat | Whole number | 0, 0 = disabled, 1 = Mirostat, 2 = Mirostat 2.0 | Use Mirostat sampling. Top K, Nucleus and Locally Typical samplers are ignored if used. (default: 0, 0 = disabled, 1 = Mirostat, 2 = Mirostat 2.0) |
| `mirostat-lr` | Mirostat lr | Number | 0.10 | Mirostat learning rate, parameter eta (default: 0.10) |
| `mirostat-ent` | Mirostat ent | Number | 5.00 | Mirostat target entropy, parameter tau (default: 5.00) |
| `logit-bias` | Logit bias | Text |  | Modifies the likelihood of token appearing in the completion, i.e. `--logit-bias 15043+1` to increase likelihood of token ' Hello', or `--logit-bias 15043-1` to decrease likelihood of token ' Hello' |
| `grammar` | Grammar | Text |  | BNF-like grammar to constrain generations (see samples in grammars/ dir) |
| `grammar-file` | Grammar file | Text |  | File to read grammar from |
| `json-schema` | JSON schema | Text |  | JSON schema to constrain generations (https://json-schema.org/), e.g. `{"type": "object"}` for any JSON object |
| `json-schema-file` | JSON schema file | Text |  | File containing a JSON schema to constrain generations (https://json-schema.org/), e.g. `{"type": "object"}` for any JSON object |
| `backend-sampling` | Backend sampling | On, or leave out | disabled | Enable backend sampling (experimental) (default: disabled) |

</details>

<details><summary><b>Thinking and chat format</b> (15)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `reasoning-budget` | Thinking limit | Whole number, -1 to 1,048,576 | -1 | Thinking stops here and the answer starts. 0 turns thinking off, -1 means no limit. |
| `escape` | Escape | On or off | true | Whether to process escapes sequences (\n, \r, \t, \', \", \\) (default: true) |
| `reverse-prompt` | Reverse prompt | Text |  | Halt generation at PROMPT, return control in interactive mode |
| `special` | Special | On, or leave out | false | Special tokens output enabled (default: false) |
| `chat-template-kwargs` | Chat template kwargs | Text |  | Sets additional params for the json template parser, must be a valid json object string, e.g. '{"key1":"value1","key2":"value2"}' |
| `jinja` | Jinja | On or off | enabled | Whether to use jinja template engine for chat (default: enabled) |
| `reasoning-format` | Reasoning format | Text | auto | Controls whether thought tags are allowed and/or extracted from the response, and in which format they're returned; one of: - none: leaves thoughts unparsed in `message.content` - deepseek: puts thoughts in `message.reasoning_content` - deepseek-legacy: keeps `&lt;think>` tags in `message.content` ... |
| `reasoning` | Reasoning | on, off, auto |  | Use reasoning/thinking in the chat ('on', 'off', or 'auto', default: 'auto' (detect from template)) |
| `reasoning-effort` | Reasoning effort | Text | default | Reasoning effort level given to the chat template: 'default' to keep the template default, or a level such as 'minimal', 'low', 'medium', 'high', 'xhigh' or 'max' (default: default) |
| `reasoning-budget-message` | Reasoning budget message | Text | none | Message injected before the end-of-thinking tag when reasoning budget is exhausted (default: none) |
| `reasoning-preserve` | Reasoning preserve | On or off | enabled | Preserve reasoning trace in the full history, not just the last assistant message (default: enabled) compatible with certain templates having 'supports_preserve_reasoning' capability example: https://docs.z.ai/guides/capabilities/thinking-mode#preserved-thinking |
| `chat-template` | Chat template | Text | template taken from model's metadata | Set custom jinja chat template (default: template taken from model's metadata) if suffix/prefix are specified, template will be disabled only commonly used templates are accepted (unless --jinja is set before this flag): list of built-in templates: bailing, bailing-think, bailing2, chatglm3, ... |
| `chat-template-file` | Chat template file | Text | template taken from model's metadata | Set custom jinja chat template file (default: template taken from model's metadata) if suffix/prefix are specified, template will be disabled only commonly used templates are accepted (unless --jinja is set before this flag): list of built-in templates: bailing, bailing-think, bailing2, chatglm3, ... |
| `skip-chat-parsing` | Skip chat parsing | On or off | disabled | Force a pure content parser, even if a Jinja template is specified; model will output everything in the content section, including any reasoning and/or tool calls (default: disabled) |
| `prefill-assistant` | Prefill assistant | On or off | prefill enabled | Whether to prefill the assistant's response if the last message is an assistant message (default: prefill enabled) when this flag is set, if the last message is an assistant message then it will be treated as a full message and not prefilled |

</details>

<details><summary><b>Guessing ahead</b> (50)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `spec-draft-n-max` | Tokens guessed ahead | Whole number, 1 to 64 | 3 | The model guesses this many tokens, then checks them. 2 or 3 suits most models. More helps only when the guesses are good. |
| `spec-draft-type-k` | Guessing draft type k | Text | f16 | KV cache data type for K for the draft model allowed values: f32, f16, bf16, f8_e4m3, q8_0, q4_0, q4_1, iq4_nl, q5_0, q5_1 (default: f16) |
| `spec-draft-type-v` | Guessing draft type v | Text | f16 | KV cache data type for V for the draft model allowed values: f32, f16, bf16, f8_e4m3, q8_0, q4_0, q4_1, iq4_nl, q5_0, q5_1 (default: f16) |
| `spec-draft-hf` | Guessing draft Hugging Face | Text | unused | Same as --hf-repo, but for the draft model (default: unused) **Warning: Downloads a file from the internet the next time the model loads.** |
| `spec-draft-threads` | Guessing draft threads | Whole number | same as --threads | Number of threads to use during generation (default: same as --threads) |
| `spec-draft-threads-batch` | Guessing draft threads batch | Whole number | same as --threads-draft | Number of threads to use during batch and prompt processing (default: same as --threads-draft) |
| `spec-draft-cpu-mask` | Guessing draft CPU mask | Text | same as --cpu-mask | Draft model CPU affinity mask. Complements cpu-range-draft (default: same as --cpu-mask) |
| `spec-draft-cpu-range` | Guessing draft CPU range | Text |  | Ranges of CPUs for affinity. Complements --cpu-mask-draft |
| `spec-draft-cpu-strict` | Guessing draft CPU strict | 0, 1 | same as --cpu-strict | Use strict CPU placement for draft model (default: same as --cpu-strict) |
| `spec-draft-prio` | Guessing draft Priority | Whole number | 0 | Set draft process/thread priority : 0-normal, 1-medium, 2-high, 3-realtime (default: 0) |
| `spec-draft-poll` | Guessing draft poll | 0, 1 | same as --poll | Use polling to wait for draft model work (default: same as --poll) |
| `spec-draft-cpu-mask-batch` | Guessing draft CPU mask batch | Text | same as --cpu-mask | Draft model CPU affinity mask. Complements cpu-range-draft (default: same as --cpu-mask) |
| `spec-draft-cpu-strict-batch` | Guessing draft CPU strict batch | 0, 1 | --cpu-strict-draft | Use strict CPU placement for draft model (default: --cpu-strict-draft) |
| `spec-draft-prio-batch` | Guessing draft Priority batch | Whole number | 0 | Set draft process/thread priority : 0-normal, 1-medium, 2-high, 3-realtime (default: 0) |
| `spec-draft-poll-batch` | Guessing draft poll batch | 0, 1 | --poll-draft | Use polling to wait for draft model work (default: --poll-draft) |
| `spec-draft-override-tensor` | Guessing draft override tensor | Text |  | Override tensor buffer type for draft model |
| `spec-draft-cpu-moe` | Guessing draft CPU MoE | On, or leave out |  | Keep all Mixture of Experts (MoE) weights in the CPU for the draft model |
| `spec-draft-n-cpu-moe` | Guessing draft n CPU MoE | Whole number |  | Keep the Mixture of Experts (MoE) weights of the first N layers in the CPU for the draft model |
| `spec-draft-n-min` | Guessing draft n min | Whole number | 0 | Minimum number of draft tokens to use for speculative decoding (default: 0) |
| `spec-draft-n-ubatch` | Guessing draft n ubatch | Whole number | 0 - same as --n-ubatch | Physical maximum batch size of the draft context, use a smaller value to spare VRAM (default: 0 - same as --n-ubatch) |
| `spec-synth-len` | Guessing synth len | Whole number |  | Target mean synthetic acceptance length, including the target token (benchmarking only) |
| `spec-synth-rates` | Guessing synth rates | Text |  | Comma-separated unconditional per-position synthetic acceptance probabilities (benchmarking only) |
| `spec-draft-p-split` | Guessing draft p split | Number | 0.10 | Speculative decoding split probability (default: 0.10) |
| `spec-draft-p-min` | Guessing draft p min | Number | 0.00 | Minimum speculative decoding probability (greedy) (default: 0.00) |
| `spec-draft-backend-sampling` | Guessing draft backend sampling | On or off | enabled | Offload draft sampling to the backend (default: enabled) |
| `spec-draft-sampling` | Guessing draft sampling | greedy, probabilistic | greedy | How the draft is sampled: greedy takes its argmax, probabilistic samples it and has the target verify by rejection sampling (default: greedy) |
| `spec-draft-device` | Guessing draft device | Text |  | Comma-separated list of devices to use for offloading the draft model (none = don't offload, default: follows --device) use --list-devices to see a list of available devices |
| `spec-draft-ngl` | Guessing draft GPU layers | Text | auto | Max. number of draft model layers to store in VRAM, either an exact number, 'auto', or 'all' (default: auto) |
| `spec-draft-model` | Guessing draft model | Text | unused | Draft model for speculative decoding (default: unused) |
| `spec-type` | Guessing type | Text | none | Comma-separated list of types of speculative decoding to use (default: none) |
| `spec-ngram-mod-n-min` | Guessing ngram mod n min | Whole number | 48 | Minimum number of ngram tokens to use for ngram-based speculative decoding (default: 48) |
| `spec-ngram-mod-n-max` | Guessing ngram mod n max | Whole number | 64 | Maximum number of ngram tokens to use for ngram-based speculative decoding (default: 64) |
| `spec-ngram-mod-n-match` | Guessing ngram mod n match | Whole number | 24 | Ngram-mod lookup length (default: 24) |
| `spec-ngram-simple-size-n` | Guessing ngram simple size n | Whole number | 12 | Ngram size N for ngram-simple speculative decoding, length of lookup n-gram (default: 12) |
| `spec-ngram-simple-size-m` | Guessing ngram simple size m | Whole number | 48 | Ngram size M for ngram-simple speculative decoding, length of draft m-gram (default: 48) |
| `spec-ngram-simple-min-hits` | Guessing ngram simple min hits | Whole number | 1 | Minimum hits for ngram-simple speculative decoding (default: 1) |
| `spec-ngram-map-k-size-n` | Guessing ngram map k size n | Whole number | 12 | Ngram size N for ngram-map-k speculative decoding, length of lookup n-gram (default: 12) |
| `spec-ngram-map-k-size-m` | Guessing ngram map k size m | Whole number | 48 | Ngram size M for ngram-map-k speculative decoding, length of draft m-gram (default: 48) |
| `spec-ngram-map-k-min-hits` | Guessing ngram map k min hits | Whole number | 1 | Minimum hits for ngram-map-k speculative decoding (default: 1) |
| `spec-ngram-map-k4v-size-n` | Guessing ngram map k4v size n | Whole number | 12 | Ngram size N for ngram-map-k4v speculative decoding, length of lookup n-gram (default: 12) |
| `spec-ngram-map-k4v-size-m` | Guessing ngram map k4v size m | Whole number | 48 | Ngram size M for ngram-map-k4v speculative decoding, length of draft m-gram (default: 48) |
| `spec-ngram-map-k4v-min-hits` | Guessing ngram map k4v min hits | Whole number | 1 | Minimum hits for ngram-map-k4v speculative decoding (default: 1) |
| `lookup-cache-static` | Lookup cache static | Text |  | Path to static lookup cache to use for lookup decoding (not updated by generation) |
| `lookup-cache-dynamic` | Lookup cache dynamic | Text |  | Path to dynamic lookup cache to use for lookup decoding (updated by generation) |
| `spec-default` | Guessing default | On, or leave out |  | Enable default speculative decoding config |
| `draft` | Draft | Not editable |  | The argument has been removed. use --spec-draft-n-max or --spec-ngram-mod-n-max |
| `draft-min` | Draft min | Not editable |  | The argument has been removed. use --spec-draft-n-min or --spec-ngram-mod-n-min |
| `spec-ngram-size-n` | Guessing ngram size n | Not editable |  | The argument has been removed. use the respective --spec-ngram-*-size-n or --spec-ngram-mod-n-match |
| `spec-ngram-size-m` | Guessing ngram size m | Not editable |  | The argument has been removed. use the respective --spec-ngram-*-size-m |
| `spec-ngram-min-hits` | Guessing ngram min hits | Not editable |  | The argument has been removed. use the respective --spec-ngram-*-min-hits |

</details>

<details><summary><b>Processor</b> (13)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `threads` | Processor threads | Whole number, -1 to 1,024 | -1 | Used for the layers kept in system RAM. Your processor's number of fast cores is a good start. -1 lets llama.cpp choose. |
| `threads-batch` | Threads batch | Whole number | same as --threads | Number of threads to use during batch and prompt processing (default: same as --threads) |
| `cpu-mask` | CPU mask | Text | "" | CPU affinity mask: arbitrarily long hex. Complements cpu-range (default: "") |
| `cpu-range` | CPU range | Text |  | Range of CPUs for affinity. Complements --cpu-mask |
| `cpu-strict` | CPU strict | 0, 1 | 0 | Use strict CPU placement (default: 0) |
| `prio` | Priority | Whole number | 0 | Set process/thread priority : low(-1), normal(0), medium(1), high(2), realtime(3) (default: 0) |
| `poll` | Poll | Whole number, 0 to 100 |  | Use polling level to wait for work (0 - no polling, default: 50) |
| `cpu-mask-batch` | CPU mask batch | Text | same as --cpu-mask | CPU affinity mask: arbitrarily long hex. Complements cpu-range-batch (default: same as --cpu-mask) |
| `cpu-range-batch` | CPU range batch | Text |  | Ranges of CPUs for affinity. Complements --cpu-mask-batch |
| `cpu-strict-batch` | CPU strict batch | 0, 1 | same as --cpu-strict | Use strict CPU placement (default: same as --cpu-strict) |
| `prio-batch` | Priority batch | Whole number | 0 | Set process/thread priority : 0-normal, 1-medium, 2-high, 3-realtime (default: 0) |
| `poll-batch` | Poll batch | 0, 1 | same as --poll | Use polling to wait for work (default: same as --poll) |
| `numa` | NUMA | Text |  | Attempt optimizations that help on some NUMA systems - distribute: spread execution evenly over all nodes - isolate: only spawn threads on CPUs on the node that execution started on - numactl: use the CPU map provided by numactl if run without this previously, it is recommended to drop the system ... |

</details>

<details><summary><b>Pictures and video</b> (13)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `image-max-tokens` | Picture detail | Whole number, 1 to 65,536 | read from model | Higher reads small text better but takes longer and uses more graphics memory. |
| `mmproj` | Picture reader | Text |  | Path to a multimodal projector file. see tools/mtmd/README.md note: if -hf is used, this argument can be omitted |
| `mmproj-url` | Picture reader address | Text |  | URL to a multimodal projector file. see tools/mtmd/README.md **Warning: Downloads a file from the internet the next time the model loads.** |
| `mmproj-auto` | Picture reader auto | On or off | enabled | Whether to use multimodal projector file (if available), useful when using -hf (default: enabled) |
| `mmproj-offload` | Picture reader offload | On or off | enabled | Whether to enable GPU offloading for multimodal projector (default: enabled) |
| `mmproj-device` | Picture reader device | Text |  | Device to use for multimodal projector (none = don't offload, default: follows --device) use --list-devices to see a list of available devices |
| `image-min-tokens` | Image min tokens | Whole number | read from model | Minimum number of tokens each image can take, only used by vision models with dynamic resolution (default: read from model) |
| `mtmd-batch-max-tokens` | Media batch max tokens | Whole number | 1024 | Maximum number of image tokens per batch when encoding images (default: 1024) |
| `video-fps` | Video frames per second | Number | 4.0 | Target video frame rate (default: 4.0) |
| `video-timestamp-interval` | Video timestamp interval | Whole number | 5000 | Interval in milliseconds between text timestamps (default: 5000) |
| `video-ffmpeg-dir` | Video ffmpeg folder | Text | search in PATH | Path to the directory containing ffmpeg and ffprobe (default: search in PATH) |
| `media-path` | Media path | Text | disabled | Directory for loading local media files; files can be accessed via file:// URLs using relative paths (default: disabled) **Warning: Lets requests read files from this folder.** |
| `media-allow-private-urls` | Media allow private urls | On, or leave out | disabled, only public addresses | Allow http(s) media URLs (e.g. image_url) that point to local or private addresses (default: disabled, only public addresses) **Warning: Lets requests fetch files from devices on your home network.** |

</details>

<details><summary><b>Model files</b> (16)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `override-kv` | Override KV | Text |  | Advanced option to override model metadata by key. to specify multiple overrides, either use comma-separated values. types: int, float, bool, str. example: --override-kv tokenizer.ggml.add_bos_token=bool:false,tokenizer.ggml.add_eos_token=bool:false |
| `model` | Model | Text |  | Model path to load |
| `ple` | PLE | Text |  | Extra GGUF shards for the model, comma separated; may be given more than once paths may live anywhere, including on different drives; --ple is an alias for --shard |
| `model-url` | Model address | Text | unused | Model download url (default: unused) **Warning: Downloads a file from the internet the next time the model loads.** |
| `docker-repo` | Docker repo | Text | unused | Docker Hub model repository. repo is optional, default to ai/. quant is optional, default to :latest. example: gemma3 (default: unused) **Warning: Downloads a file from the internet the next time the model loads.** |
| `hf-repo` | Hugging Face repo | Text | unused | Hugging Face model repository; quant is optional, case-insensitive, default to Q4_K_M, or falls back to the first file in the repo if Q4_K_M doesn't exist. mmproj is also downloaded automatically if available. to disable, add --no-mmproj example: ggml-org/GLM-4.7-Flash-GGUF:Q4_K_M (default: unused) **Warning: Downloads a file from the internet the next time the model loads.** |
| `hf-file` | Hugging Face file | Text | unused | Hugging Face model file. If specified, it will override the quant in --hf-repo (default: unused) **Warning: Downloads a file from the internet the next time the model loads.** |
| `offline` | Offline | On, or leave out |  | Offline mode: forces use of cache, prevents network access |
| `tags` | Tags | Text |  | Set model tags, comma-separated (informational, not used for routing) |
| `hf-token` | Hugging Face token | Not editable | value from HF_TOKEN environment variable | Hugging Face access token (default: value from HF_TOKEN environment variable) **A secret. Set the HF_TOKEN environment variable instead.** |
| `alias` | Alias | Not editable |  | Set model name aliases, comma-separated (to be used by API) **The server fills this in from the name in square brackets in models.ini, which Hermes asks for.** |
| `models-dir` | Models folder | Not editable | disabled | Directory containing models for the router server (default: disabled) **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |
| `models-preset` | Models preset | Not editable | disabled | Path to INI file containing model presets for the router server (default: disabled) **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |
| `models-max` | Models max | Not editable | 4, 0 = unlimited | For router server, maximum number of models to load simultaneously (default: 4, 0 = unlimited) **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |
| `models-memory-margin` | Models memory margin | Not editable | 0, 0 = disabled | For router server, MiB of device memory to keep free per device, unload LRU models until a new one fits (default: 0, 0 = disabled) **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |
| `models-autoload` | Models autoload | Not editable | enabled | For router server, whether to automatically load models (default: enabled) **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |

</details>

<details><summary><b>Adapters</b> (6)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `lora` | LoRA | Text |  | Path to LoRA adapter (use comma-separated values to load multiple adapters) |
| `lora-scaled` | LoRA scaled | Text |  | Path to LoRA adapter with user defined scaling (format: FNAME:SCALE,...) note: use comma-separated values |
| `control-vector` | Control vector | Text |  | Add a control vector note: use comma-separated values to add multiple control vectors |
| `control-vector-scaled` | Control vector scaled | Text |  | Add a control vector with user defined scaling SCALE note: use comma-separated values (format: FNAME:SCALE,...) |
| `lora-init-without-apply` | LoRA init without apply | On, or leave out | disabled | Load LoRA adapters without applying them (apply later via POST /lora-adapters) (default: disabled) |
| `control-vector-layer-range` | Control vector layer range | Not editable |  | Layer range to apply the control vector(s) to, start and end inclusive **Needs two values, which llama.cpp doesn't support in models.ini.** |

</details>

<details><summary><b>Embeddings, search and speech</b> (8)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `spm-infill` | Spm infill | On, or leave out | disabled | Use Suffix/Prefix/Middle pattern for infill (instead of Prefix/Suffix/Middle) as some models prefer this. (default: disabled) |
| `pooling` | Pooling | none, mean, cls, last, rank |  | Pooling type for embeddings, use model default if unspecified |
| `embd-normalize` | Embedding normalize | Whole number | 2 | Normalisation for embeddings (default: 2) (-1=none, 0=max absolute int16, 1=taxicab, 2=euclidean, >2=p-norm) |
| `embedding` | Embedding | On, or leave out | disabled | Restrict to only support embedding use case; use only with dedicated embedding models (default: disabled) |
| `rerank` | Rerank | On, or leave out | disabled | Enable reranking endpoint on server (default: disabled) |
| `tts-lang` | Speech lang | Text |  | Language (ISO 639-1) for audio generation see docs/multimodal/tts.md for per-model usage notes |
| `tts-voice` | Speech voice | Text |  | Voice for audio generation (model-dependent) see docs/multimodal/tts.md for per-model usage notes |
| `embd-gemma-default` | Embedding gemma default | Not editable |  | Use default EmbeddingGemma model (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |

</details>

<details><summary><b>Server</b> (23)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `sleep-idle-seconds` | Free the card after | Whole number, -1 to 2,592,000 | -1; -1 = disabled | The next message then takes longer, while the model loads. -1 never frees it. |
| `parallel` | Chats at once | Whole number, -1 to 256 | -1, -1 = auto | How many replies the model writes at the same time. They share the context length. -1 lets llama.cpp choose. **Warning: Two or more at once crashed the graphics card with this model (llama.cpp issue 33673). The check after saving won't catch it.** |
| `reuse-port` | Reuse port | On, or leave out | disabled | Allow multiple sockets to bind to the same port (default: disabled) |
| `path` | Path | Text |  | Path to serve static files from (default: ) |
| `cors-origins` | CORS origins | Text | * | Comma-separated list of allowed origins for CORS (default: *) if set to special value 'localhost', only allow same-origin requests (e.g. the built-in UI) **Warning: Websites open in your browser could use the model.** |
| `cors-methods` | CORS methods | Text | GET, POST, DELETE, OPTIONS | Comma-separated list of allowed methods for CORS (default: GET, POST, DELETE, OPTIONS) |
| `cors-headers` | CORS headers | Text | * | Comma-separated list of allowed headers for CORS (default: *) |
| `cors-credentials` | CORS credentials | On or off | enabled | Whether to allow credentials for CORS (default: enabled) note: if this is enabled and --cors-origins is set to * (default), the Origin header will be echoed back, and credentials will always be allowed |
| `api-prefix` | API prefix | Text |  | Prefix path the server serves from, without the trailing slash (default: ) |
| `timeout` | Timeout | Whole number | 3600 | Server read/write timeout in seconds (default: 3600) |
| `sse-ping-interval` | SSE ping interval | Whole number |  | Server SSE ping interval in seconds (-1 = disabled, default: 30) |
| `threads-http` | Threads HTTP | Whole number | -1 | Number of threads used to process HTTP requests (default: -1) |
| `metrics` | Metrics | On, or leave out | disabled | Enable prometheus compatible metrics endpoint (default: disabled) |
| `props` | Props | On, or leave out | disabled | Enable changing global properties via POST /props (default: disabled) |
| `slots` | Slots | On or off | enabled | Expose slots monitoring endpoint (default: enabled) |
| `host` | Host | Not editable | 127.0.0.1 | IP addresses to listen on, comma-separated, or UNIX socket paths ending in .sock; with multiple TCP addresses, :: binds IPv6 only; overlapping addresses result in undefined behavior (default: 127.0.0.1) **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |
| `port` | Port | Not editable | 9931 | Port to listen (default: 9931) **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |
| `connect` | Connect | Not editable | disabled | (experimental) open a peer-to-peer tunnel for server using llama-connect (default: disabled) **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |
| `connect-code` | Connect code | Not editable | generate a new one for each run | Manually specify a 40-character code for --connect (default: generate a new one for each run) **Belongs to the main server, not one model. Set it in start-qwen4.ps1. It can hold a secret, so this app doesn't show it.** |
| `api-key` | API key | Not editable | none | API key to use for authentication, multiple keys can be provided as a comma-separated list (default: none) **Belongs to the main server, not one model. Set it in start-qwen4.ps1. It can hold a secret, so this app doesn't show it.** |
| `api-key-file` | API key file | Not editable | none | Path to file containing API keys, one per line; lines starting with a hash are treated as comments (default: none) **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |
| `ssl-key-file` | SSL key file | Not editable |  | Path to file a PEM-encoded SSL private key **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |
| `ssl-cert-file` | SSL cert file | Not editable |  | Path to file a PEM-encoded SSL certificate **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |

</details>

<details><summary><b>Tools and web page</b> (12)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `ui-config` | Web page config | Text |  | JSON that provides default UI settings (overrides UI defaults) |
| `ui-config-file` | Web page config file | Text |  | JSON file that provides default UI settings (overrides UI defaults) |
| `ui-mcp-proxy` | Web page MCP proxy | On or off | disabled | Experimental: whether to enable MCP CORS proxy, for Llama Chat to reach public MCP servers without CORS headers; local and private addresses are refused unless --ui-mcp-proxy-allow-private-urls is set - do not enable in untrusted environments (default: disabled) note: for security reasons, this ... **Warning: Lets web pages reach other servers through this one.** |
| `ui-mcp-proxy-allow-private-urls` | Web page MCP proxy allow private urls | On, or leave out | disabled, only public addresses | Allow the MCP CORS proxy to reach local or private addresses (e.g. MCP servers on localhost or LAN) - anyone who can reach the proxy can then reach your local network (default: disabled, only public addresses) note: only has effect with --ui-mcp-proxy **Warning: Lets web pages reach devices on your home network through this server.** |
| `tools` | Tools | Text | no tools | Experimental: whether to enable built-in tools for AI agents - do not enable in untrusted environments (default: no tools) specify "all" to enable all tools available tools: read_file, file_glob_search, grep_search, exec_shell_command, write_file, edit_file, get_info note: for security reasons, ... **Warning: Lets anything that can reach the server read files, and with some tools change files or run commands, on this PC.** |
| `tools-runtime` | Tools runtime | Text | none, use host environment | Experimental: run tools in a separate runtime environment (default: none, use host environment) available options: 'docker:&lt;image>', 'podman:&lt;image>': spin up a new container and reuse it for all invocations, clean up on server exit 'docker-container:&lt;id>', 'podman-container:&lt;id>': use an existing ... |
| `allow-unauthenticated-tools` | Allow unauthenticated tools | On, or leave out | disabled | Allow server tools, MCP servers or MCP proxy on a non-loopback address without an API key - only for trusted networks (default: disabled) **Warning: Lets programs use the server's tools without a key.** |
| `agent` | Agent | On or off | disabled | Whether to enable CORS proxy and all built-in tools - do not enable in untrusted environments (default: disabled) note: for security reasons, this will limit --cors-origins to localhost by default **Warning: Turns on every built-in tool, including ones that change files and run commands on this PC.** |
| `ui-agent` | Web page agent | On, or leave out | disabled | Enable agent mode in Llama Chat with nothing enabled on the server: the tools that run in the browser and MCP servers the browser reaches itself, no server tools and no MCP proxy (default: disabled) note: not needed with --agent, --tools or --ui-mcp-proxy, they enable agent mode in Llama Chat too **Warning: Lets the built-in chat page use browser tools and MCP servers.** |
| `ui` | Web page | On or off | enabled | Whether to enable Llama Chat, the built-in chat app (default: enabled) |
| `mcp-servers-config` | MCP servers config | Not editable | none | Experimental: path to JSON file with MCP server definitions (Cursor-compatible format) - do not enable in untrusted environments (default: none) note: for security reasons, this will limit --cors-origins to localhost by default **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |
| `mcp-servers-json` | MCP servers JSON | Not editable | none | Experimental: inline JSON with MCP server definitions (Cursor-compatible format) - do not enable in untrusted environments (default: none) note: for security reasons, this will limit --cors-origins to localhost by default **Belongs to the main server, not one model. Set it in start-qwen4.ps1. It can hold a secret, so this app doesn't show it.** |

</details>

<details><summary><b>Logs</b> (10)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `perf` | Perf | On or off | false | Whether to enable internal libllama performance timings (default: false) |
| `log-disable` | Log disable | On, or leave out |  | Log disable |
| `log-file` | Log file | Text |  | Log to file |
| `log-jsonl` | Log JSONL | On or off | disabled | Log as JSONL (one JSON object per line) to stdout, this also disables colored logging (default: disabled) |
| `verbose` | Verbose | On, or leave out |  | Set verbosity level to infinity (i.e. log all messages, useful for debugging) |
| `verbosity` | Verbosity | Whole number | 3 | Set the verbosity threshold. Messages with a higher verbosity will be ignored. Values: - 0: generic output - 1: error - 2: warning - 3: info - 4: trace (more info) - 5: debug (default: 3) |
| `log-prefix` | Log prefix | On or off |  | Enable prefix in log messages |
| `log-timestamps` | Log timestamps | On or off |  | Enable timestamps in log messages |
| `log-prompts-dir` | Log prompts folder | Text |  | Log prompts to directory (auto-created if not present; only used for debugging, default: disabled) **Warning: Saves the full text of every chat to disk.** |
| `log-colors` | Log colors | Not editable |  | Set colored logging ('on', 'off', or 'auto', default: 'auto') 'auto' enables colors when output is to a terminal **Belongs to the main server, not one model. Set it in start-qwen4.ps1.** |

</details>

<details><summary><b>Other</b> (13)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `help` | Help | Not editable |  | Print usage and exit **A command that prints something and exits, not a setting.** |
| `version` | Version | Not editable |  | Show version and build info **A command that prints something and exits, not a setting.** |
| `completion-bash` | Completion bash | Not editable |  | Print source-able bash completion script for llama.cpp **A command that prints something and exits, not a setting.** |
| `fim-qwen-1.5b-default` | Fim qwen 1.5b default | Not editable |  | Use default Qwen 2.5 Coder 1.5B (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |
| `fim-qwen-3b-default` | Fim qwen 3b default | Not editable |  | Use default Qwen 2.5 Coder 3B (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |
| `fim-qwen-7b-default` | Fim qwen 7b default | Not editable |  | Use default Qwen 2.5 Coder 7B (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |
| `fim-qwen-7b-spec` | Fim qwen 7b Guessing | Not editable |  | Use Qwen 2.5 Coder 7B + 0.5B draft for speculative decoding (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |
| `fim-qwen-14b-spec` | Fim qwen 14b Guessing | Not editable |  | Use Qwen 2.5 Coder 14B + 0.5B draft for speculative decoding (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |
| `fim-qwen-30b-default` | Fim qwen 30b default | Not editable |  | Use default Qwen 3 Coder 30B A3B Instruct (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |
| `gpt-oss-20b-default` | Gpt oss 20b default | Not editable |  | Use gpt-oss-20b (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |
| `gpt-oss-120b-default` | Gpt oss 120b default | Not editable |  | Use gpt-oss-120b (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |
| `vision-gemma-4b-default` | Vision gemma 4b default | Not editable |  | Use Gemma 3 4B QAT (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |
| `vision-gemma-12b-default` | Vision gemma 12b default | Not editable |  | Use Gemma 3 12B QAT (note: can download weights from the internet) **Downloads and switches to a different ready-made model, so it isn't a setting for this one.** |

</details>

<!-- llama:end -->

### Basalt

<!-- basalt:start -->
<details><summary><b>Graphics card and memory</b> (25)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `vram-reserve-mib` | Graphics memory kept free | Whole number, 0 to 98,304 | unset: each model's own spare (700 on Flash-Next, which lowe | Basalt fills the rest of the card with the model. Raise this if other apps need the card. Answers then get slower. |
| `idle-unload` | Free the card after | Number, 1 to 2,592,000 | off | The next message then takes longer, while the model loads. Leave it empty to never free it. |
| `prefill` | Prompt chunk | Text | auto | How many tokens are read at a time. 8192 read long chats fastest on an RTX 3090. |
| `resident-budget-gib` | Model parts kept in RAM | Number, 0 to 1,024 | auto | More can speed up writing, but leaves less RAM for other apps. |
| `max-running` | Chats at once | Whole number, 1 to 64 | 1 | How many replies the model writes at the same time. The others wait their turn. **Warning: More than one chat at once hasn't been tested with this model on this card, and it uses more graphics memory.** |
| `min-free-vram-wait` | Min free VRAM wait | Number | 15 | How long a load waits for the VRAM to come back above `min-free-vram-mib` before it answers 503; the same wait covers a wake from sleep. `0` waits without a limit: the request holds its model's turn until the memory is free, so what ends it is the memory or the server shutting down, not a ceiling. memory floors |
| `gpu` | GPU | Text | GPU 0 alone | Cards, numbered as `nvidia-smi`. The first is the main card; `all` is every visible card in order. Unset with more cards visible: one warning at start. `basalt` and `basalt-bench` take it too. GPUs |
| `gpu-mode` | GPU mode | Text | none | What the cards do together. Required when `gpu` names two or more cards, an error with one. `basalt` and `basalt-bench` take it too. GPUs |
| `gpu-share` | GPU share | Text | by the mode | Relative shares, one positive number per card in the order of `gpu`. `basalt` and `basalt-bench` take it too. GPUs |
| `min-free-vram-mib` | Min free VRAM | Whole number | off | Load an unloaded model only when this much VRAM is free; else 503. |
| `kv-resident` | KV resident | Text | 0 | Qwen3.8-Flash-Next, Qwen4-35B-A3B and Qwen3.8-27B: keep N cells of KV in VRAM and the rest in pinned RAM (`int8`, `k8v5` and `nvfp4` slots share batch windows on Flash-Next/Qwen4-35B-A3B; Qwen3.8-27B keeps the first N positions on the card and reads the rest over the bus, guide). Mistral 5 Nano: ... |
| `stall-seconds` | Stall | Whole number | 60 (0 = never) | End the engine when a served request's heartbeat (a token, a prompt chunk, a verify window) stops for this long, so the server starts it again instead of a stuck kernel holding the GPU. Raise it on a pack whose prompt layers read experts from the SSD: such a layer can take longer than a decode ... |
| `release-vram-commit` | Release VRAM commit | On or off | off | Flash-Next only, Windows. Release eligible GPU eviction backing allocations of at least 64 MiB created after context setup once the model is loaded and between requests. If another program then pushes the engine's VRAM out, the engine can hang. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `ram-reserve-mib` | RAM reserve | Whole number | 2048 | RAM left free for the rest of the system. The expert tiers take what is above it after the engine's own host buffers, and the serving RAM guard holds it. `0` keeps nothing and turns the guard off. memory floors |
| `vram-elastic` | VRAM elastic | On or off | off | Flash-Next only. Hold the expert cache in segments so `POST /v1/vram` can lend VRAM between requests (queued while a request runs). **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `vram-segment-mib` | VRAM segment | Whole number | 512 | Flash-Next only. Segment size for `vram-elastic`. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `expert-cache` | Expert cache | Text | auto | Expert blobs kept in VRAM. `auto` takes what fits after weights, session and reserve. A count is honoured exactly or the start is refused with a one-line message (what fits, the free VRAM, the reserve); it is never trimmed. |
| `peer-exclusive` | Peer exclusive | On or off |  | with --resident-experts: experts on the peer are held only there, not also in RAM (less RAM). The peer is filled from the file; swaps move peer-held experts between the GPUs and RAM through host memory. Auto when not set (on only when it keeps every expert off the SSD). |
| `peer-reserve-mib` | Peer reserve | Text | 600 | VRAM each peer card keeps free (a list gives one value per peer, in `gpu` order) after its experts and prompt buffers. Raise it when the start says the peer's buffers do not fit. GPUs |
| `peer-adapt-swaps` | Peer adapt swaps | Whole number | adapt-swaps | Qwen3.8-Flash-Next and Qwen4-35B-A3B. Most experts one round swaps into the peer card. |
| `mmap-experts` | Mmap experts | On or off | off | Qwen3.8-Flash-Next, Qwen4-35B-A3B and Mistral 5 Nano. Use a file mapping instead of the RAM copy (Mistral 5 keeps VRAM homes pinned and backs off-card experts via mmap). The first rounds after a restart run slower while pages fault in, so drop them from benchmarks. |
| `shared-expert-arena` | Shared expert arena | Text | off | Qwen3.8-Flash-Next and Qwen4-35B-A3B. One shared file for the resident arena across processes (put it on `/dev/shm`). The first engine fills it. Later engines reuse it while the source file is unchanged. After replacing or modifying the pack, use a new arena file. |
| `resident-cpu-experts` | Resident CPU experts | On or off | off (implied by resident-experts) | Qwen3.8-Flash-Next and Qwen4-35B-A3B. With `mmap-experts`: keep RAM-resident experts in ordinary RAM. |
| `resident-experts` | Resident experts | On or off | on with a profile | Qwen3.8-Flash-Next and Qwen4-35B-A3B. Keep experts the GPU does not hold in page-locked RAM. Falls back to a file mapping when RAM is short. |
| `idle-sleep` | Idle sleep | Not editable | off | Sleep after this long idle: VRAM freed, RAM kept, wake in seconds. Linux only. running **Works only on Linux. Use the idle setting that unloads the model instead.** |

</details>

<details><summary><b>Context and cache</b> (39)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `max-context` | Context length | Whole number, 512 to 1,048,576 | 8192 | How much the model can hold at once. Longer uses more memory, and each model has its own limit. Hermes has its own context length: keep it at or below this one, or long chats will fail. |
| `kv` | Chat memory format | Text | Flash-Next fp16, Qwen4-35B-A3B fp16, DeepSeek fp8, Qwen3.8-2 | How the context is stored on the card. Smaller formats leave room for a longer one: int8 takes about half of fp16, nvfp4 about a quarter. Not every model can use every format. |
| `conversation-cache-mib` | Chat cache in RAM | Whole number, 0 to 1,048,576 | 0 (off) | Lets agents take turns without rereading their whole chat. 0 turns it off. |
| `conversation-cache-disk-mib` | Chat cache on the SSD | Whole number, 0 to 4,194,304 | 0 (off) | Holds the chats that don't fit in RAM, so agents resume in about a second. 0 turns it off. **Warning: Keeps chat contents on your SSD, where anything running as you can read them.** |
| `kv-pool` | KV pool | Text | true | A model with a KV pool backs every slot's cells from one pool, each slot reaching the whole `max-context`. `true`: it grows and shrinks with the conversations. A count (`300000`, `"300k"`, `"1M"`): that many tokens of KV held from start, a floor; above it the pool grows and shrinks as with `true`. ... |
| `ple-io` | PLE reading | Text | direct | Qwen4-35B-A3B, DeepSeek and Hy4-flash (the models with an n-gram table). `direct`: rows are read from the SSD in 4 KiB reads, so the table takes no RAM of its own; `ram`: the whole table is locked in RAM at start (in transparent huge pages where the system gives them), which reads its rows faster ... |
| `ple-row-cache` | PLE row cache | Whole number | 1048576 (0 = off) | Qwen4-35B-A3B and DeepSeek V4.1. Bounded cache of fetched n-gram rows with `--ple-io direct`. Row size depends on the pack. The index uses 8 bytes per slot up front; row data is allocated as the cache fills. `--ple-io ram` loads the table instead. |
| `ple-inflight` | PLE inflight | Whole number | 256 | Qwen4-35B-A3B. Outstanding SSD reads of the n-gram table with `ple-io direct`. |
| `kv-disk` | KV disk | Text | none (off) | Qwen3.8-Flash-Next and Qwen4-35B-A3B. Back streamed K/V blocks on disk in `DIR` (unbuffered `DirectFile` I/O), keeping only VRAM resident slots, compact scales, and a small staging ring in RAM. Supports `--kv int8` (codes + scales) and unquantized `--kv fp16` (raw FP16 blocks). Requires an explicit ... **Warning: Keeps chat contents on your SSD, where anything running as you can read them.** |
| `prompt-cache-root` | Prompt cache root | Whole number | 2048 (0 = never) | Checkpoint the end of the system prompt when it is at least this long. |
| `rope-scaling` | RoPE scaling | Text | model's, else none | Flash-Next and Qwen3.8-27B. Extend past the trained length (Qwen3.8-27B: `--max-context` up to 262,144 x `rope-scale`). Fixed for the run, and it changes every position's rotation, short prompts too (precision). **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `rope-scale` | RoPE scale | Number | model's, else 1 | Flash-Next and Qwen3.8-27B. Factor for `linear` and `yarn`. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `rope-freq-base` | RoPE freq base | Number | 0 (model's own) | Flash-Next and Qwen3.8-27B. Raw RoPE values. Leave at 0 unless you know them. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `rope-freq-scale` | RoPE freq scale | Number |  | Flash-Next and Qwen3.8-27B. Raw RoPE values. Leave at 0 unless you know them. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `yarn-orig-ctx` | YaRN orig Context | Number | 0 (the model's 262144), auto, 1, 32, 1 | Flash-Next and Qwen3.8-27B. YaRN parameters, as in llama.cpp. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `yarn-ext-factor` | YaRN ext factor | Number |  | Flash-Next and Qwen3.8-27B. YaRN parameters, as in llama.cpp. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `yarn-attn-factor` | YaRN attn factor | Number |  | Flash-Next and Qwen3.8-27B. YaRN parameters, as in llama.cpp. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `yarn-beta-fast` | YaRN beta fast | Number |  | Flash-Next and Qwen3.8-27B. YaRN parameters, as in llama.cpp. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `yarn-beta-slow` | YaRN beta slow | Number |  | Flash-Next and Qwen3.8-27B. YaRN parameters, as in llama.cpp. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `no-prompt-skip` | No prompt skip | On or off | off | DeepSeek only. Run every row through every layer, the last one up to its attention. Slower; the same math. precision **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `prompt-tight-staging` | Prompt tight staging | On or off | off | Mistral 5 only. On a card without room for the prompt path's expert staging, try to read a long prompt in chunks, with one staging layer or a layer's experts in slices, before decode windows; with more than 64 experts of a layer off the card, one card and every expert layer MXFP4, only the slices ... **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `prompt-replay` | Prompt replay | On or off | off | DeepSeek only. Changes output. A prompt read runs layers 20 to 39 on its last 128 tokens only (and 8 more, which the window rings can step back), with windows clipped there. precision **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `prompt-cache` | Prompt cache | Whole number | 6 | Conversation checkpoints a conversation keeps, about 118 MB of RAM each on Flash-Next. `0` reads every prompt from the start. |
| `checkpoint-pool-mib` | Checkpoint pool | Whole number | 4096 | Page-locked RAM the checkpoints of every slot share, held from start (never more than the slots can hold). The pool is capped by the host RAM the load leaves; Flash-Next holds one conversation's checkpoints before its RAM copy, so the slots never take RAM from the experts. Past it the least ... |
| `conversation-cache-page-lock` | Conversation cache page lock | on, off | on | Page-lock the parked conversation RAM tier. With `"off"` the tier still works and the OS can swap its pages out. |
| `conversation-cache-prefault-mib` | Conversation cache prefault | Whole number | 0 (off) | Optional background preparation of host buffers for Qwen4 and Mistral 5 conversation parking. The ready and in-flight buffers share the RAM cache budget when enabled. |
| `conversation-cache-slots` | Conversation cache slots | Whole number | 4 | Most ordinary parked conversations; idle slots have their own count limit within the same RAM budget. |
| `conversation-cache-min-free-mib` | Conversation cache min free | Whole number | 2560 | Physical RAM kept free when parking. |
| `conversation-cache-min-tokens` | Conversation cache min tokens | Whole number | 0 | Park only conversations of at least this many tokens. |
| `conversation-idle-seconds` | Conversation idle | Whole number | 0 (never) | An idle conversation leaves VRAM once it has had no turn for this long: to RAM or the disk tier when one takes it, else it is dropped. Its cells go back to the KV pool and the expert cache. When a running request wants its room, an expired conversation no tier takes is dropped too, where without ... |
| `conversation-cache-disk-min-tokens` | Conversation cache disk min tokens | Whole number | the model's floor (8192 for most) | Store on disk only conversations of at least this many tokens; RAM parking is unchanged. |
| `conversation-cache-disk-queue-mib` | Conversation cache disk queue | Whole number | 4096 | RAM limit for queued snapshots, including the one being written. Direct writes from a session bypass this limit; a park the RAM tier cannot hold is written from the session (`conversation-cache-park-mode`). Set `conversation-cache-disk-mib` to 0 to disable disk caching. running |
| `conversation-cache-eviction` | Conversation cache eviction | lru, value | lru | Which parked conversation leaves the RAM cache first under pressure: the oldest, or the one whose reuse saves the least prompt reading per MiB kept. |
| `conversation-cache-park-mode` | Conversation cache park mode | auto, stream, image | auto | How a park reaches the disk tier. `auto` streams from the session when the RAM tier cannot hold the image or RAM cannot admit it. It also prefers streaming idle slots on integrated GPUs. `stream` streams wherever the disk tier will take it. `image` holds the whole image in RAM until the writer has it. running |
| `conversation-cache-dir` | Conversation cache folder | Text | model cache folder | Another folder for the disk tier. |
| `prompt-cache-every` | Prompt cache every | Whole number | 0 (off) | On one card, keep up to four checkpoints in RAM at multiples of N tokens so a changed message can resume before the edit. Requires `--prompt-cache`. Muse Glimmer needs a multiple of 2048 to align with its prompt chunks. Qwen4-exp packs (Flash-Next, Qwen4-35B-A3B) need every expert in the expert ... |
| `late-edit-checkpoint` | Late edit checkpoint | On or off | off | Save one earlier boundary for edits near the end of a long text read. Requires one slot, a spare checkpoint and no RAM or disk conversation tier. Mistral 5 Nano uses a completed prompt pass with `prompt-cache-root` from 1 to 256. Muse Glimmer uses the last complete chunk before the turn on one card ... |
| `short-read` | Short read | Whole number | 64 (0 = off) | Flash-Next only. A fresh part of at most N tokens is read through decode windows. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `no-prompt-split` | No prompt split | On or off |  | Qwen4-35B-A3B peer mode: read long prompts entirely on the main card. The peer still computes its experts' rows. |

</details>

<details><summary><b>Answers</b> (10)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `temperature` | Temperature | Number, 0 to 5 | the model file's sampling, else the engine's | Higher gives more varied answers, lower more predictable ones. Hermes can send its own value instead. |
| `top-p` | Top P | Number, 0.01 to 1 |  | Leaves out unlikely words. |
| `top-k` | Top K | Whole number, 0 to 1,000,000 |  | Picks from this many likely words. 0 means no limit. |
| `min-p` | Min P | Number, 0 to 1 |  | Drops words far less likely than the best one. |
| `presence-penalty` | Presence penalty | Number, -2 to 2 |  | Discourages repetition. High values can mix languages. |
| `fit-max-tokens` | Fit max tokens | On or off | off | Clamp `max_tokens` to the remaining context instead of a 400. |
| `frequency-penalty` | Frequency penalty | Number |  | Default for a request that leaves the field out. See sampling. |
| `repetition-penalty` | Repetition penalty | Number |  | Default for a request that leaves the field out. See sampling. |
| `penalty-last-n` | Penalty last n | Whole number |  | Default for a request that leaves the field out. See sampling. |
| `seed` | Seed | Whole number |  | Default for a request that leaves the field out. See sampling. |

</details>

<details><summary><b>Thinking and chat format</b> (12)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `reasoning-budget-tokens` | Thinking limit | Whole number, 0 to 1,048,576 | 0 | Thinking stops here and the answer starts. 0 means no limit. |
| `chat-template-file` | Chat template file | Text | the pack's template | A chat template on disk used instead of the pack's `tokenizer/chat_template.jinja`, or the bundled one when the pack has none. The dialect stays the pack's: the file has to write the markers the model's own template writes (thinking, tool calls, turn ends) for the reply to be parsed. Refused on a ... |
| `grammar` | Grammar | On or off | on | Hold tool calls and JSON formats (`json_object`, `json_schema`) to their schema inside the engine. Without it, other JSON formats are refused with 400. |
| `reasoning-effort` | Reasoning effort | Text | unset (the template's default) | Reasoning effort for requests that name no effort, thinking switch or budget. See sampling. |
| `terse` | Terse | On or off | off | Append the Qwen Sharp terse block to the prompt of a request that sets no `chat_template_kwargs.terse`; a request's own value wins. Qwen4 only. See sampling. |
| `reasoning-wrap-up` | Reasoning wrap up | model, bare | model | At the thinking budget, `bare` writes only the closing marker. `model` adds the model's wrap-up sentence if available and it fits. See sampling. |
| `thinking-loop-tokens` | Thinking loop tokens | Whole number | 256 | End thinking when one token repeats this many times in a row; `0` turns it off. |
| `thinking-max-codeblocks` | Thinking max codeblocks | Whole number | 0 | End thinking once it completes this many fenced code blocks (` ``` `); `0` turns it off (e.g. `6` to `8`). |
| `answer-room` | Answer room | Text | auto | Output tokens kept for closing the thinking and the answer: `auto`, or a fixed number (`0`: none). See sampling. |
| `turn-token` | Turn token | Whole number | the pack's | The token that opens a chat turn; checkpoints go at the last one. |
| `tail-role-token` | Tail role token | Whole number | -1 (off) | A short trailing turn that opens with this token keeps the checkpoint in front of it. |
| `script-filter` | Script filter | auto, ban-cjk, ban-latin, off | off | Suppress cross-lingual script leakage (CJK, Hangul, Kana, Cyrillic, Thai, Arabic, Hebrew, Devanagari) in `--serve` without touching the unhit hot path (hits incur one masked redraw): `auto` applies a `-10` logit penalty on scripts absent from the system/last user turn with adaptive unlock. If the ... **Warning: Changes the model's answers. It hasn't been tested here.** |

</details>

<details><summary><b>Guessing ahead</b> (10)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `mtp-window` | MTP window | Whole number | 32768 (0 = all) | Qwen3.8-Flash-Next and Qwen4-35B-A3B. The MTP drafter attends to the last N cells. |
| `suffix-draft` | Suffix draft | Whole number | 3 (0 = the drafter only) | Every model but GLM, Mistral 5 Nano and Muse Glimmer 1.5. Prompt lookup: fill a window from an earlier repeat of at least N tokens. Its index takes host RAM by `max-context`: 64 MiB per slot at 262,144 tokens. |
| `spec` | Guessing | Whole number | 8 (MTP; 4 on Mistral 5 Nano), 8 with --suffix-draft or 6 wit | Verify windows of at most N tokens (Qwen3.8-27B: up to 16, or 32 with the UBTree drafter). `0` or `1` turns it off. |
| `drafter` | Drafter | mtp, dflash2, dmtp | dmtp on one card or beside a peer when the pack has its sect | A pack with both an MTP and a DFlash 2 block drafter (Qwen4-35B-A3B): which one drafts. `dmtp`: the MTP drafts the first token and a DFlash 2 block the rest behind it; `dmtp` does not run with a layer split or `gpu-mode tensor`. |
| `dmtp-weights` | DMTP weights | bf16, nvfp4 |  | the dmtp drafter's projections: nvfp4 (default) or bf16 (an A/B arm) |
| `draft-vocab` | Draft vocab | Text | Inkling 2 Mini: the shipped data/draft-vocab/inkling2-dflash | The token list the drafter's head scores. Inkling 2 Mini and Mistral 5 Nano: a text list of ids (the DFlash 2 drafter's, the MTP block's), `none` scores the whole vocabulary. Qwen4-35B-A3B: int32 ids (the converter's `--draft-vocab` form, checked at start) in place of the pack's `mtp/draft_vocab`; ... |
| `draft-experts` | Draft experts | Whole number | DeepSeek 32; ERNIE-5.5-Flash sized by the main card's free V | DeepSeek and ERNIE-5.5-Flash. DeepSeek: experts each drafter stage keeps (`0` = all 128). ERNIE-5.5-Flash: hot drafter experts each stage caches on the main card (`0`: none; a larger value is 128; a negative one is the default). **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `relaxed-drafting` | Relaxed drafting | Text | off | Flash-Next only. Changes output. Under sampling, keeps a draft the model gives probability P or more. Greedy, `logit_bias`, JSON and tool calls stay exact. precision **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `mtp-max-t` | MTP max t | Whole number | 0 (= spec) | Flash-Next only. Caps the MTP's own windows. **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `draft-log` | Draft log | Text |  | One line per verify window (width, accepted, time), and a `K` line each time prompt lookup skips the drafter launch (match, proposals, window). **Warning: Writes details of every chat to disk.** |

</details>

<details><summary><b>Processor</b> (7)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `pool-balance` | Pool balance | Whole number | off | With `gpu-mode pool`: the replica holding a prompt's head keeps the request only while it runs at most N more requests than the least busy replica (`0` = always the least busy). Off keeps it while it has a free slot, which can leave siblings idle when every prompt shares a long head (an agent's ... |
| `adapt-every` | Adapt every | Whole number | 1 on a server, 4 with gpu-mode split (0 = off) | Qwen3.8-Flash-Next and Qwen4-35B-A3B. An adaptive round every N windows. adaptive |
| `adapt-decay` | Adapt decay | Number | 0.85 (0.7 with gpu-mode split) | Qwen3.8-Flash-Next and Qwen4-35B-A3B. Factor applied to routing counts after each round. adaptive |
| `prefill-cpu-share` | Prefill CPU share | Number | 0.6 | Qwen3.8-Flash-Next and Qwen4-35B-A3B. Share of streamed prompt experts the CPU computes. Fixed, so output is the same run to run. |
| `adapt-swaps` | Adapt swaps | Whole number | 96 (0 = off) | Qwen3.8-Flash-Next and Qwen4-35B-A3B. Most experts one round swaps into the main GPU. adaptive |
| `pool-workers` | Pool workers | Whole number |  | CPU expert pool worker count. Auto when not set: every physical core except the one the host loop spins on (on a hybrid CPU, with --pool-affinity auto: P-cores minus 1 plus the E-cores, or fewer, down to half the E-cores, so that an eighth of the logical CPUs (at least two) stay free; p-cores: ... |
| `pool-affinity` | Pool affinity | auto, p-cores, all |  | Cores counted for automatic pool sizing (and on hybrid CPUs, p-cores restricts workers to the performance cores): all (physical cores), auto (default, P-cores and E-cores, unpinned) or p-cores (P-cores only). Each count excludes one core for the host. On non-hybrid CPUs all modes count the same ... |

</details>

<details><summary><b>Pictures and video</b> (5)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `vision` | Vision | Text | off | Image input. A GPU number runs a sidecar on that card (a slice of its expert cache). `cpu` is slow. Needs a model with a vision projector. 32 MiB and 64 megapixels per image. running |
| `vision-exe` | Vision program | Text | none | The sidecar encoder executable of a GPU-number or `cpu` `vision`. Default: `basalt-vision` (with the engine's suffix, `.exe` on Windows) beside the engine binary. |
| `vision-cache-mib` | Vision cache | Whole number | 1024 | Server cache for encoded images and videos per encoder. Raise it above the combined embedding size to reuse long videos. Active requests can exceed this budget. Zero drops entries after use. With `media-cache` on, verified bytes also occupy RAM. The engine handle cache has its own limit. |
| `media-cache` | Media cache | On or off | off | With `vision` `dynamic`: an image seen before is sent to the engine as the embeddings it still holds, not encoded again, when the engine supports it. |
| `video-max-tokens` | Video max tokens | Whole number | the model's own video budget, else 8192 | The most image tokens one video takes over all its frames. Video needs `vision` and FFmpeg 6, 7, 8 or 9 on the machine. running |

</details>

<details><summary><b>Model files</b> (5)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `model` | Model | Text | required | The `.basalt` file: weights, tokenizer, chat template, drafter, vision projector and default sampling. |
| `expert-profile` | Expert profile | Text | data/profiles/&lt;arch>-&lt;layers>x&lt;experts>.prof | Which experts start in VRAM. |
| `expert-profile-save` | Expert profile save | Text | off | Qwen4-35B-A3B, Flash-Next and DeepSeek-V4.1. Save learned placement on exit and between requests for the next start. Qwen4 ranks resident experts first. DeepSeek counts decode lookups and reorders only experts of equal size in the same layer. On DeepSeek an explicit `--expert-profile` takes ... |
| `expert-profile-save-every` | Expert profile save every | Number | 10 (0 = on exit only) | Minimum minutes between saves. A periodic save waits for the last active request to finish. Zero saves on exit only. |
| `alias` | Alias | Not editable | name in the file | The model name the API reports. **Hermes asks for the model by this name, so changing it here would cut Hermes off.** |

</details>

<details><summary><b>Adapters</b> (10)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `loop` | Loop | Text | off | Qwen4-35B-A3B loop adapter directory or safetensors file. **Warning: Changes the model's answers. It hasn't been tested here.** |
| `loop-depth` | Loop depth | Whole number | adapter | Core passes up to the trained depth. |
| `loopcd-omega` | LoopCD omega | Number | 0 | LoopCD guidance weight. Zero turns it off. |
| `loopcd-ref` | LoopCD ref | Text | first | Compare to the first or penultimate pass. |
| `loopcd-outlier-thresh` | LoopCD outlier thresh | Number | 8 | LoopCD outlier threshold. Zero turns it off. |
| `lptune` | LPTune | On or off | off | Qwen4-35B or Qwen3.8-27B on one GPU. Applies one live recurrent edit per response and reuses only matching prefill checkpoints. **Warning: Changes the model's answers. It hasn't been tested here.** |
| `lptune-file` | LPTune file | Text | beside the pack | The published Qwen4-35B or Qwen3.8-27B Efficient tensor file for --lptune. |
| `lptune-strength` | LPTune strength | Number | 1 | Finite nonnegative LPTune strength. Zero bypasses the edit. |
| `ablate` | Ablate | Text | off | Flash-Next and Qwen4-35B-A3B: a `controlvector` GGUF of `direction.&lt;layer>` unit rows at layers 1 to the last (layer 0 carries none), projected out of the stream after the FFN write (`h &lt;- h - (h.v) v`). Muse Glimmer 1.5: an OpenUncensored `abliteration_edit.safetensors` of ... **Warning: Changes the model's answers. It hasn't been tested here.** |
| `adapter` | Adapter | Not editable | off | Flash-Next, Qwen4-35B-A3B, Muse Glimmer 1.5, Mistral 5 Nano and DeepSeek 4.1. A LoRA adapter or a control vector beside the model; with `base` in place of `model`, a model name of its own (adapters). **Can hold several values, so edit it in basalt.json.** |

</details>

<details><summary><b>Server</b> (46)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `mock-engine` | Mock engine | Not editable | off | Run a scripted engine instead of a model, for clients and tests; `model` is not needed. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `pool-spread` | Pool spread | Not editable | off | In request pools, route requests without a session ID by load first (a replica with room and no prompt read first), with prompt-prefix matching as the tie-break. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `image-url-host` | Image address host | Not editable | none | Allow `http(s)` image URLs on this host from other machines. image sources **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `image-dir` | Image folder | Not editable | none | Allow image files under this directory from other machines. image sources **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `image-remote-only` | Image remote only | Not editable | off | Treat this machine's requests as remote too. image sources **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `host` | Host | Not editable | 127.0.0.1 | Listen address. `0.0.0.0` serves the network; never without `api-key`. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `script` | Script | Not editable | a short greeting | The mock engine's answers, in turn; the last one repeats. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `port` | Port | Not editable | 8080 | TCP port. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `listen-fd` | Listen fd | Not editable | none | Serve on the listening TCP socket open on this descriptor (systemd socket activation passes `3`) instead of binding `host` and `port`. Anything else stops the start. `web-port` still binds its own port. Linux only. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `web-host` | Web host | Not editable | 127.0.0.1 | The page's listen address. Needs `web-port`. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `web-port` | Web port | Not editable | none (one port) | The page's own port. The page, its data, `/status` and the model controls listen on `web-host`/`web-port` and the client APIs (`/v1/*`, Anthropic, Kobold, `/metrics`) on `host`/`port`; each answers 404 for the other's routes, `/health` answers on both, and `api-key` guards both. Omitted: one port ... **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `tokenizer` | Tokenizer | Not editable | pack/full/tokenizer | The mock engine's tokenizer (a byte tokenizer if absent). **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `open` | Open | Not editable | off | Open the web page when ready. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `more-samplers` | More samplers | Not editable | off | `on`: a request may set `tfs`, `typical`, `top_a`, `xtc_*`, `dynatemp_*` and `smoothing_*` (they need `top_k` 1 to 64); off: such a request gets a 400. sampling **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `gbnf-grammar` | Gbnf grammar | Not editable | off | `on`: a request on any generation API may hold its text to its own `grammar` (GBNF) or `grammar_schema` (a JSON schema); off: such a request gets a 400. The grammar of tools and response formats is `grammar`'s either way. sampling **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `allowed-host` | Allowed host | Not editable | none | Also answer to this `Host` name; `"*"` turns the check off. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `cors-origin` | CORS origin | Not editable | none | Let web pages from this origin call `/v1/*`. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `session-headers` | Session headers | Not editable | none | HTTP headers read first for a request's session id, before the built-in list (`x-opencode-session-id`, `x-session-id`, `x-claude-code-session-id` and others); the request body's `session_id` comes last. The id picks the slot that keeps the conversation. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `max-payload-mib` | Max payload | Not editable | 256 | Largest request body the server reads; a bigger one gets a 413. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `debug` | Debug | Not editable | off | One log line per request, and the raw model text. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `request-lines` | Request lines | Not editable | off | Echo the per-request summary on stdout. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `log-colors` | Log colors | Not editable | auto | ANSI colors in the server console log: `auto` colors a terminal unless `TERM=dumb` or `NO_COLOR` is set, `on` always colors, and `off` turns colors off. Overrides `BASALT_LOG_COLORS`. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `lazy` | Lazy | Not editable | off | Start unloaded; load on the first request. Drops a sidecar encoder. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `model-cache-mib` | Model cache | Not editable | off | Park a model the router switches away from in RAM, up to this many MiB over all parked models (least recently used out first), so switching back is a RAM copy and not an SSD load. Several models and Linux only. models **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `max-loaded-models` | Max loaded models | Not editable | 1 | The most models loaded at once. A request for a loaded model runs at once; one for another model loads it, first ending the models on its cards and, with the count full, the least recently used idle one. Two loaded models never share a card. models **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `max-queue` | Max queue | Not editable | off | The most requests waiting for their model's turn; one more gets a 429 with `Retry-After`. models **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `queue-timeout` | Queue timeout | Not editable | off | The longest a request waits for its model's turn; then it gets a 503 with `Retry-After`. models **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `tfs` | Tfs | Not editable | the model file's sampling, else off | Default for a request that leaves the field out; needs `more-samplers` `on` when it switches the sampler on. Ranges: sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `typical` | Typical | Not editable |  | Default for a request that leaves the field out; needs `more-samplers` `on` when it switches the sampler on. Ranges: sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `top-a` | Top a | Not editable |  | Default for a request that leaves the field out; needs `more-samplers` `on` when it switches the sampler on. Ranges: sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `xtc-threshold` | XTC threshold | Not editable |  | Default for a request that leaves the field out; needs `more-samplers` `on` when it switches the sampler on. Ranges: sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `xtc-probability` | XTC probability | Not editable |  | Default for a request that leaves the field out; needs `more-samplers` `on` when it switches the sampler on. Ranges: sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `dynatemp-min` | Dynatemp min | Not editable |  | Default for a request that leaves the field out; needs `more-samplers` `on` when it switches the sampler on. Ranges: sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `dynatemp-max` | Dynatemp max | Not editable |  | Default for a request that leaves the field out; needs `more-samplers` `on` when it switches the sampler on. Ranges: sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `dynatemp-exponent` | Dynatemp exponent | Not editable |  | Default for a request that leaves the field out; needs `more-samplers` `on` when it switches the sampler on. Ranges: sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `smoothing-factor` | Smoothing factor | Not editable |  | Default for a request that leaves the field out; needs `more-samplers` `on` when it switches the sampler on. Ranges: sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `smoothing-curve` | Smoothing curve | Not editable |  | Default for a request that leaves the field out; needs `more-samplers` `on` when it switches the sampler on. Ranges: sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `thinking-temperature` | Thinking temperature | Not editable | the model file's sampling, else off | Default `thinking_temperature` for a request that leaves it out: the thinking block's temperature; `temperature` applies after `&lt;/think>`. See sampling. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `force-call-on-reopen` | Force call on reopen | Not editable | off | For a model that thinks in blocks: when tools are offered and it opens a second thinking block before saying anything or calling a tool, close the block and force a call, as `tool_choice` `required` would. Off: the model decides. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `totals-file` | Totals file | Not editable | &lt;config>.totals.json next to the config; with several mod | File that keeps the request and token counts across restarts. `none` or `off`: not kept. With no config file and no `totals-file`, the counts are not kept either. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `health-loading` | Health loading | Not editable | 200 | The answer of `GET /health` while a model loads (the start-up load, a swap, a wake): `200` answers 200 with `"loaded": false` and the load's percent; `503` answers 503 with the same fields plus `progress` (0..1) and `message`, for a proxy in front that takes any 200 as ready. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `totals-reset` | Totals reset | Not editable | off | Start the totals fresh: the current file moves to `.prev.json`. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `cost-in` | Cost in | Not editable | 0 | Price of a million input and output tokens, for the dollar figure in the totals. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `cost-out` | Cost out | Not editable |  | Price of a million input and output tokens, for the dollar figure in the totals. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `cost-cache-write` | Cost cache write | Not editable | cost-in | Price of a million new (written) and reused (cache-hit) input tokens. A price given on the command line wins over the one saved in the totals file; `POST /api/pricing` changes them while the server runs. **Belongs to the main server, not one model. Set it under server in basalt.json.** |
| `cost-cache-hit` | Cost cache hit | Not editable |  | Price of a million new (written) and reused (cache-hit) input tokens. A price given on the command line wins over the one saved in the totals file; `POST /api/pricing` changes them while the server runs. **Belongs to the main server, not one model. Set it under server in basalt.json.** |

</details>

<details><summary><b>Logs</b> (8)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `stats` | Stats | On or off |  | Per-token wall time, host phases and the pool's breakdown. |
| `profile` | Profile | On or off |  | GPU stage times per request. Not for A/B timing. |
| `wait-stats` | Wait stats | On or off |  | Host wait times in the decode loop. |
| `gap-warnings` | Gap warnings | Text |  | A warning line per decode gap over N ms (default 50), naming its cause; `all` drops the per-slot limit; at most 1000 lines an hour, then one capped line. `basalt serve --debug` turns it on. |
| `trace-ring` | Trace ring | Text |  | Flight recorder: keeps the last S s of trace events in RAM (default 10, at most 60), dumped to a JSON file by `POST /v1/trace`; the dumps open in ui.perfetto.dev. `basalt serve --debug` turns it on. |
| `trace-dir` | Trace folder | Text |  | Where the trace dumps go (default `basalt-traces`). |
| `trace-gap-ms` | Trace gap | Text |  | A decode gap of MS ms or more dumps the flight recorder on its own too, at most once a minute. |
| `decode-timing` | Decode timing | On or off |  | Qwen4: decode windows, host phases, adaptive swap bytes and the time to the first token by phase. |

</details>

<details><summary><b>Other</b> (3)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `short-text-guard` | Short text guard | On or off | off | DeepSeek-V4.1-Flash-1214 only. Changes output. While prompt and reply together are at most 128 tokens, only the first token uses the 22 experts that serve it. Stops short replies that break off or repeat themselves. precision **Warning: Only works with the models named in its description. Others may ignore it or not load.** |
| `route-tail-skip` | Route tail skip | Text | off | Flash-Next, Qwen4-35B-A3B, DeepSeek, Hy4-flash and ERNIE-5.5-Flash. Changes output. Skips experts no GPU holds when they rank R or lower in every window entry; alone, R is k-1. Flash-Next and Qwen4-35B-A3B: needs the device MoE tail. precision **Warning: Changes the model's answers. It hasn't been tested here.** |
| `route-prior` | Route prior | Text | off | Flash-Next, Qwen4-35B-A3B, DeepSeek, Hy4-flash and ERNIE-5.5-Flash. Changes output. Adds LAMBDA to held experts' router scores; alone, LAMBDA is 0.5 (DeepSeek 0.1, Hy4-flash 0.01, ERNIE-5.5-Flash 0.05). Flash-Next and Qwen4-35B-A3B: needs the device MoE tail. precision **Warning: Changes the model's answers. It hasn't been tested here.** |

</details>

<details><summary><b>Basalt's own tests</b> (52)</summary>

| Key | Name in the app | Takes | Basalt default | What it does |
|---|---|---|---|---|
| `tokens` | Tokens | Not editable | required | The prompt as token ids. **For testing Basalt itself, not for everyday use.** |
| `tokens-file` | Tokens file | Not editable |  | The prompt as token ids. **For testing Basalt itself, not for everyday use.** |
| `ple-delay-us` | PLE delay us | Not editable | 0 | Fault injection: each n-gram row read completes no earlier than U microseconds. Settings of the table's reads (`ple-io`, `ple-row-cache`, `ple-inflight`) are in configuration. **For testing Basalt itself, not for everyday use.** |
| `serve` | Serve | Not editable |  | stay resident and take requests on stdin (the server's mode) **For testing Basalt itself, not for everyday use.** |
| `exp` | Exp | Not editable |  | diagnostics; concur9_logit_hash=1 prints a hash of each accepted row's logits on stderr; beside_loan=1 makes a prompt read beside decoding slots lend cache slots even when the card has room for its buffers **For testing Basalt itself, not for everyday use.** |
| `gpu-plan` | GPU plan | Not editable |  | Print the `--gpu`, `--gpu-mode` and `--gpu-share` choice as JSON, with what the start would place on each card and in RAM (the memory section), and exit. **For testing Basalt itself, not for everyday use.** |
| `plan-reclaim-mib` | Plan reclaim | Not editable | none | With `--gpu-plan`: memory per card, in MiB and by `--gpu` number, to count as free on top of what the driver reports, for a start that replaces processes running now (a server it restarts). GPUs **For testing Basalt itself, not for everyday use.** |
| `stop-eos` | Stop end-of-turn | Not editable | off | Stop at an end-of-turn token. **For testing Basalt itself, not for everyday use.** |
| `eos-ids` | End-of-turn ids | Not editable | the pack's | The end-of-turn tokens. **For testing Basalt itself, not for everyday use.** |
| `max-new` | Max new | Not editable | 16 | Tokens to generate. **For testing Basalt itself, not for everyday use.** |
| `greedy` | Greedy | Not editable | on | Argmax decoding. **For testing Basalt itself, not for everyday use.** |
| `dump-residual` | Dump residual | Not editable |  | Write residual or head inputs as f32, for bisecting. **For testing Basalt itself, not for everyday use.** |
| `dump-routing` | Dump routing | Not editable |  | Routed expert ids and weights per layer and position. **For testing Basalt itself, not for everyday use.** |
| `no-capture` | No capture | Not editable |  | Run layers directly, not as graphs. Needs `--no-pool`. **For testing Basalt itself, not for everyday use.** |
| `vision-external` | Vision external | Not editable | off | The server takes images whose embeddings come from `basalt-vision --model FILE` (the server's `vision` with a GPU number starts it). **For testing Basalt itself, not for everyday use.** |
| `no-pool` | No pool | Not editable |  | Skip the CPU expert pool: the GPU-only floor. **For testing Basalt itself, not for everyday use.** |
| `dump-mixed` | Dump mixed | Not editable |  | Write residual or head inputs as f32, for bisecting. **For testing Basalt itself, not for everyday use.** |
| `dump-final-r` | Dump final r | Not editable |  | Write residual or head inputs as f32, for bisecting. **For testing Basalt itself, not for everyday use.** |
| `stage-timing` | Stage timing | Not editable |  | Per-stage shares by kernel count. Needs `--no-capture`. **For testing Basalt itself, not for everyday use.** |
| `graph-only` | Graph only | Not editable |  | Time the per-layer `pre` graphs only. **For testing Basalt itself, not for everyday use.** |
| `gpu-only-full` | GPU only full | Not editable |  | Replay every graph and the head, no pool: the per-token GPU floor. Not with `gpu-mode split`. **For testing Basalt itself, not for everyday use.** |
| `reproducible` | Reproducible | Not editable |  | Decisions that otherwise follow measured times use fixed costs: the draft policy prices a window by its size's prior shape, batch rounds take their fixed rules, the adaptive tier takes each step at a fixed round (waiting for its copies), the prompt split keeps its first cut, and the expert split ... **For testing Basalt itself, not for everyday use.** |
| `force-zero-doorbell` | Force zero doorbell | Not editable |  | Scheduling test on a card that cannot hold every expert. The output is wrong by design. **For testing Basalt itself, not for everyday use.** |
| `ppl-base` | PPL base | Not editable |  | Base file for `ppl=` requests (wikitext KLD), and where `ppl=` and `score=` requests write rows. **For testing Basalt itself, not for everyday use.** |
| `ppl-out` | PPL out | Not editable |  | Base file for `ppl=` requests (wikitext KLD), and where `ppl=` and `score=` requests write rows. **For testing Basalt itself, not for everyday use.** |
| `gpu-stages` | GPU stages | Not editable |  | Time each layer's three graphs, print, exit. Not with `gpu-mode split`. **For testing Basalt itself, not for everyday use.** |
| `diag-batch-check` | Diag batch check | Not editable |  | With N sessions (2 or more: `--max-running N`) and a prompt: every session's windows alone from a fresh start against the same windows in company from a fresh start, bitwise. A control pass then runs the company pass again and must match it (batched decoding). On Qwen4-35B-A3B with a two-card split ... **For testing Basalt itself, not for everyday use.** |
| `diag-drafter-gpu` | Diag drafter GPU | Not editable |  | DeepSeek: the card the drafter runs on. **For testing Basalt itself, not for everyday use.** |
| `diag-dump` | Diag dump | Not editable |  | DeepSeek and Inkling 2 Mini: write the drafter's block dumps into DIR (Inkling 2 Mini: `dspark.bin`, the screened picks against the exact head's). **For testing Basalt itself, not for everyday use.** |
| `diag-fixed-experts` | Diag fixed experts | Not editable |  | Flash-Next: a prompt's experts all run on the GPU and a window's verifiers see none in VRAM, so the CPU pool computes every window row; two placements of the same experts (a split and its `--diag-gpu-same` reference) then compute the same rows. **For testing Basalt itself, not for everyday use.** |
| `diag-gpu-check` | Diag GPU check | Not editable |  | With `--tokens-file`, `--max-new N` and two or more cards: the prompt and N greedy steps, each step's logits recorded (`--diag-gpu-trace FILE`) or compared with a reference run's (`--diag-gpu-ref FILE`, which feeds the reference's picks so every step sees the same context): bitwise steps, greedy ... **For testing Basalt itself, not for everyday use.** |
| `diag-gpu-cut` | Diag GPU cut | Not editable |  | With `gpu-mode split`: the first layer of the second card, in place of the cut the shares make. One flag for every model. **For testing Basalt itself, not for everyday use.** |
| `diag-gpu-ref` | Diag GPU ref | Not editable |  |  |
| `diag-gpu-same` | Diag GPU same | Not editable |  | Flash-Next with `gpu-mode split` and `--diag-gpu-cut L`: both stages of the split on GPU 0, the split's reference. **For testing Basalt itself, not for everyday use.** |
| `diag-gpu-trace` | Diag GPU trace | Not editable |  |  |
| `diag-logits` | Diag logits | Not editable |  | Write each decoded row's logits (f32) to FILE: the prompt's last token and, with `--diag-serial-prompt`, every prompt token; with more than one row a window, no drafting. **For testing Basalt itself, not for everyday use.** |
| `diag-main-card-bits` | Diag main card bits | Not editable |  | Flash-Next: the other cards' stages run the main card's cuBLAS algorithms and plan by its SM count, so a peer's prompt stages and a split are bitwise against the main card (and `--diag-gpu-same`). A normal run lets each card use its own, which costs nothing and keeps the BF16 KLD level; the flag ... **For testing Basalt itself, not for everyday use.** |
| `diag-rows` | Diag rows | Not editable |  | Hy4-flash and ERNIE-5.5-Flash: read the prompt in windows of exactly N rows. **For testing Basalt itself, not for everyday use.** |
| `diag-serial-prompt` | Diag serial prompt | Not editable |  | Run the prompt one token a step through the decode path. **For testing Basalt itself, not for everyday use.** |
| `diag-teacher` | Diag teacher | Not editable |  | DeepSeek with `--spec-oracle`: teacher-forces the file's tokens and counts differing picks. **For testing Basalt itself, not for everyday use.** |
| `diag-tensor-link` | Diag tensor link | Not editable | p2p when the cards have peer access both ways, else host | With `gpu-mode tensor`: the link the two cards' all-reduces and logit hand-off use. `p2p` writes into the other card's memory (and fails if CUDA reports no peer access); `host` goes through pinned host memory, which every pair of cards has. For comparing the two on one box. **For testing Basalt itself, not for everyday use.** |
| `diag-tier-frozen` | Diag tier frozen | Not editable |  | Expert tier: no bus fetches of missed experts and no promotions, so the tier's placement is not moved by those two paths after load (the start, SSD reads, prompt staging and, on some models, KV growth are separate). A repeatability knob for reproducing or bisecting a run, not a way to fit more or ... **For testing Basalt itself, not for everyday use.** |
| `diag-sleep-refuse` | Diag sleep refuse | Not editable |  |  |
| `diag-tier-ram` | Diag tier RAM | Not editable | off | Hold N experts per layer in the RAM tier, and at most N per layer in the VRAM tier, whatever fits. For reproducing and bisecting placements. Read by the models that read `--diag-tier-frozen`. **For testing Basalt itself, not for everyday use.** |
| `diag-tier-vram` | Diag tier VRAM | Not editable |  | Hold N experts per layer in the RAM tier, and at most N per layer in the VRAM tier, whatever fits. For reproducing and bisecting placements. Read by the models that read `--diag-tier-frozen`. **For testing Basalt itself, not for everyday use.** |
| `diag-tree-verify` | Diag tree verify | Not editable |  | Qwen3.8-27B: also run each plain verify window as a chain-shaped tree window and compare the two. **For testing Basalt itself, not for everyday use.** |
| `image` | Image | Not editable |  | A picture for the one-shot prompt: its embedding block goes before the prompt token at index N (every `--image` needs an `--image-at`; they rise and stay inside the prompt). `--image-pad-id` is the prompt token that stands for a picture's rows (`--serve`; default the pack's). **For testing Basalt itself, not for everyday use.** |
| `image-at` | Image at | Not editable |  | A picture for the one-shot prompt: its embedding block goes before the prompt token at index N (every `--image` needs an `--image-at`; they rise and stay inside the prompt). `--image-pad-id` is the prompt token that stands for a picture's rows (`--serve`; default the pack's). **For testing Basalt itself, not for everyday use.** |
| `image-pad-id` | Image pad ID | Not editable |  | A picture for the one-shot prompt: its embedding block goes before the prompt token at index N (every `--image` needs an `--image-at`; they rise and stay inside the prompt). `--image-pad-id` is the prompt token that stands for a picture's rows (`--serve`; default the pack's). **For testing Basalt itself, not for everyday use.** |
| `prefill-until` | Prefill until | Not editable |  | Batch the first P prompt positions; run the rest teacher-forced. **For testing Basalt itself, not for everyday use.** |
| `spec-corrupt` | Guessing corrupt | Not editable |  | Replace every Nth draft with a wrong token, to test rejection. **For testing Basalt itself, not for everyday use.** |
| `spec-oracle` | Guessing oracle | Not editable |  | With `--spec N` on a pack without a drafter: draft from an expected continuation. The verify exactness test. **For testing Basalt itself, not for everyday use.** |

</details>

<!-- basalt:end -->
