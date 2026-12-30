# 分离启动 #366 续跑(99 条 NW-t 重跑)。用法: powershell -NoProfile -File scripts\_launch_366_v3.ps1
$py  = "C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
$root = "C:/Users/<USER>\finagent"
$out = Join-Path $root "scripts\_nw_t_rerun_366_v3.log"
$err = Join-Path $root "scripts\_nw_t_rerun_366_v3.err.log"

$p = Start-Process -FilePath $py `
    -ArgumentList '-X','utf8','scripts/reverify_nw_t.py' `
    -WorkingDirectory $root `
    -RedirectStandardOutput $out `
    -RedirectStandardError  $err `
    -WindowStyle Hidden -PassThru

Write-Output ("started PID=" + $p.Id + " at " + (Get-Date).ToString("HH:mm:ss"))
