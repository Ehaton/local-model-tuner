# Puts "Qwen4 Settings" on the desktop, pointing at this folder. Run it again after moving the folder.
$python = (Get-Command pythonw.exe -ErrorAction Stop).Source
$s = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Qwen4 Settings.lnk'))
$s.TargetPath = $python
$s.Arguments = "`"$PSScriptRoot\app.py`""
$s.WorkingDirectory = $PSScriptRoot
$s.IconLocation = "$env:SystemRoot\System32\imageres.dll,109"
$s.Description = 'Change Qwen4 settings'
$s.Save()
"Created $($s.FullName)"
