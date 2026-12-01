# D18 final local regression. No bank API writes. Run from project root after merging both feature branches.
param([string]$Python='.\agent-service\.venv\Scripts\python.exe')
$ErrorActionPreference='Stop'
if(-not (Test-Path '.\banking-backend\pom.xml')){throw 'Run from BankPilot repo root'}
if(-not (Test-Path $Python)){throw "Missing venv Python: $Python"}
$env:PYTHONPATH=Join-Path (Get-Location).Path 'agent-service'
$env:DEMO_LOGIN_PASSWORD='JUnitDemoPassword2026!'
$results=@()
Write-Host 'D18 Java full regression...' -ForegroundColor Cyan
& mvn -f .\banking-backend\pom.xml test
$results += [pscustomobject]@{task='Java full suite';exitCode=$LASTEXITCODE}
Write-Host 'D18 Python full regression...' -ForegroundColor Cyan
& $Python -m pytest -q
$results += [pscustomobject]@{task='Python full suite';exitCode=$LASTEXITCODE}
Write-Host 'D18 Vue build...' -ForegroundColor Cyan
& npm --prefix .\frontend run build
$results += [pscustomobject]@{task='Vue build';exitCode=$LASTEXITCODE}
$results | Format-Table -AutoSize
if(@($results | Where-Object {$_.exitCode -ne 0}).Count -gt 0){throw 'D18 regression FAILED; do not merge main'}
Write-Host 'D18 ALL LOCAL AUTOMATED REGRESSIONS PASS' -ForegroundColor Green
