param(
  [string]$ProjectRoot = "",
  [string]$CevitaHome = "",
  [Alias("CoreInstallPath", "CevitaCore")]
  [string]$InstalledCore = "",
  [string]$PythonExe = $env:CEVITA_PYTHON,
  [string]$LicenseFile = "",
  [string]$ActivationCustomer = "",
  [string]$ReleaseEdition = "",
  [switch]$RequireLicense,
  [switch]$SkipUpgradeCleanup
)

$ErrorActionPreference = "Stop"

function Test-CevitaSourceRoot {
  param([string]$Candidate)

  if (-not $Candidate) {
    return $false
  }

  $directPyproject = Join-Path $Candidate "pyproject.toml"
  $directInit = Join-Path $Candidate "cevita\__init__.py"
  $packagePyproject = Join-Path $Candidate "cevita_core\pyproject.toml"
  $devPyproject = Join-Path $Candidate "core\pyproject.toml"

  return (
    ((Test-Path -LiteralPath $directPyproject) -and (Test-Path -LiteralPath $directInit)) -or
    (Test-Path -LiteralPath $packagePyproject) -or
    (Test-Path -LiteralPath $devPyproject)
  )
}

function Resolve-SourceCore {
  param([string]$ProjectRoot)

  $candidates = @(
    (Join-Path $ProjectRoot "cevita_core"),
    (Join-Path $ProjectRoot "core"),
    $ProjectRoot
  )

  foreach ($candidate in $candidates) {
    $resolved = Resolve-Path -LiteralPath $candidate -ErrorAction SilentlyContinue
    if (-not $resolved) {
      continue
    }
    $pyproject = Join-Path $resolved.Path "pyproject.toml"
    $init = Join-Path $resolved.Path "cevita\__init__.py"
    if ((Test-Path -LiteralPath $pyproject) -and (Test-Path -LiteralPath $init)) {
      return $resolved.Path
    }
  }

  throw "Cannot locate Cevita core source under $ProjectRoot. Expected cevita_core, core, or a direct Python package root."
}

function Resolve-DefaultProjectRoot {
  $candidates = @()
  if ($env:CEVITA_PROJECT_ROOT) {
    $candidates += $env:CEVITA_PROJECT_ROOT
  }
  $candidates += (Join-Path $PSScriptRoot "..\..\..")
  $candidates += (Get-Location).Path

  foreach ($candidate in $candidates) {
    $resolved = Resolve-Path -LiteralPath $candidate -ErrorAction SilentlyContinue
    if ($resolved -and (Test-CevitaSourceRoot -Candidate $resolved.Path)) {
      return $resolved.Path
    }
  }

  throw "Cannot locate Cevita project root. Pass -ProjectRoot or set CEVITA_PROJECT_ROOT."
}

function Resolve-DefaultCevitaHome {
  $bestDrive = $null
  foreach ($driveName in @("D", "E", "F", "C")) {
    $drive = Get-PSDrive -Name $driveName -ErrorAction SilentlyContinue
    if ($drive -and (-not $bestDrive -or $drive.Free -gt $bestDrive.Free)) {
      $bestDrive = $drive
    }
  }
  if ($bestDrive) {
    return "$($bestDrive.Name):\Cevita\runtime"
  }
  return (Join-Path $env:LOCALAPPDATA "Cevita\runtime")
}

function Resolve-DefaultInstalledCore {
  $bestDrive = $null
  foreach ($driveName in @("D", "E", "F", "C")) {
    $drive = Get-PSDrive -Name $driveName -ErrorAction SilentlyContinue
    if ($drive -and (-not $bestDrive -or $drive.Free -gt $bestDrive.Free)) {
      $bestDrive = $drive
    }
  }
  if ($bestDrive) {
    return "$($bestDrive.Name):\Cevita\core"
  }
  return (Join-Path $env:LOCALAPPDATA "Cevita\core")
}

function Resolve-Python {
  param([string]$Requested)

  if ($Requested -and (Test-Path $Requested)) {
    return (Resolve-Path $Requested).Path
  }

  $knownCodexPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
  if (Test-Path $knownCodexPython) {
    return (Resolve-Path $knownCodexPython).Path
  }

  $cmd = Get-Command python -ErrorAction Stop
  return $cmd.Source
}

function Write-Utf8NoBom {
  param(
    [string]$Path,
    [string]$Text
  )

  $encoding = [System.Text.UTF8Encoding]::new($false)
  [System.IO.File]::WriteAllText($Path, $Text, $encoding)
}

