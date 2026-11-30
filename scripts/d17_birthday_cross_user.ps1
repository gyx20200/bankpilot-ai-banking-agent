# Requires D17_TOKEN_A, D17_TOKEN_B, and user A's event / reservation / purchase order IDs.
param([string]$Base='http://127.0.0.1:8080',
      [Parameter(Mandatory=$true)][long]$EventIdA,
      [Parameter(Mandatory=$true)][long]$ReservationIdA,
      [Parameter(Mandatory=$true)][long]$OrderIdA)
$ErrorActionPreference='Stop'
if(-not $env:D17_TOKEN_A -or -not $env:D17_TOKEN_B){throw 'Set D17_TOKEN_A and D17_TOKEN_B to different demo user Bearer tokens.'}
$ha=@{Authorization=$env:D17_TOKEN_A};$hb=@{Authorization=$env:D17_TOKEN_B}
function Denied([scriptblock]$fn){
  try { & $fn | Out-Null; throw 'D17 FAIL: cross-user operation succeeded' }
  catch {
    if($null -eq $_.Exception.Response){throw}
    $status=[int]$_.Exception.Response.StatusCode
    if($status -notin @(403,404)){throw "Expected HTTP 403/404, got $status"}
    Write-Host "PASS foreign user denied HTTP $status" -ForegroundColor Green
  }
}
try {
  $mine=Invoke-RestMethod -Uri "$Base/api/demo/birthday/orders/$OrderIdA" -Headers $ha
  if([long]$mine.orderId -ne $OrderIdA){throw 'Owner could not read own order'}
  Denied {Invoke-RestMethod -Uri "$Base/api/demo/birthday/orders/$OrderIdA" -Headers $hb}
  Denied {Invoke-RestMethod -Uri "$Base/api/demo/birthday/orders/$OrderIdA/decision" -Method Post -Headers $hb -ContentType 'application/json' -Body '{"confirmed":true}'}
  $payload=@{eventId=$EventIdA;reservationId=$ReservationIdA;productId=17103;quantity=1;requestId=('d17-foreign-'+[guid]::NewGuid().ToString('N'))}|ConvertTo-Json
  Denied {Invoke-RestMethod -Uri "$Base/api/demo/birthday/orders/prepare" -Method Post -Headers $hb -ContentType 'application/json' -Body $payload}
  Write-Host 'D17 CROSS-USER PASS (3 denied operations)' -ForegroundColor Green
} finally {Remove-Item Env:D17_TOKEN_A,Env:D17_TOKEN_B -ErrorAction SilentlyContinue}
