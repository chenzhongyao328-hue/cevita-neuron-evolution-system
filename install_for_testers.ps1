[CmdletBinding()]
param(
  [string]$CevitaHome = "",
  [Alias("CoreInstallPath", "CevitaCore")]
  [string]$InstalledCore = "",
  [string]$PythonExe = "",
  [string]$LicenseFile = "",
  [string]$ActivationCustomer = "",
  [string]$PersonalPluginPath = "",
  [string]$ReleaseEdition = "tester",
  [switch]$RequireLicense,
  [switch]$SkipUpgradeCleanup
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$nestedInstaller = Join-Path $projectRoot "plugins\cevita\scripts\install_cevita.ps1"
if (-not (Test-Path -LiteralPath $nestedInstaller)) {
  throw "Cevita installer component is missing: $nestedInstaller"
}

$nestedArgs = @{
  ProjectRoot = $projectRoot
  ReleaseEdition = $ReleaseEdition
}
if ($CevitaHome) { $nestedArgs.CevitaHome = $CevitaHome }
if ($InstalledCore) { $nestedArgs.InstalledCore = $InstalledCore }
if ($PythonExe) { $nestedArgs.PythonExe = $PythonExe }
if ($LicenseFile) { $nestedArgs.LicenseFile = $LicenseFile }
if ($ActivationCustomer) { $nestedArgs.ActivationCustomer = $ActivationCustomer }
if ($RequireLicense) { $nestedArgs.RequireLicense = $true }
if ($SkipUpgradeCleanup) { $nestedArgs.SkipUpgradeCleanup = $true }

& $nestedInstaller @nestedArgs
if ($LASTEXITCODE -ne 0) {
  throw "Cevita core installer failed with exit code $LASTEXITCODE"
}

$personalPlugin = if ($PersonalPluginPath) { [System.IO.Path]::GetFullPath($PersonalPluginPath) } else { Join-Path $env:USERPROFILE "cevita_marketplace\plugins\cevita" }
$sourcePlugin = Join-Path $projectRoot "plugins\cevita"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $personalPlugin) | Out-Null
if (Test-Path -LiteralPath $personalPlugin) {
  Remove-Item -LiteralPath $personalPlugin -Recurse -Force
}
Copy-Item -LiteralPath $sourcePlugin -Destination $personalPlugin -Recurse -Force

Write-Host "Cevita tester installation completed."
Write-Host "Core: $InstalledCore"
Write-Host "Runtime: $CevitaHome"
Write-Host "Plugin: $personalPlugin"
