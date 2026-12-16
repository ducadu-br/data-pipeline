#requires -Version 5.1
# Atualiza a policy gerenciada da role ingest_job (logs CloudWatch para todas as Lambdas do pipeline).
$ErrorActionPreference = "Stop"

$policyArn = "arn:aws:iam::589452309659:policy/service-role/AWSLambdaBasicExecutionRole-b2c13f02-8733-44c3-ad25-5b92c1e42767"
$doc = Join-Path $PSScriptRoot "iam_ingest_lambda_execution_document.json"

if (-not (Test-Path $doc)) { throw "Falta $doc" }

Write-Host ">> create-policy-version (set-as-default) $policyArn"
aws iam create-policy-version `
  --policy-arn $policyArn `
  --policy-document "file://$doc" `
  --set-as-default
if ($LASTEXITCODE -ne 0) { throw "create-policy-version falhou" }

Write-Host ">> OK — ingest-saipos / ingest-saipos-dev passam a gravar em /aws/lambda/<nome>"