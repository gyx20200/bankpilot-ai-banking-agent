# Read-only D18 Agent Skills/MCP check. Does not perform any bank writes.
param([string]$AgentBase='http://127.0.0.1:8000', [switch]$ExecuteSkill)
$ErrorActionPreference='Stop'
$token=$env:D18_BANK_BEARER
if(-not $token -or -not $token.StartsWith('Bearer ')) {throw 'Set D18_BANK_BEARER first.'}
$h=@{Authorization=$token}
$health=Invoke-RestMethod -Uri "$AgentBase/api/agent/health" -Method Get
if($health.status -ne 'ok'){throw 'Agent /health did not return ok'}
Write-Host 'PASS Agent health' -ForegroundColor Green
$catalog=Invoke-RestMethod -Uri "$AgentBase/api/agent/skills" -Method Get -Headers $h
if(-not $catalog.skills -or $catalog.executionMode -ne 'MCP_READ_ONLY'){throw 'Unexpected Skills catalog'}
Write-Host "PASS Skills catalog: $($catalog.skills.Count) trusted skills; MCP_READ_ONLY" -ForegroundColor Green
if($ExecuteSkill) {
  # Only fixed trusted Skills from app.skills.catalog; this skill uses GET bank tools.
  $result=Invoke-RestMethod -Uri "$AgentBase/api/agent/skills/skill_account_snapshot/execute" `
    -Method Post -Headers $h -ContentType 'application/json' -Body '{}'
  if($result.status -ne 'COMPLETED' -or $result.readOnly -ne $true) {throw 'Skill did not complete read-only'}
  Write-Host 'PASS MCP->Skill account snapshot (read-only)' -ForegroundColor Green
}
Write-Host 'D18 SKILLS READ-ONLY CHECK PASS' -ForegroundColor Green
