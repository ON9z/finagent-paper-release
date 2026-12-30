# fix_all_tasks.ps1 - FinAgent scheduled-task settings fix. Pure ASCII.
#   1) Add StartWhenAvailable (catch-up) so a task that was missed while the PC
#      was asleep/off runs as soon as possible after the miss.
#   2) Add WakeToRun only where the task MUST run at a fixed intraday time.
#   3) Turn OFF WakeToRun on time-agnostic tasks (NightLearn).
#   4) Delete the dead FinAgent_WeekendLearn task (Sat+Sun 10:00 auto_run.bat
#      wakes the PC then does nothing on non-trading days).
# Requires ADMIN. Logs to _fix_tasks_result.txt (ASCII, GBK-safe).

$log = "C:/Users/<USER>\finagent\_fix_tasks_result.txt"
Remove-Item $log -ErrorAction SilentlyContinue

function L([string]$m) {
    $m | Out-File -FilePath $log -Append -Encoding Ascii
}

L "=== fix_all_tasks start ==="

$targets = @(
    @{ n='FinAgent_PreMarket';      wake=$true;  start=$true  },
    @{ n='FinAgent_PostMarket';     wake=$true;  start=$true  },
    @{ n='FinAgent_EveningCollect'; wake=$true;  start=$true  },
    @{ n='FinAgent_NightLearn';     wake=$false; start=$true  },
    @{ n='FinAgent_IC_Eval';        wake=$false; start=$true  },
    @{ n='FinAgent_FundHoldings';   wake=$false; start=$true  },
    @{ n='FinAgent-DB-Optimize';    wake=$false; start=$true  }
)

foreach ($x in $targets) {
    $name  = $x.n
    $wake  = $x.wake
    $start = $x.start

    $t = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    if (-not $t) {
        L ("MISSING  " + $name)
        continue
    }
    L ("BEFORE " + $name + " wake=" + $t.Settings.WakeToRun + " start=" + $t.Settings.StartWhenAvailable)

    $t.Settings.WakeToRun = $wake
    $t.Settings.StartWhenAvailable = $start
    try {
        Set-ScheduledTask -InputObject $t | Out-Null
    } catch {
        L ("  set-InputObject threw: " + $_.Exception.Message)
    }

    $v = Get-ScheduledTask -TaskName $name
    $trigCount = @($v.Triggers).Count
    $actExec   = @($v.Actions)[0].Execute
    L ("AFTER  " + $name + " wake=" + $v.Settings.WakeToRun + " start=" + $v.Settings.StartWhenAvailable + " triggers=" + $trigCount + " action=" + $actExec)

    if (($v.Settings.WakeToRun -eq $wake) -and ($v.Settings.StartWhenAvailable -eq $start)) {
        L ("  RESULT OK  " + $name)
    } else {
        L ("  RESULT FAIL - retrying with -Settings param: " + $name)
        try {
            Set-ScheduledTask -TaskName $name -Settings $t.Settings | Out-Null
            $v2 = Get-ScheduledTask -TaskName $name
            L ("  RETRY wake=" + $v2.Settings.WakeToRun + " start=" + $v2.Settings.StartWhenAvailable)
        } catch {
            L ("  retry threw: " + $_.Exception.Message)
        }
    }
}

# Delete dead WeekendLearn task
$wl = Get-ScheduledTask -TaskName 'FinAgent_WeekendLearn' -ErrorAction SilentlyContinue
if ($wl) {
    L "=== FinAgent_WeekendLearn before delete ==="
    L ("  action=" + @($wl.Actions)[0].Execute + " arg=" + @($wl.Actions)[0].Arguments)
    foreach ($tr in $wl.Triggers) {
        L ("  trigger=" + $tr.CimClass.CimClassName + " start=" + $tr.StartBoundary + " days=" + $tr.DaysOfWeek)
    }
    L ("  wake=" + $wl.Settings.WakeToRun + " start=" + $wl.Settings.StartWhenAvailable)
    Unregister-ScheduledTask -TaskName 'FinAgent_WeekendLearn' -Confirm:$false
    $still = Get-ScheduledTask -TaskName 'FinAgent_WeekendLearn' -ErrorAction SilentlyContinue
    if ($still) { L "  DELETE FAIL - still present" } else { L "  DELETE OK - FinAgent_WeekendLearn removed" }
} else {
    L "WeekendLearn: already absent"
}

L "=== fix_all_tasks end ==="
