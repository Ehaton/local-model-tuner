<#
.SYNOPSIS
  Sets up Local Model Tuner: checks this PC, makes the model folder with its start and stop scripts, and adds a desktop shortcut.
.DESCRIPTION
  Downloads nothing and needs no administrator rights. Safe to run again: it never replaces your settings or your own scripts.
.EXAMPLE
  .\setup.ps1 -LlamaPath C:\Downloads\llama
.EXAMPLE
  .\setup.ps1 -Engine basalt -BasaltPath C:\basalt\basalt-v0.12.0-ampere.3-windows-x64
#>
param(
  [ValidateSet('llama', 'basalt')][string]$Engine = 'llama',
  [string]$LlamaPath,             # an unpacked llama.cpp folder, copied into the model folder
  [string]$BasaltPath,            # an unpacked Basalt folder, used where it is
  [string]$Model,                 # a model file you already have; otherwise pick one in the app
  [string]$Name = 'local-model',  # what other programs call the model
  [switch]$NoShortcut
)
$ErrorActionPreference = 'Stop'
$root = if ($env:QWEN4_DIR) { $env:QWEN4_DIR } else { Join-Path $env:USERPROFILE 'qwen4' }
$utf8 = New-Object Text.UTF8Encoding $false
function Stop-Setup($text) { Write-Host "Setup stopped: $text" -ForegroundColor Red; exit 1 }
function Save-New($file, $text) {
  if (Test-Path "$root\$file") { "Kept    $file (already there)"; return }
  [IO.File]::WriteAllText("$root\$file", $text, $utf8); "Created $file"
}

# Check everything first, so a mistake leaves nothing half done
$v = try { & python -c 'import sys; print(sys.version_info >= (3, 11))' 2>$null } catch { $null }
if ($v -ne 'True') { Stop-Setup 'Python 3.11 or newer is needed. Run: winget install -e --id Python.Python.3.13   Then open a new terminal.' }
if (-not (Get-Command pythonw.exe -ErrorAction SilentlyContinue)) { Stop-Setup 'pythonw.exe was not found. Install Python from python.org or winget, with "Add to PATH".' }
if ($Name -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$') { Stop-Setup '-Name may hold only letters, numbers, dots, dashes and underscores.' }
if ($Engine -eq 'llama') {
  if ($LlamaPath) {
    $found = Get-ChildItem $LlamaPath -Recurse -Filter llama-server.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $found) { Stop-Setup "There is no llama-server.exe in $LlamaPath." }
  } elseif (-not (Test-Path "$root\engine\llama-server.exe")) { Stop-Setup "llama.cpp is missing. Unpack it, then add: -LlamaPath <its folder>" }
} else {
  if (-not $BasaltPath) { Stop-Setup 'Add: -BasaltPath <the unpacked Basalt folder>' }
  if (-not (Test-Path "$BasaltPath\bin\basalt.exe")) { Stop-Setup "There is no bin\basalt.exe in $BasaltPath." }
  $BasaltPath = (Resolve-Path $BasaltPath).ProviderPath.TrimEnd('\')
  if ($BasaltPath -notmatch 'basalt' -or $BasaltPath -match "'") { Stop-Setup "The path to Basalt must contain the word basalt and no apostrophe: $BasaltPath" }
}
if ($Model) {
  if (-not (Test-Path $Model -PathType Leaf)) { Stop-Setup "There is no file $Model." }
  $Model = (Resolve-Path $Model).ProviderPath
  $kind = if ($Engine -eq 'basalt') { '.basalt' } else { '.gguf' }
  if ([IO.Path]::GetExtension($Model) -ne $kind) { Stop-Setup "This engine needs a $kind file." }
}

New-Item -ItemType Directory -Force "$root\models" | Out-Null
"Model folder: $root"
if ($Engine -eq 'llama' -and $LlamaPath) {
  if (Test-Path "$root\engine\llama-server.exe") { 'Kept    engine (already there; remove that folder first to replace it)' }
  else { New-Item -ItemType Directory -Force "$root\engine" | Out-Null; Copy-Item "$($found.DirectoryName)\*" "$root\engine" -Recurse -Force; 'Copied  llama.cpp to engine' }
}

$mark = '# Made by setup.ps1 of Local Model Tuner.'
foreach ($f in 'start-qwen4.ps1', 'stop-qwen4.ps1') {
  $old = if (Test-Path "$root\$f") { [IO.File]::ReadAllText("$root\$f") }
  if ($old -and -not $old.StartsWith($mark)) { "Kept    $f (your own version)"; continue }
  $new = [IO.File]::ReadAllText("$PSScriptRoot\scripts\$f")
  # Remember Basalt's folder when setup runs again for llama.cpp
  $where = if ($BasaltPath) { $BasaltPath } elseif ($old -match "(?m)^\`$basalt = '([^']+)'") { $Matches[1] } else { '' }
  [IO.File]::WriteAllText("$root\$f", $new.Replace("`$basalt = ''", "`$basalt = '$where'"), (New-Object Text.UTF8Encoding $true)); "Wrote   $f"
}

if ($Engine -eq 'llama') {
  $line = if ($Model) { "model = $Model`n" }
  Save-New 'models.ini' "; llama.cpp's settings. Local Model Tuner edits this file. Whatever is missing uses llama.cpp's default.`n[$Name]`n${line}ctx-size = 32768`nparallel = 1`ncors-origins = localhost`nsleep-idle-seconds = 900`n"
} else {
  $line = if ($Model) { "`"model`": `"$($Model.Replace('\', '/'))`",`n      " }
  Save-New 'basalt.json' @"
{
  "version": 2,
  "server": { "host": "127.0.0.1", "port": 18435, "web-host": "127.0.0.1", "web-port": 18441, "lazy": true, "cors-origin": ["http://localhost"] },
  "engine": {},
  "models": [
    {
      ${line}"alias": "$Name",
      "gpu": "0",
      "max-context": 32768,
      "max-running": 1,
      "idle-unload": 900
    }
  ]
}
"@
}
Save-New 'engine.txt' $Engine
$now = ([IO.File]::ReadAllText("$root\engine.txt")).Trim()
if ($now -ne $Engine) { "Still using $now. Switch to the other engine at the top of the app." }
if (-not $NoShortcut) { & "$PSScriptRoot\create-shortcut.ps1" }
''
'Done. Open Local Model Tuner from the desktop.'
if (-not $Model) { 'Next: open Models, paste a Hugging Face address, download a model and press Use this model. Then press Turn on.' }
