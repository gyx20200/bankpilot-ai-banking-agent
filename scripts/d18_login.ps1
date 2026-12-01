# D18 demo-only login helper. Never prints token or password. Only LOCAL Java bank.
param([string]$Base='http://127.0.0.1:8080')
$ErrorActionPreference='Stop'
$name=Read-Host '输入本地模拟银行用户的登录用户名'
$secret=Read-Host '输入此模拟用户密码' -AsSecureString
$ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
  $plain=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
  $json=@{username=$name;password=$plain}|ConvertTo-Json -Compress
  $login=Invoke-RestMethod -Uri "$Base/api/auth/login" -Method Post `
    -ContentType 'application/json' -Body ([Text.Encoding]::UTF8.GetBytes($json))
  if(-not $login.token){throw 'Login response has no token'}
  $env:D18_BANK_BEARER="Bearer $($login.token)"
  $me=Invoke-RestMethod -Uri "$Base/api/auth/me" -Headers @{Authorization=$env:D18_BANK_BEARER}
  Write-Host "D18 login PASS; verified demo userId=$($me.userId)" -ForegroundColor Green
  Write-Host 'Token is available in D18_BANK_BEARER for this PowerShell session only. Do not print/commit it.'
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
  Remove-Variable secret,plain,json,login,name -ErrorAction SilentlyContinue
}
