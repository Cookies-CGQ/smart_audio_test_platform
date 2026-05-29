$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
try {
  docker compose -f docker-compose.yml -f docker-compose.hardware.yml down
} catch {
  docker compose down
}
Write-Host "已停止。"
