# Requires test user A/B tokens and A-owned event/reservation IDs. Never prints tokens.
param([string]$Base='http://127.0.0.1:8080',
      [Parameter(Mandatory=$true)][long]$EventIdA,
      [Parameter(Mandatory=$true)][long]$ReservationIdA)
$ErrorActionPreference='Stop'
if(-not $env:D16_TOKEN_A -or -not $env:D16_TOKEN_B) {throw 'Set D16_TOKEN_A and D16_TOKEN_B to Bearer tokens.'}
$ha=@{Authorization=$env:D16_TOKEN_A}; $hb=@{Authorization=$env:D16_TOKEN_B}
function Denied([scriptblock]$fn) {
  try { & $fn | Out-Null; throw 'D16 FAIL: cross-user access was permitted' }
  catch {
    $response=$_.Exception.Response
    if($null -eq $response) {throw}
    $code=[int]$response.StatusCode
    if($code -notin @(403,404)) {throw "Expected HTTP 403/404; received HTTP $code"}
    Write-Host "PASS foreign access rejected HTTP $code" -ForegroundColor Green
  }
}
try {
  $owned=Invoke-RestMethod -Uri "$Base/api/demo/life/events/$EventIdA" -Headers $ha
  if([long]$owned.eventId -ne $EventIdA) {throw 'Owner cannot read own event'}
  Denied {Invoke-RestMethod -Uri "$Base/api/demo/life/events/$EventIdA" -Headers $hb -Method Get}
  $rid='d16-foreign-'+[guid]::NewGuid().ToString('N')
  $body=@{eventId=$EventIdA;amount='20.00';confirmed=$true;requestId=$rid}|ConvertTo-Json
  Denied {Invoke-RestMethod -Uri "$Base/api/demo/life/reservations" -Headers $hb -Method Post -ContentType 'application/json' -Body $body}
  Denied {Invoke-RestMethod -Uri "$Base/api/demo/life/reservations/$ReservationIdA/release" -Headers $hb -Method Post -ContentType 'application/json' -Body '{"confirmed":true}'}
  Denied {Invoke-RestMethod -Uri "$Base/api/demo/life/events/$EventIdA" -Headers $hb -Method Delete}
  Write-Host 'D16 CROSS-USER BOUNDARY PASS (4 denied attempts).' -ForegroundColor Green
}
finally {Remove-Item Env:D16_TOKEN_A,Env:D16_TOKEN_B -ErrorAction SilentlyContinue}
