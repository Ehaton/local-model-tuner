# Adds the Local Model Tuner page to Hermes, or updates it. Run it again after moving this folder or changing hermes-plugin.
$ErrorActionPreference = 'Stop'
$hermes = Join-Path $env:LOCALAPPDATA 'hermes'
if (-not (Test-Path "$hermes\config.yaml")) { throw "Hermes isn't set up on this PC." }
$to = Join-Path $hermes 'plugins\local-model-tuner'
foreach ($f in 'plugin.yaml', '__init__.py', 'dashboard\manifest.json', 'dashboard\plugin_api.py', 'desktop\plugin.js') {
    New-Item -ItemType Directory -Force (Split-Path "$to\$f") | Out-Null
    Copy-Item "$PSScriptRoot\hermes-plugin\$f" "$to\$f" -Force
}
$where = @{ app = "$PSScriptRoot\app.py"; python = (Get-Command pythonw.exe).Source } | ConvertTo-Json
[IO.File]::WriteAllText("$to\dashboard\app.json", $where)
"Copied to $to"
# Agents with their own copy get the same version.
Get-ChildItem "$hermes\profiles" -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path "$($_.FullName)\plugins\local-model-tuner" } | ForEach-Object {
    Copy-Item "$to\*" "$($_.FullName)\plugins\local-model-tuner" -Recurse -Force
    "Updated $($_.Name)'s copy"
}
'If this is the first time: add local-model-tuner to plugins, enabled in config.yaml and restart the gateway. Then press the search button in Hermes, run Reload desktop plugins, search for Local Model Tuner and turn on Desktop.'
$old = Join-Path $hermes 'plugins\qwen4-settings'
if (Test-Path $old) { "The old plugin is still in $old. Turn off Qwen4 Settings in Hermes, then that folder can go." }
