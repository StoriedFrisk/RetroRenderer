param([string]$Public = 'H:\update\public')
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
function Test-RetroExit { if ($LASTEXITCODE -ne 0) { throw "Step failed: $LASTEXITCODE" } }
if (!(Test-Path (Join-Path $Public 'index.html'))) {throw "Missing index.html in $Public"}
if (!(Test-Path '.venv\Scripts\python.exe')) {
    py -3 -m venv .venv
    Test-RetroExit
}
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
Test-RetroExit
& $python -m playwright install chromium
Test-RetroExit
& $python -m unittest -v
Test-RetroExit
$dest='dist-'+(Get-Date -Format 'yyyyMMdd-HHmmss')
& $python build.py $Public --out $dest
Test-RetroExit
& $python check.py $dest $Public
Test-RetroExit
& $python compat.py $dest
Test-RetroExit
Write-Output "Verified: $PSScriptRoot\$dest\index.html"
