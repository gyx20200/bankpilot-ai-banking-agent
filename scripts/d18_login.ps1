param(
    [string]$Base = "http://127.0.0.1:8080"
)

$ErrorActionPreference = "Stop"

$username = Read-Host "Input demo bank username"
$securePassword = Read-Host "Input demo bank password" -AsSecureString

$ptr = [IntPtr]::Zero

try {
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR(
        $securePassword
    )

    $plainPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR(
        $ptr
    )

    $payload = @{
        username = $username
        password = $plainPassword
    } | ConvertTo-Json -Compress

    $response = Invoke-RestMethod `
        -Uri "$Base/api/auth/login" `
        -Method Post `
        -ContentType "application/json" `
        -Body ([Text.Encoding]::UTF8.GetBytes($payload))

    $candidates = @(
        $response.token
        $response.accessToken
        $response.access_token
        $response.jwt
        $response.data.token
        $response.data.accessToken
        $response.data.access_token
    )

    $token = $null

    foreach ($candidate in $candidates) {
        if ($candidate) {
            $token = [string]$candidate
            break
        }
    }

    if (-not $token) {
        $keys = $response.PSObject.Properties.Name -join ", "
        throw "Login response has no recognized token field. Keys: $keys"
    }

    if ($token.StartsWith("Bearer ")) {
        $env:D18_BANK_BEARER = $token
    }
    else {
        $env:D18_BANK_BEARER = "Bearer $token"
    }

    $me = Invoke-RestMethod `
        -Uri "$Base/api/auth/me" `
        -Headers @{ Authorization = $env:D18_BANK_BEARER } `
        -Method Get

    Write-Host "D18 LOGIN PASS" -ForegroundColor Green
    Write-Host "Verified user ID: $($me.userId)"
    Write-Host "D18_BANK_BEARER is set in current session."

}
finally {
    if ($ptr -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    }

    Remove-Variable plainPassword, payload, response, token `
        -ErrorAction SilentlyContinue
}
