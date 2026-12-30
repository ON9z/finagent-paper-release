# FinAgent_Watchdog re-register — run in an ELEVATED PowerShell (Run as Administrator).
# Replaces the dead BOOT-trigger task (which never fired) with a resilient one:
#   - fires every 5 min  -> if the watchdog dies, it is relaunched within 5 min
#   - fires at logon     -> survives reboot
#   - ExecutionTimeLimit 0 -> never kills the watchdog's forever loop (default is 3 days!)
# Keep this file ASCII-only (GBK code page garbles non-ASCII in BOM-less .ps1).

$ErrorActionPreference = "Stop"

# --- require admin (old task is admin-owned; Unregister needs elevation) ---
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Output "ERROR: run this script in an ELEVATED PowerShell (right-click -> Run as Administrator)."
    exit 1
}

$taskName = "FinAgent_Watchdog"
$bat = "C:/Users/<USER>\finagent\watchdog.bat"
$work = "C:/Users/<USER>\finagent"

# --- 1. remove old dead task (admin-owned BOOT trigger that never fired) ---
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
Write-Output "Removed old task (if any)."

# --- 2. build action + triggers + settings ---
$action = New-ScheduledTaskAction -Execute $bat -WorkingDirectory $work

# Trigger A: at logon (reboot coverage)
$trigLogon = New-ScheduledTaskTrigger -AtLogOn

# Trigger B: ~1 min from now, repeat every 5 min for 10 years (immediate + resilient)
$trigRepeat = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
    -RepetitionInterval (New-TimeSpan -Minutes 5) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

# ExecutionTimeLimit = 0 means "no limit" (watchdog runs forever; default would kill it after 3 days)
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries

# --- 3. register ---
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigLogon, $trigRepeat -Settings $settings -Force | Out-Null

# --- 4. start the watchdog now (don't wait for the next 5-min tick / logon) ---
Start-Process -FilePath $bat -WorkingDirectory $work -WindowStyle Minimized
Write-Output "Started watchdog now."

# --- 5. verify ---
$t = Get-ScheduledTask -TaskName $taskName
$info = Get-ScheduledTaskInfo -TaskName $taskName
Write-Output ("State=" + $t.State)
Write-Output ("Triggers=" + $t.Triggers.Count)
Write-Output ("NextRun=" + $info.NextRunTime)
Write-Output ("RunLevel=" + $t.Principal.RunLevel)
Write-Output ("LogonType=" + $t.Principal.LogonType)
Write-Output "DONE: watchdog task re-registered and watchdog started."
