param([ValidateRange(1,100)][int]$Limit = 8)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:CONTRACTSHIELD_ENV_FILE = Join-Path $env:LOCALAPPDATA "ContractShieldPreview\preview.env"
if (!(Test-Path $env:CONTRACTSHIELD_ENV_FILE)) { throw "Configure the preview first." }
$stamp = Get-Date -Format "yyyyMMdd-HHmmss-fff"
$remote = "/tmp/contractshield-benchmark-$stamp.jsonl"
$folder = Join-Path $env:LOCALAPPDATA "ContractShieldPreview\benchmarks"
New-Item -ItemType Directory -Force -Path $folder | Out-Null
$local = Join-Path $folder "benchmark-$stamp.jsonl"
Write-Host "Running $Limit synthetic cases using the configured paid DeepSeek API."
docker compose -f compose.web.yml exec -T contractshield python /app/run_web_benchmark.py --live --limit $Limit --output $remote
$runStatus = $LASTEXITCODE
docker compose -f compose.web.yml cp "contractshield:${remote}" "$local"
if ($LASTEXITCODE -ne 0) { throw "Could not export benchmark results." }
docker compose -f compose.web.yml exec -T contractshield rm -f $remote
Write-Host "Results: $local"
if ($runStatus -ne 0) { throw "Benchmark interrupted; exported partial results." }
