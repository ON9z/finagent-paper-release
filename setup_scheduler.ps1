# FinAgent Auto-Trading Scheduler
$bat = "C:/Users/<USER>\finagent\auto_run.bat"

Write-Host "FinAgent Auto Scheduler Setup" -ForegroundColor Cyan

schtasks /Delete /TN "FinAgent_PreMarket" /F 2>$null
schtasks /Delete /TN "FinAgent_PostMarket" /F 2>$null
schtasks /Delete /TN "FinAgent_Evening" /F 2>$null

schtasks /CREATE /TN "FinAgent_PreMarket" /TR "$bat" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 09:20 /F
if ($LASTEXITCODE -eq 0) { Write-Host "  [OK] 09:20 PreMarket" -ForegroundColor Green }
else { Write-Host "  [FAIL] 09:20" -ForegroundColor Red }

schtasks /CREATE /TN "FinAgent_PostMarket" /TR "$bat" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 15:05 /F
if ($LASTEXITCODE -eq 0) { Write-Host "  [OK] 15:05 PostMarket" -ForegroundColor Green }
else { Write-Host "  [FAIL] 15:05" -ForegroundColor Red }

schtasks /CREATE /TN "FinAgent_Evening" /TR "$bat" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 20:00 /F
if ($LASTEXITCODE -eq 0) { Write-Host "  [OK] 20:00 Evening" -ForegroundColor Green }
else { Write-Host "  [FAIL] 20:00" -ForegroundColor Red }

Write-Host ""
Write-Host "Done! Check taskschd.msc" -ForegroundColor Cyan
Write-Host "PC can sleep - scheduled tasks will wake it." -ForegroundColor Yellow
Write-Host "To remove: schtasks /Delete /TN FinAgent_* /F" -ForegroundColor White
