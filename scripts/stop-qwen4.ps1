# Made by setup.ps1 of Local Model Tuner. Running setup again updates this file; remove this line to keep your own changes.
# Stops only the model server that was started from this folder, whichever engine it uses.
Get-Process llama-server -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq "$PSScriptRoot\engine\llama-server.exe" } | Stop-Process -Force
# Basalt is several programs: its starter, a Python server and the engine. Find the ones that name this basalt.json, and what they started.
$cfg = [regex]::Escape("$PSScriptRoot\basalt.json")
$all = Get-CimInstance Win32_Process -Filter "Name='basalt.exe' OR Name='basalt-vision.exe' OR Name='python.exe'"
$ids = @(($all | Where-Object { $_.CommandLine -match $cfg }).ProcessId)
do { $n = $ids.Count; $ids += @($all | Where-Object { $_.ProcessId -notin $ids -and $_.ParentProcessId -in $ids }).ProcessId; $ids = @($ids | Where-Object { $_ } | Select-Object -Unique) } while ($ids.Count -ne $n)
if ($ids) { Stop-Process -Id $ids -Force -ErrorAction SilentlyContinue }
'The model server is stopped.'
