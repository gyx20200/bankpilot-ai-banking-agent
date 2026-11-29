# D15 real Java/MySQL demo controls. Use a dedicated pre-existing ACTIVE demo card.
# This script LOCKS, UNLOCKS and INCREASES the demo single-transaction reference limit.
param([string]$Base='http://127.0.0.1:8080',[Parameter(Mandatory=$true)][long]$CardId)
$ErrorActionPreference='Stop'
if(-not $env:D15_BANK_BEARER -or -not $env:D15_BANK_BEARER.StartsWith('Bearer ')){
  throw 'Set D15_BANK_BEARER to a new authenticated demo bearer (do not print it).'
}
$headers=@{Authorization=$env:D15_BANK_BEARER}
function Get-Java([string]$path){Invoke-RestMethod -Uri "$Base$path" -Headers $headers -Method Get}
function Post-Java([string]$path,[hashtable]$body){
  Invoke-RestMethod -Uri "$Base$path" -Headers $headers -Method Post -ContentType 'application/json' `
    -Body ([Text.Encoding]::UTF8.GetBytes(($body|ConvertTo-Json -Compress)))
}
function Check([bool]$ok,[string]$why){if(-not $ok){throw "D15 FAIL: $why"}}
try{
  $cards=Get-Java '/api/demo/cards'
  $card=$null
  foreach($c in $cards){if([long]$c.cardId -eq $CardId){$card=$c;break}}
  Check ($null -ne $card) 'card not found for user'
  Check ($card.status -eq 'ACTIVE') 'use an ACTIVE demo card'
  $oldLimit=[decimal]$card.singleTransactionLimit
  $ceiling=[decimal]$card.dailyCeiling
  Check ($oldLimit -lt $ceiling) 'card already at daily ceiling; cannot test increase'
  $newLimit=[decimal]::Min($ceiling,$oldLimit+50)
  $balanceBefore=[decimal](Get-Java '/api/demo/balance').balance
  $basePath="/api/demo/card-controls/$CardId"
  $lockKey='d15-lock-'+[guid]::NewGuid().ToString('N')
  $l=Post-Java "$basePath/prepare" @{action='LOCK';requestId=$lockKey}
  Check ($l.status -eq 'PENDING_CONFIRM') 'lock did not enter pending confirmation'
  $l2=Post-Java "$basePath/prepare" @{action='LOCK';requestId=$lockKey}
  Check ($l2.controlId -eq $l.controlId) 'idempotent lock prepare failed'
  $locked=Post-Java "$basePath/requests/$($l.controlId)/confirm" @{confirmed=$true}
  Check ($locked.status -eq 'COMPLETED') 'lock did not complete'
  $ul=Post-Java "$basePath/prepare" @{action='UNLOCK';requestId=('d15-unlock-'+[guid]::NewGuid().ToString('N'))}
  Check ($ul.status -eq 'PENDING_OTP') 'unlock did not request OTP'
  $code=Get-Java "$basePath/requests/$($ul.controlId)/demo-otp"
  Check ([string]::IsNullOrEmpty($code.otp) -eq $false) 'local demo OTP unavailable'
  $unlocked=Post-Java "$basePath/requests/$($ul.controlId)/confirm" @{confirmed=$true;otpCode=$code.otp}
  Check ($unlocked.status -eq 'COMPLETED') 'OTP unlock failed'
  $uAgain=Post-Java "$basePath/requests/$($ul.controlId)/confirm" @{confirmed=$true;otpCode=$code.otp}
  Check ($uAgain.status -eq 'COMPLETED') 'idempotent unlock replay failed'
  $ik='d15-increase-'+[guid]::NewGuid().ToString('N')
  $inc=Post-Java "$basePath/prepare" @{action='LIMIT_INCREASE';newSingleLimit=([string]$newLimit);requestId=$ik}
  Check ($inc.status -eq 'PENDING_OTP') 'increase did not request OTP'
  $ic=Get-Java "$basePath/requests/$($inc.controlId)/demo-otp"
  $done=Post-Java "$basePath/requests/$($inc.controlId)/confirm" @{confirmed=$true;otpCode=$ic.otp}
  Check ($done.status -eq 'COMPLETED') 'limit increase failed'
  $newCards=Get-Java '/api/demo/cards';$after=$null
  foreach($c in $newCards){if([long]$c.cardId -eq $CardId){$after=$c;break}}
  Check ($after.status -eq 'ACTIVE') 'card status not ACTIVE after unlock'
  Check ([decimal]$after.singleTransactionLimit -eq $newLimit) 'limit inconsistent'
  Check ([decimal](Get-Java '/api/demo/balance').balance -eq $balanceBefore) 'bank balance was mutated'
  Write-Host "D15 TEST PASS: cardId=$CardId, lock/unlock/OTP/increase/idempotency/no-balance-mutation" -ForegroundColor Green
  Write-Host "Request IDs: lock=$($l.controlId), unlock=$($ul.controlId), limit=$($inc.controlId)"
} finally {Remove-Item Env:D15_BANK_BEARER -ErrorAction SilentlyContinue}
