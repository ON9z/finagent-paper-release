$ErrorActionPreference = 'SilentlyContinue'
$out = @()

$out += "=== PYTHON PROCESSES ==="
$procs = Get-Process python -ErrorAction SilentlyContinue
foreach ($p in $procs) {
    $cl = (Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)").CommandLine
    $out += ("PID {0}  Start={1}  Cmd={2}" -f $p.Id, $p.StartTime.ToString('yyyy-MM-dd HH:mm:ss'), $cl)
}

$out += ""
$out += "=== KERNEL-POWER (sleep/resume) last 26h ==="
$events = Get-WinEvent -FilterHashtable @{LogName='System'; Id=42,107,506,507,566; StartTime=(Get-Date).AddHours(-26)}
foreach ($e in $events) {
    $out += ("{0}  EventId={1}" -f $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss'), $e.Id)
}

$out += ""
$out += "=== current time ==="
$out += (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')

$out | Out-File -FilePath 'C:/Users/<USER>\finagent\scripts\_diag_sleep_out.txt' -Encoding UTF8
Write-Output "done"