function Get-CevitaCoreVersion {
  param([string]$CoreRoot)

  $initPath = Join-Path $CoreRoot "cevita\__init__.py"
  if (-not (Test-Path -LiteralPath $initPath)) {
    return ""
  }
  $text = Get-Content -Raw -LiteralPath $initPath -Encoding UTF8
  $match = [regex]::Match($text, '__version__\s*=\s*"([^"]+)"')
  if ($match.Success) {
    return $match.Groups[1].Value
  }
  return ""
}

function Write-CevitaUpgradeManifest {
  param(
    [string]$ProjectRoot,
    [string]$CevitaHome,
    [string]$InstalledCore,
    [string]$SourceCore
  )

  $reportDir = Join-Path $CevitaHome "reports\upgrades"
  New-Item -ItemType Directory -Force -Path $reportDir | Out-Null
  $protected = @()
  foreach ($name in @("core", "index", "memory", "permissions", "learning_vault", "reports", "archive", "scripts")) {
    $path = Join-Path $CevitaHome $name
    $kind = if (Test-Path -LiteralPath $path -PathType Container) { "dir" } elseif (Test-Path -LiteralPath $path -PathType Leaf) { "file" } else { "missing" }
    $protected += [ordered]@{
      name = $name
      path = $path
      exists = (Test-Path -LiteralPath $path)
      type = $kind
    }
  }
  $payload = [ordered]@{
    ok = $true
    created_at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    source_core_version = (Get-CevitaCoreVersion -CoreRoot $SourceCore)
    installed_core_version_before = (Get-CevitaCoreVersion -CoreRoot $InstalledCore)
    project_root = $ProjectRoot
    runtime_home = $CevitaHome
    installed_core = $InstalledCore
    runtime_data_policy = "preserve-runtime-data-replace-program-core-only"
    protected_runtime_paths = $protected
    note = "Cevita upgrades replace the installed program core, plugin and generated caches only. Runtime memory, permissions, learning vault, reports and user data are not deleted or overwritten by core sync."
  }
  $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
  $manifestPath = Join-Path $reportDir "upgrade_manifest_$stamp.json"
  Write-Utf8NoBom -Path $manifestPath -Text (($payload | ConvertTo-Json -Depth 8) + "`n")
  Write-Host "Cevita data-safe upgrade manifest: $manifestPath"
}

$ProjectRoot = if ($ProjectRoot) { (Resolve-Path -LiteralPath $ProjectRoot).Path } else { Resolve-DefaultProjectRoot }
$CevitaHome = if ($CevitaHome) { [System.IO.Path]::GetFullPath($CevitaHome) } else { Resolve-DefaultCevitaHome }
$InstalledCore = if ($InstalledCore) { [System.IO.Path]::GetFullPath($InstalledCore) } else { Resolve-DefaultInstalledCore }
$PythonExe = Resolve-Python $PythonExe
$LicenseRequiredValue = if ($RequireLicense) { "1" } else { "0" }
if (-not $ReleaseEdition) {
  $ReleaseEdition = if ($RequireLicense) { "commercial" } else { "tester" }
}
$sourceCore = Join-Path $ProjectRoot "cevita_core"
$pluginRoot = Resolve-Path "$PSScriptRoot\.."
$mcpConfigPath = Join-Path $pluginRoot ".mcp.json"

$sourceCore = Resolve-SourceCore -ProjectRoot $ProjectRoot

Write-CevitaUpgradeManifest `
  -ProjectRoot $ProjectRoot `
  -CevitaHome $CevitaHome `
  -InstalledCore $InstalledCore `
  -SourceCore $sourceCore

