# Closes a Rook core that outlived the app. The core is a python.exe living inside
# resources\app, and on Windows its own file cannot be renamed while it runs: this is the
# program that made the update close Rook and change nothing.
param([Parameter(Mandatory=$true)][string]$Res)
$want = [System.IO.Path]::Combine($Res, "app", "core", "python")
$killed = 0
try {
  Get-CimInstance Win32_Process -Filter "Name='python.exe'" | ForEach-Object {
    $p = $_.ExecutablePath
    if ($p -and $p.StartsWith($want, [System.StringComparison]::OrdinalIgnoreCase)) {
      Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
      $killed = $killed + 1
    }
  }
} catch { Write-Output ("stopcore: " + $_.Exception.Message) }
Write-Output ("stopcore: closed " + $killed + " core process(es)")
exit 0
