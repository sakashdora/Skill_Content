# Use the host interpreter or the bundled Codex Python on Windows.
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike '*WindowsApps*' } | Select-Object -First 1
$bundled = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
if ($pythonCommand) {
    & $pythonCommand.Source "$PSScriptRoot/content.py" @args
} elseif (Test-Path -LiteralPath $bundled) {
    & $bundled "$PSScriptRoot/content.py" @args
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 "$PSScriptRoot/content.py" @args
} else {
    throw 'Install Python 3.11 or later.'
}
exit $LASTEXITCODE
