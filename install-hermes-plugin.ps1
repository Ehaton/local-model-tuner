# Adds the Qwen4 Settings page to Hermes, or updates it. Run it again after moving this folder or changing hermes-plugin.
$ErrorActionPreference = 'Stop'
$hermes = Join-Path $env:LOCALAPPDATA 'hermes'
if (-not (Test-Path "$hermes\config.yaml")) { throw "Hermes isn't set up on this PC." }
$to = Join-Path $hermes 'plugins\qwen4-settings'
foreach ($f in 'plugin.yaml', '__init__.py', 'dashboard\manifest.json', 'dashboard\plugin_api.py', 'desktop\plugin.js') {
    New-Item -ItemType Directory -Force (Split-Path "$to\$f") | Out-Null
    Copy-Item "$PSScriptRoot\hermes-plugin\$f" "$to\$f" -Force
}
$where = @{ app = "$PSScriptRoot\app.py"; python = (Get-Command pythonw.exe).Source } | ConvertTo-Json
[IO.File]::WriteAllText("$to\dashboard\app.json", $where)
"Copied to $to"
'If this is the first time, turn on Qwen4 Settings in Hermes under Capabilities, Plugins.'
