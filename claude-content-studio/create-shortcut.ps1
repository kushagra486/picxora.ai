$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Content Studio.lnk'
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$s.TargetPath = Join-Path $root 'start.bat'
$s.WorkingDirectory = $root
$s.WindowStyle = 7
$s.Save()
Write-Host "Desktop shortcut created."
