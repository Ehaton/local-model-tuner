# AGENTS.md

Instructions for AI assistants. People can follow [README.md](README.md#install) instead.

Local Model Tuner is a Windows app (Python standard library only) that tunes, switches and downloads models for a local engine: llama.cpp or Basalt. Installing means: get an engine, run `setup.ps1`, choose a model.

## Rules while installing
- **Ask the user before each download or install.** Say what it is, where it comes from and how big it is.
- Work in Windows PowerShell. Administrator rights aren't needed.
- If `%USERPROFILE%\qwen4` already exists, look inside first. `setup.ps1` keeps existing settings, so never delete that folder to "start clean": it may hold models and backups.
- Never ask for a Hugging Face token. The app only downloads models that need no sign-in.
- Keep the server on `127.0.0.1`. It has no password.

## 1. Check the PC
```powershell
[Environment]::OSVersion.Version; python --version; git --version
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
Get-CimInstance Win32_VideoController | Select-Object Name
Get-PSDrive C | Select-Object Free
```
- Python must be 3.11 or newer. If it's missing: `winget install -e --id Python.Python.3.13`. For Git: `winget install -e --id Git.Git`. Open a new terminal after either.
- No `nvidia-smi` means no NVIDIA card. llama.cpp still works, but the app can't show graphics memory.

## 2. Get the app
```powershell
git clone https://github.com/chad-fiaschetti/-local-model-tuner.git "$env:USERPROFILE\local-model-tuner"
```
Give the folder name as shown: the repository's own name starts with a dash, which confuses many commands.

## 3. Get an engine
Use **llama.cpp** unless the user asks for Basalt. It runs on most cards and has the most models.

### llama.cpp
Pick the build by graphics card:

| Card | `$kind` |
|---|---|
| NVIDIA, driver 580 or newer | `cuda-13.5` |
| NVIDIA, older driver | `cuda-12.4` |
| AMD or Intel | `vulkan` |
| None | `cpu` |

Find the newest complete release. GitHub's "latest" link has no Windows files, so look through the list. If nothing is found, the version in the name has changed: read the file names on the [releases page](https://github.com/ggml-org/llama.cpp/releases).
```powershell
$kind = 'cuda-13.5'
$want = @("-bin-win-$kind-x64.zip")
$rel = Invoke-RestMethod 'https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=15' | ForEach-Object { $_ } |
  Where-Object { $_.assets.name -like "llama-b*$($want[0])" } | Select-Object -First 1
$files = $rel.assets | Where-Object { $_.name -like "*$($want[0])" }   # for CUDA: llama-b... and cudart-...
$files | Select-Object name, @{ n = 'MB'; e = { [int]($_.size / 1MB) } }, browser_download_url
```
Show the user that list. After their yes:
```powershell
$to = "$env:USERPROFILE\Downloads\llama.cpp"; New-Item -ItemType Directory -Force $to | Out-Null
foreach ($f in $files) {
  curl.exe -L --fail -o "$to\$($f.name)" $f.browser_download_url
  if ("sha256:$((Get-FileHash "$to\$($f.name)").Hash)" -ne $f.digest) { throw "$($f.name) is damaged" }
  Expand-Archive "$to\$($f.name)" "$to\unpacked" -Force
}
```
Both CUDA files must end up in the same folder, as above.

### Basalt
Only for NVIDIA RTX 30 and 40 cards with driver 580 or newer. Follow the quick start of [Basalt-Ampere](https://github.com/dunkman/Basalt-Ampere): unpack the `windows-x64` release, then run `uv sync` and `.\tools\get-cublas.ps1` in its folder. `.\bin\basalt.exe doctor` must find no problems, except a missing model. Keep the word `basalt` in the folder's path.

## 4. Run setup
```powershell
cd "$env:USERPROFILE\local-model-tuner"
powershell -ExecutionPolicy Bypass -File setup.ps1 -LlamaPath "$env:USERPROFILE\Downloads\llama.cpp\unpacked"
```
For Basalt: `-Engine basalt -BasaltPath "<its folder>"`.

| Option | Meaning |
|---|---|
| `-Model "<file>"` | Use a `.gguf` or `.basalt` file that's already on this PC |
| `-Name my-model` | What other programs call the model. Default `local-model` |
| `-NoShortcut` | Don't add a desktop shortcut |

Exit code 0 means it worked. Otherwise it says what's missing and has changed nothing. It's safe to run again. `-Model` and `-Name` only count the first time, when the settings file is made.

## 5. Choose a model
Suggest a model whose file is a few GB smaller than the card's memory. Then the user does this in the app, opened from the desktop:
1. **Models**: paste the Hugging Face address, press **Find files**, pick a file, press **Download**.
2. Press **Use this model** and save.
3. Press **Turn on** at the top.

The app checks each download against Hugging Face's checksum.

## 6. Check that it works
```powershell
$body = '{"model":"local-model","messages":[{"role":"user","content":"Reply with OK."}],"max_tokens":200}'
(Invoke-RestMethod http://127.0.0.1:18435/v1/chat/completions -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 300).choices[0].message
```
The first answer is slow, because the model loads. Then tell the user:
- Other programs can use the model at `http://127.0.0.1:18435/v1` (OpenAI-compatible), under the name `local-model`.
- It doesn't start with Windows. They press **Turn on** in the app.
- The built-in presets were measured with one model on a 24 GB RTX 3090. They may not suit another card or model.

## If something fails

| Problem | Do this |
|---|---|
| The engine won't start | Read the end of `server.log` and `server.out.log` in `%USERPROFILE%\qwen4` |
| `0xC0000135` or a missing DLL | NVIDIA: the `cudart` files aren't beside `llama-server.exe`. Otherwise install the Visual C++ Redistributable (x64) |
| Out of memory | Choose a smaller file, or lower **Context length** in Settings |
| "Choose a model first" | Step 5 isn't finished |
| Port 18435 or 18437 is taken | `Get-NetTCPConnection -LocalPort 18435` shows by what. Ask before stopping it |

## Changing the code
- Run `python test_app.py` before every commit. The tests never touch the real settings, a running model or the internet.
- No packages: only Python's standard library, and one HTML file without a build step.
- To try changes safely, set `QWEN4_DIR`, `QWEN4_PORT`, `TUNER_PORT` and `QWEN4_TASK` as the README describes. Never test on the user's real folder.
- The settings tables in `README.md` are generated by `catalog.py`. Don't edit them by hand.
- `main` is public. Keep user names, addresses, keys and home folders out of code, docs and screenshots.
