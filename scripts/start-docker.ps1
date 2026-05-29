$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if (-not (Test-Path .env)) {
  Copy-Item .env.example .env
  Write-Host "已创建 .env，请按需修改 SECRET_KEY / 端口。"
}

$useHardware = $env:USE_HARDWARE
if ($useHardware -eq "1") {
  docker compose -f docker-compose.yml -f docker-compose.hardware.yml up -d --build
} else {
  docker compose up -d --build
}

Write-Host "启动完成： http://127.0.0.1:8080"
