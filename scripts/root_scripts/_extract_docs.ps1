$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$files = @("819","821","823")
$enc = New-Object System.Text.UTF8Encoding($false)
foreach ($f in $files) {
    $src = "C:/Users/<USER>\Desktop\" + $f + ".doc"
    $dst = "C:/Users/<USER>\Desktop\" + $f + ".txt"
    try {
        $doc = $word.Documents.Open($src, $false, $true)
        $text = $doc.Content.Text
        $doc.Close($false)
        [System.IO.File]::WriteAllText($dst, $text, $enc)
        Write-Output ("OK " + $f + " len=" + $text.Length)
    } catch {
        Write-Output ("FAIL " + $f + " " + $_.Exception.Message)
    }
}
$word.Quit()
