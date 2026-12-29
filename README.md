# Llama.cpp Local Model Controller

A local Windows app for changing the settings of a llama.cpp server that runs Qwen4. On the desktop it's called **Qwen4 Settings**.

![The app: graphics memory, presets and the essential settings](docs/overview.jpg)

- Shows **every option your llama.cpp has**, 268 in the current build. It reads them from the engine itself, so a llama.cpp update brings its new settings along.
- Edits `%USERPROFILE%\qwen4\models.ini`, and only the lines you change. Comments and order stay.
- Backs up every save first. If the model won't load with the new settings, the old ones come back.
- Runs on `127.0.0.1:18437`, only while its window is open. It closes itself about 4 minutes after.
- No installs. Needs only Python 3.

## Using it

| Screenshot | What it shows |
|---|---|
| ![All settings](docs/all-settings.jpg) | **All settings.** Grouped and folded away. Search by name, key or description, or show only what's in your file, changed, or has a warning |
| ![Review changes](docs/review.jpg) | **Review.** Before and after, the expected graphics memory, and what gets interrupted. Risky settings need a tick first |
| ![Saving](docs/saving.jpg) | **Saving.** The step it's on and how long it has taken |
| ![Failed save](docs/failed-save.jpg) | **A save that fails.** What went wrong in the server's own words, what was kept, and what to try. Your edits stay on the page |
| ![Light mode](docs/light.jpg) | **Light mode.** Follows Windows |

The speed and memory figures on the built-in presets were measured on one PC: a 24 GB RTX 3090 with 32 GB of RAM. Run a speed test for your own.

## Set up
Run `powershell -ExecutionPolicy Bypass -File create-shortcut.ps1` once, then open `Qwen4 Settings` from the desktop.

It expects a `qwen4` folder with:

| Item | Purpose |
|---|---|
| `models.ini` | The settings. See `models.example.ini` |
| `engine\llama-server.exe` | llama.cpp. Its `--help` supplies the list of settings |
| `start-qwen4.ps1`, `stop-qwen4.ps1` | Start and stop the server on port 18435 |
| `server.log` | Read after a failed save, to say why |
| Scheduled task `Qwen4 for Hermes` | Runs the start script |

After updating the app, just open it again: a new copy replaces an older one that's still running. An app window that was already open then asks to be reopened.

## In Hermes
The same page can sit inside the Hermes desktop app, with its own sidebar button.

1. Run `powershell -ExecutionPolicy Bypass -File install-hermes-plugin.ps1`.
2. In Hermes, open Capabilities, then Plugins, and turn on Qwen4 Settings.

- It uses Hermes' colours, and falls back to its own where a theme would be hard to read.
- Opening the page starts the app if needed. The desktop shortcut still works, and both show the same thing.
- It works from Odin, the main agent. Other agents show a message instead.
- **Agents get no tools from it.** Only you can change settings.
- The page runs in a sealed frame without network access. `plugin_api.py` passes on only the app's own requests and keeps its access token.

After changing `hermes-plugin`, run the script again. A changed `plugin_api.py` needs Hermes to be restarted.

## How it works

```mermaid
flowchart LR
  page["Page<br>index.html"] -- "changes" --> app["app.py<br>127.0.0.1:18437"]
  help["llama-server --help"] --> cat["catalog.py"] --> app
  app -- "backup, then edit" --> ini["models.ini"]
  app -- "restart and check" --> server["llama-server<br>127.0.0.1:18435"]
  ini --> server
```

**Saving**
1. Check every value: type, range, allowed choices, and that files exist.
2. Refuse if `models.ini` changed since the page loaded. Ask first if Qwen4 is answering something.
3. Copy `models.ini` to `backups`, then replace it in one step.
4. Restart the server and send a one-line message to prove the model loads.
5. If that fails, put the old file back, restart, and check again.

If Qwen4 is off, it stops after step 3.

**How settings map to `models.ini`**
- A key is a llama.cpp option without its leading dashes: `--ctx-size 131072` becomes `ctx-size = 131072`.
- Short names (`c`), `no-` forms (`no-warmup`) and environment names (`LLAMA_ARG_CTX_SIZE`) also work in the file. The app understands them and keeps the one you used.
- "Use default" removes the line, so llama.cpp uses its own default.
- The app edits the first model in the file. Shared defaults in `[*]` and other models are left alone.
- **llama.cpp ignores everything after `;` or `#` in a value**, so the app refuses them. That means `samplers` can hold only one name: use `sampler-seq` for several.

**Listed but not editable**, with the reason shown in the app:
- Options the main server controls, such as `host`, `port` and `models-max`. llama.cpp drops them from a model's section, so they belong in `start-qwen4.ps1`.
- Secrets, such as `api-key` and `hf-token`. The app never shows or stores them.
- Commands such as `version`, options llama.cpp has removed, and shortcuts that switch to a different model.

**Safety**
- Listens on this PC only. A check on the address and a new random token each launch keep websites from using it.
- The page loads nothing from the internet, and its security policy blocks it from trying.
- A backup for a different model, or whose model file is gone, can't be restored.

## Design

