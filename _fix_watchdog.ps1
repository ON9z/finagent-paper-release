$ErrorActionPreference = 'Stop'
# Repoint FinAgent_Watchdog action to wscript.exe + hidden VBS launcher.
# Only changes the Action; triggers (PT5M + logon) and principal are preserved.
$vbs = 'C:/Users/<USER>\finagent\watchdog_hidden.vbs'
$action = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument $vbs
Set-ScheduledTask -TaskName 'FinAgent_Watchdog' -Action $action

# Verify
$t = Get-ScheduledTask -TaskName 'FinAgent_Watchdog'
'NEW ACTION Execute=' + $t.Actions[0].Execute
'NEW ACTION Args=' + $t.Actions[0].Arguments
foreach ($tr in $t.Triggers) {
  'TRIGGER KEPT=' + $tr.CimClass.CimClassName + ' rep=' + $tr.Repetition.Interval
}
