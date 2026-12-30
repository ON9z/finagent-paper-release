$ErrorActionPreference = 'SilentlyContinue'
$out = @()
Get-CimInstance Win32_Process | Where-Object { $_.Name -in @('cmd.exe','wscript.exe','python.exe') } | ForEach-Object {
    $cl = $_.CommandLine
    if ($cl -match 'web_server|watchdog') { $out += ("{0} PID={1} Start={2} {3}" -f $_.Name, $_.ProcessId, $_.CreationDate, $cl) }
}
$out | Out-File -FilePath 'C:/Users/<USER>\finagent\scripts\_diag_now_out.txt' -Encoding UTF8
Write-Output "done"
