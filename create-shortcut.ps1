# Puts "Local Model Tuner" on the desktop, pointing at this folder. Run it again after moving the folder.
$python = (Get-Command pythonw.exe -ErrorAction Stop).Source
$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$s = $shell.CreateShortcut((Join-Path $desktop 'Local Model Tuner.lnk'))
$s.TargetPath = $python
$s.Arguments = "`"$PSScriptRoot\app.py`""
$s.WorkingDirectory = $PSScriptRoot
$s.IconLocation = "$env:SystemRoot\System32\imageres.dll,109"
$s.Description = 'Tune, switch and download local models'
$s.Save()
"Created $($s.FullName)"
# Its shortcut from when the app was called Qwen4 Settings
$old = Join-Path $desktop 'Qwen4 Settings.lnk'
if ((Test-Path $old) -and $shell.CreateShortcut($old).Arguments -like '*\app.py*') { Remove-Item $old; "Removed $old" }