if (-not $SkipUpgradeCleanup) {
  $upgradeCleanup = Join-Path $PSScriptRoot "upgrade_cleanup.ps1"
  if (Test-Path -LiteralPath $upgradeCleanup) {
    Write-Host "Running Cevita upgrade cleanup before install..."
    & $upgradeCleanup `
      -ProjectRoot $ProjectRoot `
      -CevitaHome $CevitaHome `
      -InstalledCore $InstalledCore
  }
}

New-Item -ItemType Directory -Force -Path $InstalledCore | Out-Null
$resolvedInstalledCore = [System.IO.Path]::GetFullPath($InstalledCore)
if (-not $resolvedInstalledCore.StartsWith($InstalledCore.TrimEnd('\'), [System.StringComparison]::OrdinalIgnoreCase)) {
  throw "Refusing to sync to unexpected InstalledCore: $resolvedInstalledCore"
}

foreach ($child in @("cevita", "tests", "pyproject.toml")) {
  $target = Join-Path $InstalledCore $child
  $resolvedTarget = [System.IO.Path]::GetFullPath($target)
  if (-not $resolvedTarget.StartsWith($resolvedInstalledCore.TrimEnd('\'), [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to remove outside InstalledCore: $resolvedTarget"
  }
  if (Test-Path -LiteralPath $target) {
    Remove-Item -LiteralPath $target -Recurse -Force
  }
}

$sourcePyproject = Join-Path $sourceCore "pyproject.toml"
$targetPyproject = Join-Path $InstalledCore "pyproject.toml"
Write-Utf8NoBom -Path $targetPyproject -Text (Get-Content -Raw -LiteralPath $sourcePyproject)
Copy-Item -LiteralPath (Join-Path $sourceCore "cevita") -Destination $InstalledCore -Recurse -Force
Copy-Item -LiteralPath (Join-Path $sourceCore "tests") -Destination $InstalledCore -Recurse -Force

Write-Host "Using Python: $PythonExe"
Write-Host "Synced Cevita core from: $sourceCore"
Write-Host "Installing Cevita core from: $InstalledCore"
& $PythonExe -m pip install -e $InstalledCore
if ($LASTEXITCODE -ne 0) {
  throw "Cevita core pip install failed with exit code $LASTEXITCODE"
}

Write-Host "Initializing Cevita home: $CevitaHome"
$env:CEVITA_HOME = $CevitaHome
$env:PYTHONPATH = $InstalledCore
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:CEVITA_REQUIRE_LICENSE = $LicenseRequiredValue
& $PythonExe -m cevita.cli --home $CevitaHome init
if ($LASTEXITCODE -ne 0) {
  throw "Cevita runtime initialization failed with exit code $LASTEXITCODE"
}

$policyArgs = @(
  "-m", "cevita.cli",
  "--home", $CevitaHome,
  "--json",
  "license-policy",
  "--write",
  "--edition", $ReleaseEdition,
  "--source", "windows-installer",
  "--reason", "Cevita installer wrote a persistent anti-copy policy for this machine."
)
if ($ActivationCustomer) {
  $policyArgs += @("--activation-customer", $ActivationCustomer)
}
if ($RequireLicense) {
  $policyArgs += "--require-license"
}
& $PythonExe @policyArgs
if ($LASTEXITCODE -ne 0) {
  throw "Cevita license policy write failed with exit code $LASTEXITCODE"
}

if ($LicenseFile) {
  Write-Host "Installing Cevita machine-bound license: $LicenseFile"
  & $PythonExe -m cevita.cli --home $CevitaHome --json license-install --source $LicenseFile
  if ($LASTEXITCODE -ne 0) {
    throw "Cevita license install failed with exit code $LASTEXITCODE"
  }
}

Write-Host "Writing Cevita activation request for this computer..."
$activationCustomerForRequest = if ($ActivationCustomer) { $ActivationCustomer } else { "tester-local-user" }
& $PythonExe -m cevita.cli --home $CevitaHome --json license-request --customer $activationCustomerForRequest --plan tester
if ($LASTEXITCODE -ne 0) {
  throw "Cevita activation request failed with exit code $LASTEXITCODE"
}

$enforceArgs = @("-m", "cevita.cli", "--home", $CevitaHome, "--json", "license-enforce")
if ($RequireLicense) {
  $enforceArgs += "--required"
}
& $PythonExe @enforceArgs
if ($LASTEXITCODE -ne 0) {
  throw "Cevita license enforcement failed with exit code $LASTEXITCODE"
}

$mcp = [ordered]@{
  mcpServers = [ordered]@{
    cevita = [ordered]@{
      command = $PythonExe
      args = @("-m", "cevita.mcp_server")
      env = [ordered]@{
        CEVITA_HOME = $CevitaHome
        PYTHONPATH = $InstalledCore
        PYTHONUTF8 = "1"
        PYTHONIOENCODING = "utf-8"
        CEVITA_REQUIRE_LICENSE = $LicenseRequiredValue
      }
    }
  }
}

$json = $mcp | ConvertTo-Json -Depth 12
Write-Utf8NoBom -Path $mcpConfigPath -Text ($json + "`n")

Write-Host "Wrote MCP config: $mcpConfigPath"
Write-Host "Cevita installed and initialized at $CevitaHome"
Write-Host "Activation request: $(Join-Path $CevitaHome 'permissions\activation_request.json')"

