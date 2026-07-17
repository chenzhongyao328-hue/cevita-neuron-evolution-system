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
$installer = Join-Path $PSScriptRoot "install_for_testers.ps1"
if (-not (Test-Path -LiteralPath $installer)) {
  throw "Cevita tester installer is missing: $installer"
}

& $installer @PSBoundParameters
exit $LASTEXITCODE
