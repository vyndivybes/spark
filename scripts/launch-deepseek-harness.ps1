# Launch DeepSeek Harness Web UI in the default browser.
$ErrorActionPreference = 'Stop'
$env:Path = [System.Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [System.Environment]::GetEnvironmentVariable('Path', 'User')
$dsh = Join-Path $env:APPDATA 'npm\dsh.cmd'
if (-not (Test-Path -LiteralPath $dsh)) {
    $cmd = Get-Command dsh -ErrorAction SilentlyContinue
    if ($cmd) { $dsh = $cmd.Source } else { throw 'DeepSeek Harness (dsh) not found.' }
}
& $dsh web
