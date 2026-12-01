# D17: makes demo-only orders + reminder, then releases budget and forgets temporary event.
# Runs ONLY on backed-up isolated bankpilot_day7_test, with one active demo account.
param([string]$Base='http://127.0.0.1:8080')
$ErrorActionPreference='Stop'
if(-not $env:D17_BANK_BEARER -or -not $env:D17_BANK_BEARER.StartsWith('Bearer ')) {throw 'Set D17_BANK_BEARER to a fresh demo-bank Bearer token'}
$h=@{Authorization=$env:D17_BANK_BEARER}
function Get-Java([string]$path){Invoke-RestMethod -Uri "$Base$path" -Headers $h -Method Get}
function Post-Java([string]$path,[hashtable]$body){
  $bytes=[Text.Encoding]::UTF8.GetBytes(($body | ConvertTo-Json -Compress))
  Invoke-RestMethod -Uri "$Base$path" -Headers $h -Method Post -ContentType 'application/json' -Body $bytes
}
function Check([bool]$ok,[string]$reason){if(-not $ok){throw "D17 FAIL: $reason"}}
function Expect-409([scriptblock]$action){
  try { & $action | Out-Null; throw 'D17 FAIL: expected HTTP 409' }
  catch {
    if($null -eq $_.Exception.Response){throw}
    $status=[int]$_.Exception.Response.StatusCode
    if($status -ne 409){throw "Expected 409, got $status"}
  }
}
$eid=$null;$rid=$null;$orderId=$null
try {
  $before=Get-Java '/api/demo/life/summary'
  $cash=[decimal]$before.ledgerBalance
  Check ([decimal]$before.planningAvailable -ge 500) 'Need >= 500 planning availability for dedicated test account'
  $zone=[TimeZoneInfo]::FindSystemTimeZoneById('China Standard Time')
  $today=[TimeZoneInfo]::ConvertTimeFromUtc([DateTime]::UtcNow,$zone).Date
  $birthday=$today.AddDays(2)
  $label='D17TEST'+[guid]::NewGuid().ToString('N').Substring(0,8)
  $ek='d17-ev-'+[guid]::NewGuid().ToString('N')
  $e=Post-Java '/api/demo/life/events' @{personLabel=$label;month=$birthday.Month;day=$birthday.Day;consent=$true;requestId=$ek}
  $eid=[long]$e.eventId
  $rk='d17-res-'+[guid]::NewGuid().ToString('N')
  $reserve=Post-Java '/api/demo/life/reservations' @{eventId=$eid;amount='500.00';confirmed=$true;requestId=$rk}
  $rid=[long]$reserve.reservationId
  $products=Get-Java '/api/demo/birthday/products'
  Check (@($products).Count -ge 3) 'Missing flowers/cake demo catalog'
  $okey='d17-order-'+[guid]::NewGuid().ToString('N')
  $payload=@{eventId=$eid;reservationId=$rid;productId=17101;quantity=1;requestId=$okey}
  $o1=Post-Java '/api/demo/birthday/orders/prepare' $payload
  $o2=Post-Java '/api/demo/birthday/orders/prepare' $payload
  $orderId=[long]$o1.orderId
  Check ($orderId -eq [long]$o2.orderId -and $o1.status -eq 'PENDING_CONFIRM') 'Prepare not idempotent'
  Check ([decimal](Get-Java '/api/demo/life/summary').ledgerBalance -eq $cash) 'Prepare changed bank balance'
  $badBody=@{eventId=$eid;reservationId=$rid;productId=17102;quantity=2;requestId=('d17-over-'+[guid]::NewGuid().ToString('N'))}
  Expect-409 {Post-Java '/api/demo/birthday/orders/prepare' $badBody}
  $placed=Post-Java "/api/demo/birthday/orders/$orderId/decision" @{confirmed=$true}
  $again=Post-Java "/api/demo/birthday/orders/$orderId/decision" @{confirmed=$true}
  Check ($placed.status -eq 'SIMULATED_PLACED' -and $again.status -eq 'SIMULATED_PLACED') 'Confirmation idempotency failed'
  $second=Post-Java '/api/demo/birthday/orders/prepare' @{eventId=$eid;reservationId=$rid;productId=17102;quantity=1;requestId=('d17-cancel-'+[guid]::NewGuid().ToString('N'))}
  $cancel=Post-Java "/api/demo/birthday/orders/$($second.orderId)/decision" @{confirmed=$false}
  Check ($cancel.status -eq 'CANCELLED') 'Cancellation failed'
  $due1=Post-Java '/api/demo/birthday/tasks/reconcile' @{}
  $due2=Post-Java '/api/demo/birthday/tasks/reconcile' @{}
  Check ($due2.created -eq 0) 'Due task duplication detected'
  $tasks=Get-Java '/api/demo/birthday/tasks'
  $myTask=$null
  foreach($t in $tasks){if([long]$t.eventId -eq $eid){$myTask=$t;break}}
  Check ($null -ne $myTask) 'Two-day reminder missing'
  Post-Java "/api/demo/birthday/tasks/$($myTask.taskId)/done" @{} | Out-Null
  Check ([decimal](Get-Java '/api/demo/life/summary').ledgerBalance -eq $cash) 'Procurement mutated bank balance'
  Write-Host "D17 TEST PASS: event=$eid reservation=$rid order=$orderId prepare/idempotency/409/confirm/cancel/reminder/no-cash-mutation" -ForegroundColor Green
  Post-Java "/api/demo/life/reservations/$rid/release" @{confirmed=$true} | Out-Null
  Invoke-RestMethod -Uri "$Base/api/demo/life/events/$eid" -Headers $h -Method Delete | Out-Null
  Write-Host 'Temporary birthday memory removed and soft reservation released; historical simulated orders retained.'
  $eid=$null;$rid=$null
} finally {
  if($null -ne $eid -or $null -ne $rid){Write-Warning "Interrupted D17 demo event=$eid reservation=$rid order=$orderId. Inspect Java before retry."}
  Remove-Item Env:D17_BANK_BEARER -ErrorAction SilentlyContinue
}
