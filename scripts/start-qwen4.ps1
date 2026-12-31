# Made by setup.ps1 of Local Model Tuner. Running setup again updates this file; remove this line to keep your own changes.
# Starts the model server on this PC only. The model loads with the first message, and leaves memory when idle.
# engine.txt picks the engine: "basalt" (settings in basalt.json) or "llama" (llama.cpp, settings in models.ini).
param([int]$Port = 18435)
$root = $PSScriptRoot
$basalt = ''
function Test-Up { try { (Invoke-WebRequest "http://127.0.0.1:$Port/health" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false } }
if (Test-Up) { 'The model server is already running.'; return }
$engine = if (Test-Path "$root\engine.txt") { (Get-Content "$root\engine.txt" -TotalCount 1).Trim().ToLower() } else { 'llama' }
if ($engine -eq 'basalt') {
  if (-not $basalt) { 'Basalt is not set up. Run setup.ps1 -Engine basalt -BasaltPath <its folder>.'; exit 1 }
  $exe = "$basalt\bin\basalt.exe"; $dir = $basalt
  $a = 'serve', '--config', "`"$root\basalt.json`"", '--port', $Port
} elseif ($engine -eq 'llama') {
  $exe = "$root\engine\llama-server.exe"; $dir = "$root\engine"
  $a = '--host', '127.0.0.1', '--port', $Port, '--no-ui', '--jinja', '--models-max', '1', '--cors-origins', 'localhost', '--models-autoload', '--models-preset', "`"$root\models.ini`""
} else { "engine.txt must say basalt or llama, not '$engine'."; exit 1 }
$p = Start-Process $exe -ArgumentList $a -WorkingDirectory $dir -WindowStyle Hidden -PassThru `
  -RedirectStandardOutput "$root\server.out.log" -RedirectStandardError "$root\server.log"
foreach ($i in 1..60) {
  if ($p.HasExited) { "It failed to start. See $root\server.log and server.out.log"; exit 1 }
  if (Test-Up) { "Ready ($engine) on http://127.0.0.1:$Port"; return }
  Start-Sleep 1
}
"It did not become ready. See $root\server.log"; exit 1
