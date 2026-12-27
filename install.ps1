<#
.SYNOPSIS
  Install or update LumiACGN Themes for Antigravity (Windows).
#>
$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Source = Join-Path $RepoRoot 'plugins\lumiacgn-themes'
$TargetRoot = Join-Path $env:USERPROFILE '.gemini\config\plugins'
$Target = Join-Path $TargetRoot 'lumiacgn-themes'
$Legacy = Join-Path $TargetRoot 'fumo-plush-themes'

if (-not (Test-Path $Source)) {
  throw "Plugin source not found: $Source"
}

New-Item -ItemType Directory -Force -Path $TargetRoot | Out-Null

if (Test-Path $Target) {
  Remove-Item -Recurse -Force $Target
}
Copy-Item -Recurse -Force $Source $Target

if (Test-Path $Legacy) {
  Remove-Item -Recurse -Force $Legacy
  Write-Host "Removed legacy plugin folder: $Legacy" -ForegroundColor Yellow
}

Write-Host "Installed LumiACGN Themes to: $Target" -ForegroundColor Green
Write-Host "Open Antigravity -> Settings > Appearance > Preset (or Plugins -> LumiACGN Themes) to apply."
