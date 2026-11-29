# D16 isolated Java/MySQL smoke. Makes and releases one soft planning reservation; finally forgets demo event.
# Use a BACKED-UP test database and one authenticated fake bank user.
param([string]$Base='http://127.0.0.1:8080')
$ErrorActionPreference='Stop'
if(-not $env:D16_BANK_BEARER -or -not $env:D16_BANK_BEARER.StartsWith('Bearer ')) {
  throw 'Set D16_BANK_BEARER to a fresh demo-bank bearer. Do not print it.'
}
$h=@{Authorization=$env:D16_BANK_BEARER}
function Get-Java([string]$path) {Invoke-RestMethod -Uri "$Base$path" -Headers $h -Method Get}
function Post-Java([string]$path,[hashtable]$body) {
  Invoke-RestMethod -Uri "$Base$path" -Headers $h -Method Post -ContentType 'application/json' `
    -Body ([Text.Encoding]::UTF8.GetBytes(($body | ConvertTo-Json -Compress)))
}
function Check([bool]$ok,[string]$reason) {if(-not $ok) {throw "D16 FAIL: $reason"}}
$eventId=$null;$reservationId=$null
try {
  $before=Get-Java '/api/demo/life/summary'
  $balance=[decimal]$before.ledgerBalance
  $available=[decimal]$before.planningAvailable
  Check ($available -ge 100) 'Need >= 100 planning available demo balance'
  $label='D16TEST'+[guid]::NewGuid().ToString('N').Substring(0,8)
  $eventKey='d16-event-'+[guid]::NewGuid().ToString('N')
  $body=@{personLabel=$label;month=5;day=20;consent=$true;requestId=$eventKey}
  $one=Post-Java '/api/demo/life/events' $body
  $two=Post-Java '/api/demo/life/events' $body
  Check ($one.eventId -eq $two.eventId) 'Event idempotency mismatch'
  $eventId=[long]$one.eventId
  $reserveKey='d16-reserve-'+[guid]::NewGuid().ToString('N')
  $payload=@{eventId=$eventId;amount='100.00';confirmed=$true;requestId=$reserveKey}
  $r1=Post-Java '/api/demo/life/reservations' $payload
  $r2=Post-Java '/api/demo/life/reservations' $payload
  $reservationId=[long]$r1.reservationId
  Check ($r1.reservationId -eq $r2.reservationId) 'Reservation idempotency mismatch'
  $middle=Get-Java '/api/demo/life/summary'
  Check ([decimal]$middle.ledgerBalance -eq $balance) 'Bank ledger balance mutated'
  Check ([decimal]$middle.planningAvailable -eq ($available-100)) 'Planning availability did not decrease 100'
  $released1=Post-Java "/api/demo/life/reservations/$reservationId/release" @{confirmed=$true}
  $released2=Post-Java "/api/demo/life/reservations/$reservationId/release" @{confirmed=$true}
  Check ($released1.status -eq 'RELEASED' -and $released2.status -eq 'RELEASED') 'Release not idempotent'
  $after=Get-Java '/api/demo/life/summary'
  Check ([decimal]$after.planningAvailable -eq $available) 'Planning availability not restored'
  Check ([decimal]$after.ledgerBalance -eq $balance) 'Bank ledger balance changed'
  Invoke-RestMethod -Uri "$Base/api/demo/life/events/$eventId" -Headers $h -Method Delete | Out-Null
  $eventId=$null
  Write-Host 'D16 TEST PASS: explicit consent, event & reserve idempotency, planning balance, release, bank balance invariant, forget.' -ForegroundColor Green
}
finally {
  if($null -ne $reservationId -or $null -ne $eventId) {
    Write-Warning "Interrupted run may have event=$eventId reservation=$reservationId; query Java before any retry."
  }
  Remove-Item Env:D16_BANK_BEARER -ErrorAction SilentlyContinue
}
