param(
  [string]$ComposeFile = ".\compose.yaml"
)
$ErrorActionPreference = "Stop"

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  throw "未找到 docker CLI。请先安装并启动 Docker Desktop。"
}
if (-not (Test-Path $ComposeFile)) {
  if (Test-Path ".\docker-compose.yml") {
    $ComposeFile = ".\docker-compose.yml"
  } elseif (Test-Path ".\docker-compose.yaml") {
    $ComposeFile = ".\docker-compose.yaml"
  } else {
    throw "仓库没有 compose.yaml/docker-compose.yml。不要猜服务名；请先根据现有 Dockerfile 和端口编写 Compose。"
  }
}

Write-Host "1/5 Validate Compose"
docker compose -f $ComposeFile config -q
if ($LASTEXITCODE -ne 0) { throw "docker compose config 失败" }

Write-Host "2/5 Build"
docker compose -f $ComposeFile build
if ($LASTEXITCODE -ne 0) { throw "docker compose build 失败" }

Write-Host "3/5 Start"
docker compose -f $ComposeFile up -d
if ($LASTEXITCODE -ne 0) { throw "docker compose up 失败" }

Write-Host "4/5 Container status"
docker compose -f $ComposeFile ps

Write-Host "5/5 Recent logs"
docker compose -f $ComposeFile logs --tail 120

Write-Host ""
Write-Host "D19 Compose smoke completed. 请继续执行 HTTP health checks 和重启恢复测试。"
Write-Host "注意：验收时不要执行 docker compose down -v；这会删除命名卷中的数据库数据。"
