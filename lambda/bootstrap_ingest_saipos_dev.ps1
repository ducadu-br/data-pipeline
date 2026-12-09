#requires -Version 5.1
# DUC-71 — Lambda ingest-saipos-dev (grava só no Neon de dev; sem EventBridge).
$ErrorActionPreference = "Stop"

$region = "sa-east-1"
$fnProd = "ingest-saipos"
$fnDev = "ingest-saipos-dev"
$role = "arn:aws:iam::589452309659:role/service-role/ingest_job-role-7r52zf43"
$s3keyProd = "deploy/lambda_saipos.zip"
$s3keyDev = "deploy/lambda_saipos_dev.zip"
$prodMarker = "ep-ancient-haze-acllxf1k"
$tunnelHost = "appdb.lucaseleal.com.br"

$repoRoot = Split-Path $PSScriptRoot -Parent
$sudEnvDev = Join-Path (Split-Path $repoRoot -Parent) "sistema-unico-ducadu\.env.dev"
$localEnvDev = Join-Path $repoRoot ".env.dev"
$accessFile = Join-Path $env:USERPROFILE ".cloudflared\ducadu-app-db.access.json"

function Read-DatabaseUrlDev {
    foreach ($path in @($localEnvDev, $sudEnvDev)) {
        if (-not (Test-Path $path)) { continue }
        foreach ($line in Get-Content $path) {
            if ($line -match '^\s*#' -or $line -notmatch '=') { continue }
            $k, $v = $line -split '=', 2
            if ($k.Trim() -eq "DATABASE_URL_DEV") { return $v.Trim().Trim('"').Trim("'") }
        }
    }
    return $null
}

if (-not (Test-Path $accessFile)) { throw "Falta credencial $accessFile" }
$access = Get-Content $accessFile -Raw | ConvertFrom-Json

$dbDev = Read-DatabaseUrlDev
if (-not $dbDev) { throw "Defina DATABASE_URL_DEV em $localEnvDev ou $sudEnvDev" }
if ($dbDev.Contains($prodMarker)) { throw "Recusado: DATABASE_URL_DEV é produção." }

$cfg = aws lambda get-function-configuration --region $region --function-name $fnProd --output json | ConvertFrom-Json
$vars = @{}
if ($cfg.Environment -and $cfg.Environment.Variables) {
    $cfg.Environment.Variables.PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value }
}
$vars["DATABASE_URL"] = $dbDev
$vars["INGEST_AMBIENTE"] = "dev"
$vars["CF_TUNNEL_HOSTNAME"] = $tunnelHost
$vars["CF_CLIENT_ID"] = $access.client_id
$vars["CF_CLIENT_SECRET"] = $access.client_secret
$vars.Remove("SCHEDULER_ROLE_ARN") | Out-Null

$envFile = Join-Path $PSScriptRoot "_ingest_dev_env.json"
$utf8NoBom = New-Object System.Text.UTF8Encoding $false
[System.IO.File]::WriteAllText($envFile, (@{ Variables = $vars } | ConvertTo-Json -Compress -Depth 12), $utf8NoBom)
$envArg = "file://$($envFile -replace '\\','/')"

# Garante artefato dev no S3 (cópia do último build de prod se ainda não existir dev)
try {
    aws s3api head-object --bucket ducadu-landing --key $s3keyDev --region $region 2>$null | Out-Null
} catch {
    Write-Host "Copiando $s3keyProd → $s3keyDev no S3..."
    aws s3 cp "s3://ducadu-landing/$s3keyProd" "s3://ducadu-landing/$s3keyDev" --region $region
}

$exists = $null
try { $exists = aws lambda get-function --region $region --function-name $fnDev 2>$null } catch {}

$codeArg = "S3Bucket=ducadu-landing,S3Key=$s3keyDev"
if (-not $exists) {
    Write-Host "Criando $fnDev..."
    aws lambda create-function `
        --region $region `
        --function-name $fnDev `
        --runtime python3.11 `
        --role $role `
        --handler lambda_function.lambda_handler `
        --timeout $cfg.Timeout `
        --memory-size $cfg.MemorySize `
        --code $codeArg `
        --environment $envArg | Out-Null
} else {
    Write-Host "Atualizando $fnDev..."
    aws lambda update-function-configuration --region $region --function-name $fnDev --environment $envArg | Out-Null
    aws lambda wait function-updated --region $region --function-name $fnDev
    aws lambda update-function-code --region $region --function-name $fnDev --s3-bucket ducadu-landing --s3-key $s3keyDev | Out-Null
}

Remove-Item $envFile -Force -ErrorAction SilentlyContinue
Write-Host "OK: $fnDev (INGEST_AMBIENTE=dev, sem scheduler)."
Write-Host "Smoke: aws lambda invoke --region sa-east-1 --function-name ingest-saipos-dev --cli-read-timeout 300 --payload file://invoke-cashiers-smoke.json out.json"