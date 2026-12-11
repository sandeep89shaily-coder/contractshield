param([switch]$PasswordFreeLocal, [switch]$StripeSandbox)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
docker info --format '{{.ServerVersion}}' | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Start Docker Desktop first." }
$secretDir = Join-Path $env:LOCALAPPDATA "ContractShieldPreview"
$secretFile = Join-Path $secretDir "preview.env"
if (!(Test-Path $secretFile)) {
    New-Item -ItemType Directory -Force -Path $secretDir | Out-Null
    $secure = Read-Host "Enter DeepSeek API key" -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
        if ($key -notmatch '^[a-zA-Z0-9_-]+$') { throw "Invalid key format." }
        $bytes = New-Object byte[] 24
        $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
        $password = [Convert]::ToBase64String($bytes)
        $content = "DEEPSEEK_API_KEY=$key`nCONTRACTSHIELD_PREVIEW_PASSWORD=$password`n"
        [IO.File]::WriteAllText($secretFile, $content, (New-Object Text.UTF8Encoding($false)))
        Write-Host "Preview password: $password"
        Write-Host "Save this password securely. Secrets file is outside the repository."
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
        Remove-Variable key,content,secure -ErrorAction SilentlyContinue
    }
}
if ($StripeSandbox) {
    $existing = [IO.File]::ReadAllText($secretFile)
    if ($existing -notmatch '(?m)^CONTRACTSHIELD_STRIPE_TEST_KEY=(?:sk_test_|rk_test_)[a-zA-Z0-9_]+\s*
$env:CONTRACTSHIELD_LOCAL_NO_PASSWORD = if ($PasswordFreeLocal) { "1" } else { "0" }
if ($PasswordFreeLocal) { Write-Warning "Local testing only. Do not connect a public tunnel without an independent access gateway." }
docker compose -p contractshield-web -f compose.web.yml up -d --build
if ($LASTEXITCODE -ne 0) { throw "Container startup failed." }
Write-Host "Local preview: http://127.0.0.1:8501"
Write-Host "Only use nonconfidential synthetic or public samples."
Start-Process "http://127.0.0.1:8501"
) {
        $secure = Read-Host "Enter Stripe SANDBOX secret key (sk_test_)" -AsSecureString
        $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        try {
            $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
            if ($key -notmatch '^(sk_test_|rk_test_)[a-zA-Z0-9_]+
$env:CONTRACTSHIELD_LOCAL_NO_PASSWORD = if ($PasswordFreeLocal) { "1" } else { "0" }
if ($PasswordFreeLocal) { Write-Warning "Local testing only. Do not connect a public tunnel without an independent access gateway." }
docker compose -p contractshield-web -f compose.web.yml up -d --build
if ($LASTEXITCODE -ne 0) { throw "Container startup failed." }
Write-Host "Local preview: http://127.0.0.1:8501"
Write-Host "Only use nonconfidential synthetic or public samples."
Start-Process "http://127.0.0.1:8501"
) { throw "Use a sandbox key only." }
            $existing = $existing -replace '(?m)^CONTRACTSHIELD_STRIPE_TEST_KEY=.*\r?\n?', ''
            $existing = $existing.TrimEnd() + "`nCONTRACTSHIELD_STRIPE_TEST_KEY=$key`n"
        } finally {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
            Remove-Variable key,secure -ErrorAction SilentlyContinue
        }
    }
    $existing = $existing -replace '(?m)^CONTRACTSHIELD_STRIPE_SANDBOX=.*\r?\n?', ''
    [IO.File]::WriteAllText($secretFile, ($existing.TrimEnd() + "`nCONTRACTSHIELD_STRIPE_SANDBOX=1`n"), (New-Object Text.UTF8Encoding($false)))
    Remove-Variable existing -ErrorAction SilentlyContinue
    Write-Host "Sandbox payment gate enabled. No live payments."
}
$env:CONTRACTSHIELD_ENV_FILE = $secretFile
$env:CONTRACTSHIELD_LOCAL_NO_PASSWORD = if ($PasswordFreeLocal) { "1" } else { "0" }
if ($PasswordFreeLocal) { Write-Warning "Local testing only. Do not connect a public tunnel without an independent access gateway." }
docker compose -p contractshield-web -f compose.web.yml up -d --build
if ($LASTEXITCODE -ne 0) { throw "Container startup failed." }
Write-Host "Local preview: http://127.0.0.1:8501"
Write-Host "Only use nonconfidential synthetic or public samples."
Start-Process "http://127.0.0.1:8501"
