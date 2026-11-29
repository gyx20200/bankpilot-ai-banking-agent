# Validate B cannot access A's card control request or prepare/confirm an operation on A's card.
param([string]$Base='http://127.0.0.1:8080',[Parameter(Mandatory=$true)][long]$CardIdA,
      [Parameter(Mandatory=$true)][long]$ControlIdA)
$ErrorActionPreference='Stop'
if(-not $env:D15_TOKEN_A -or -not $env:D15_TOKEN_B){throw 'Set D15_TOKEN_A and D15_TOKEN_B (Bearer values)'}
$ha=@{Authorization=$env:D15_TOKEN_A};$hb=@{Authorization=$env:D15_TOKEN_B}
function Denied([scriptblock]$fn){
  try{ & $fn | Out-Null; throw 'Cross-user request unexpectedly succeeded' }
  catch{
    $r=$_.Exception.Response
    if($null -eq $r){throw}
    $n=[int]$r.StatusCode
    if($n -notin @(403,404)){throw "Expected 403/404, got $n"}
    Write-Host "PASS cross-user denied HTTP $n" -ForegroundColor Green
  }
}
try{
  $own=Invoke-RestMethod -Uri "$Base/api/demo/card-controls/$CardIdA/requests/$ControlIdA" -Headers $ha
  if($own.controlId -ne $ControlIdA){throw 'A owner request lookup failed'}
  Denied {Invoke-RestMethod -Uri "$Base/api/demo/card-controls/$CardIdA/requests/$ControlIdA" -Headers $hb}
  $body=@{action='LOCK';requestId=('d15-foreign-'+[guid]::NewGuid().ToString('N'))}|ConvertTo-Json
  Denied {Invoke-RestMethod -Uri "$Base/api/demo/card-controls/$CardIdA/prepare" -Headers $hb -Method Post -ContentType 'application/json' -Body $body}
  Denied {Invoke-RestMethod -Uri "$Base/api/demo/card-controls/$CardIdA/requests/$ControlIdA/confirm" -Headers $hb -Method Post -ContentType 'application/json' -Body '{"confirmed":true}'}
  Write-Host 'D15 CROSS-USER BOUNDARY PASS' -ForegroundColor Green
} finally {Remove-Item Env:D15_TOKEN_A,Env:D15_TOKEN_B -ErrorAction SilentlyContinue}
