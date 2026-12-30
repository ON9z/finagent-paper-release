# FinAgent Web Server cold-start + keep-alive installer
# Mechanism: a Startup-folder shortcut that runs watchdog.bat at every logon.
# watchdog.bat cold-starts web_server if port 8888 is free AND restarts it if it
# crashes (single-instance heartbeat lock prevents double-start).
#
# Why a Startup shortcut (not a scheduled task): registering a Task Scheduler
# task requires elevation on this machine (HRESULT 0x80070005), but writing a
# shortcut to the user Startup folder does not.
#
# NOTE: keep this file ASCII/English. PowerShell 5.1 reads .ps1 without BOM as
# ANSI/GBK, so UTF-8 Chinese here would garble.
#
# Usage (run once, no admin needed):
#   powershell -ExecutionPolicy Bypass -File C:/Users/<USER>\finagent\setup_webserver.ps1

$ErrorActionPreference = "Continue"
$startup = [Environment]::GetFolderPath('Startup')
$lnkPath = Join-Path $startup "FinAgent_WebServer.lnk"
$watchdog = "C:/Users/<USER>\finagent\watchdog.bat"
$dir = "C:/Users/<USER>\finagent"

Write-Host "=== FinAgent Web Server auto-launch setup ===" -ForegroundColor Cyan
Write-Host ("Startup folder: " + $startup)

# 1) (Re)create the Startup shortcut pointing at watchdog.bat
try {
    $ws = New-Object -ComObject WScript.Shell
    $lnk = $ws.CreateShortcut($lnkPath)
    $lnk.TargetPath = $watchdog
    $lnk.WorkingDirectory = $dir
    $lnk.WindowStyle = 7   # minimized
    $lnk.Description = "FinAgent watchdog: cold-start + keep-alive for web_server"
    $lnk.Save()
    Write-Host "  [OK] Startup shortcut -> watchdog.bat" -ForegroundColor Green
} catch {
    Write-Host ("  [FAIL] Could not write shortcut: " + $_.Exception.Message) -ForegroundColor Red
}

# 2) Start watchdog now (idempotent thanks to heartbeat lock)
Write-Host "Starting watchdog now..." -ForegroundColor Cyan
Start-Process -FilePath "cmd.exe" -ArgumentList '/c ""C:/Users/<USER>\finagent\watchdog.bat""' -WindowStyle Minimized
Write-Host "  [OK] watchdog started (cold-starts web_server within ~10s if port is free)" -ForegroundColor Green

Write-Host ""
Write-Host "Done. Every future logon auto-starts the web server (cold-start + keep-alive)." -ForegroundColor Cyan
Write-Host "  Shortcut : $lnkPath"
Write-Host "  Log      : $dir\watchdog.log"
Write-Host "  Remove   : del `"$lnkPath`""