| Part | Choice |
|---|---|
| Colours | Named variables at the top of `index.html`, in a light and a dark set. Text contrast is at least 5 to 1 in both |
| Type | Segoe UI Variable for text and headings, Cascadia Mono for keys. Figures line up in columns |
| Order | What's running, then presets, essentials, everything else |
| Motion | 0.1 to 0.45 seconds, only for things that change. Off when Windows' animation effects are off |
| Keyboard | Everything can be reached with Tab, with a visible focus ring. Escape closes a review |
| Phone width | One column under 620 pixels |

Ideas and rules came from these. No code was copied:
- [Shape of AI](https://www.shapeof.ai/) and [AI UX Playground](https://aiuxplayground.com/patterns): presets, review before acting, restore points, honest failures
- [transitions.dev](https://github.com/Jakubantalik/transitions.dev): motion timing
- [Hallmark](https://github.com/Nutlope/hallmark): the basic quality rules

## Develop

| File | What it does |
|---|---|
| `app.py` | Local web server, `models.ini` edits, backups, restarts. `TUNED` holds the friendlier names, advice and safe ranges |
| `catalog.py` | Turns `llama-server --help` into the list of settings: types, groups, warnings, and what can't be edited |
| `index.html` | The page |
| `hermes-plugin`, `install-hermes-plugin.ps1` | The Hermes page, its small backend, and the script that installs both |
| `llama-help.txt` | A copy of the help text, used by the tests and when the engine can't be read |
| `test_app.py` | Checks, on a copy of `models.example.ini`. They never touch Qwen4 |

- Run the checks: `python test_app.py`
- After a llama.cpp update, refresh the copy and the tables below: `python catalog.py --snapshot %USERPROFILE%\qwen4\engine\llama-server.exe`
- Changes to any file take effect the next time the app or the Hermes page is opened.

To try it without touching the real server, point these at a copy:

| Variable | Default | Meaning |
|---|---|---|
| `QWEN4_DIR` | `%USERPROFILE%\qwen4` | The folder above |
| `QWEN4_PORT` | `18435` | The llama.cpp server's port |
| `QWEN4_TASK` | `Qwen4 for Hermes` | The scheduled task. Empty runs `start-qwen4.ps1` directly |
| `TUNER_PORT` | `18437` | The app's port |

## Every setting and its key

Descriptions are llama.cpp's own, except for the settings this app explains itself. Made by `catalog.py`, so don't edit the tables by hand.

<!-- settings:start -->
<details><summary><b>Graphics card and memory</b> (28)</summary>

| Key | Name in the app | Takes | llama.cpp default | What it does |
|---|---|---|---|---|
| `n-cpu-moe` | Layers kept in system RAM | Whole number, 0 to 40 |  | Lower is faster but uses more graphics memory: about 0.5 GB per layer. Raise it if other apps need the card. |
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
| `ctx-size` | Context length | Whole number, 8,192 to 262,144 | 0, 0 = loaded from model | How much the model can hold at once. Hermes expects 131,072. If you go lower, change it in Hermes too, or long chats will fail. |
| `cache-ram` | Prompt cache | Whole number, 0 to 8,192 | 8192, 0 for decision models, -1 - no limit, 0 - disable | Lets agents take turns without rereading their whole chat. Uses system RAM. 0 turns it off. |
| `n-predict` | Longest reply | Whole number, 256 to 131,072 | -1, -1 = infinity | Counts thinking and answer together, so keep it above the thinking limit. |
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
| `temp` | Temperature | Number, 0 to 2 | 0.80 | Higher gives more varied answers, lower more predictable ones. Qwen suggests 1.0 with thinking, 0.7 without. |
| `top-p` | Top P | Number, 0.05 to 1 | 0.95, 1.0 = disabled | Leaves out unlikely words. Qwen suggests 0.95 with thinking, 0.8 without. |
| `top-k` | Top K | Whole number, 0 to 200 | 40, 0 = disabled | Picks from this many likely words. Qwen suggests 20. 0 means no limit. |
| `min-p` | Min P | Number, 0 to 1 | 0.05, 0.0 = disabled | Drops words far less likely than the best one. Qwen suggests 0. |
| `presence-penalty` | Presence penalty | Number, 0 to 2 | 0.00, 0.0 = disabled | Discourages repetition. Qwen suggests 0 with thinking. High values can mix languages. |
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
| `reasoning-budget` | Thinking limit | Whole number, 0 to 65,536 | -1 | Thinking stops here and the answer starts. 0 turns thinking off. |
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
| `spec-draft-n-max` | Tokens guessed ahead | Whole number, 1 to 4 | 3 | The model guesses this many tokens, then checks them. 3 was no faster than 2 on this PC. |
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
| `threads` | Processor threads | Whole number, 1 to 20 | -1 | Used for the layers kept in system RAM. 6 matches this PC's fast cores. |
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
| `image-max-tokens` | Picture detail | Whole number, 256 to 16,384 | read from model | Higher reads small text better but takes longer and uses more graphics memory. |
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
| `sleep-idle-seconds` | Free the card after | Whole number, 60 to 86,400 | -1; -1 = disabled | The next message then takes about 20 seconds longer, while the model loads. |
| `parallel` | Chats at once | Whole number, -1 to 16 | -1, -1 = auto | How many replies the model writes at the same time. Keep it at 1 with this model. **Warning: Two or more at once crashed the graphics card with this model (llama.cpp issue 33673). The check after saving won't catch it.** |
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

<!-- settings:end -->
