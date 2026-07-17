param(
  [string]$ProjectRoot = "",
  [string]$CevitaHome = "",
  [Alias("CoreInstallPath", "CevitaCore")]
  [string]$InstalledCore = "",
  [string]$PythonExe = $env:CEVITA_PYTHON,
  [string]$OutputDir = ""
)

$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:CEVITA_HOME = $CevitaHome
if ([System.Console]::OutputEncoding.WebName -ne "utf-8") {
  [System.Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
}

function New-CevitaChineseName {
  return [string]::Concat(
    [char]0x80FD,
    [char]0x529B,
    [char]0x8FDB,
    [char]0x5316,
    [char]0x4F53
  )
}

function Resolve-DefaultProjectRoot {
  $candidate = Resolve-Path -LiteralPath "$PSScriptRoot\..\..\.." -ErrorAction SilentlyContinue
  if ($candidate -and (Test-Path -LiteralPath (Join-Path $candidate.Path "cevita_core\pyproject.toml"))) {
    return $candidate.Path
  }
  $here = (Get-Location).Path
  if (Test-Path -LiteralPath (Join-Path $here "cevita_core\pyproject.toml")) {
    return $here
  }
  throw "Cannot locate Cevita project root. Pass -ProjectRoot."
}

function Resolve-Python {
  param([string]$Requested)

  if ($Requested -and (Test-Path -LiteralPath $Requested)) {
    return (Resolve-Path -LiteralPath $Requested).Path
  }
  $knownCodexPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
  if (Test-Path -LiteralPath $knownCodexPython) {
    return (Resolve-Path -LiteralPath $knownCodexPython).Path
  }
  return (Get-Command python -ErrorAction Stop).Source
}

function Resolve-DefaultCevitaHome {
  if (Test-Path -LiteralPath "D:\") {
    return "D:\Cevita\runtime"
  }
  return (Join-Path $env:LOCALAPPDATA "Cevita\runtime")
}

function Resolve-DefaultInstalledCore {
  if (Test-Path -LiteralPath "D:\") {
    return "D:\Cevita\core"
  }
  return (Join-Path $env:LOCALAPPDATA "Cevita\core")
}

function Copy-IfExists {
  param(
    [string]$Source,
    [string]$Destination
  )

  if (Test-Path -LiteralPath $Source) {
    $parent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Destination -Force
  }
}

function Invoke-DiagnosticCommand {
  param(
    [string]$Name,
    [string]$FilePath,
    [string[]]$Arguments,
    [string]$WorkingDirectory,
    [string]$OutDir
  )

  $stdout = Join-Path $OutDir "$Name.out.txt"
  $stderr = Join-Path $OutDir "$Name.err.txt"
  $proc = Start-Process `
    -FilePath $FilePath `
    -ArgumentList $Arguments `
    -WorkingDirectory $WorkingDirectory `
    -RedirectStandardOutput $stdout `
    -RedirectStandardError $stderr `
    -NoNewWindow `
    -Wait `
    -PassThru

  return [ordered]@{
    name = $Name
    exit_code = $proc.ExitCode
    stdout = $stdout
    stderr = $stderr
  }
}

if (-not $ProjectRoot) {
  $ProjectRoot = Resolve-DefaultProjectRoot
}
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path

if (-not $CevitaHome) {
  $CevitaHome = Resolve-DefaultCevitaHome
}
$CevitaHome = [System.IO.Path]::GetFullPath($CevitaHome)

if (-not $InstalledCore) {
  $InstalledCore = Resolve-DefaultInstalledCore
}
$InstalledCore = [System.IO.Path]::GetFullPath($InstalledCore)

if (-not $OutputDir) {
  $OutputDir = Join-Path $CevitaHome "reports\diagnostics"
}
$OutputDir = [System.IO.Path]::GetFullPath($OutputDir)

$PythonExe = Resolve-Python $PythonExe
$modulePath = Join-Path $InstalledCore "cevita"
if (Test-Path -LiteralPath $modulePath) {
  $env:PYTHONPATH = $InstalledCore
} else {
  $env:PYTHONPATH = Join-Path $ProjectRoot "cevita_core"
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$staging = Join-Path $OutputDir "Cevita_diagnostics_$stamp"
$commandDir = Join-Path $staging "commands"
$fileDir = Join-Path $staging "files"
New-Item -ItemType Directory -Force -Path $commandDir, $fileDir | Out-Null

$summary = [ordered]@{
  product = "Cevita"
  created_at = (Get-Date).ToString("o")
  project_root = $ProjectRoot
  runtime_home = $CevitaHome
  installed_core = $InstalledCore
  python = $PythonExe
  pythonpath = $env:PYTHONPATH
  commands = @()
  copied_files = @()
  note = "This diagnostics package avoids private memory databases and captures only configuration, reports and command outputs."
}

$cevitaChineseName = New-CevitaChineseName
$common = @("-m", "cevita.cli", "--home", $CevitaHome, "--json")
$summary.commands += Invoke-DiagnosticCommand -Name "version" -FilePath $PythonExe -Arguments ($common + @("version")) -WorkingDirectory $ProjectRoot -OutDir $commandDir
$summary.commands += Invoke-DiagnosticCommand -Name "self_check" -FilePath $PythonExe -Arguments ($common + @("self-check", "--project-root", $ProjectRoot)) -WorkingDirectory $ProjectRoot -OutDir $commandDir
$summary.commands += Invoke-DiagnosticCommand -Name "vault_audit" -FilePath $PythonExe -Arguments ($common + @("vault-audit")) -WorkingDirectory $ProjectRoot -OutDir $commandDir
$summary.commands += Invoke-DiagnosticCommand -Name "asset_search" -FilePath $PythonExe -Arguments ($common + @("asset-search", "--query", "CAD", "--limit", "20")) -WorkingDirectory $ProjectRoot -OutDir $commandDir
$summary.commands += Invoke-DiagnosticCommand -Name "quality_gate" -FilePath $PythonExe -Arguments ($common + @("quality-gate", "--project", "cevita", "--paths", (Join-Path $ProjectRoot "INSTALL_FOR_TESTERS.md"), "--required-terms", "Cevita", $cevitaChineseName)) -WorkingDirectory $ProjectRoot -OutDir $commandDir
$summary.commands += Invoke-DiagnosticCommand -Name "system_diagnostics" -FilePath $PythonExe -Arguments ($common + @("system-diagnostics")) -WorkingDirectory $ProjectRoot -OutDir $commandDir
$summary.commands += Invoke-DiagnosticCommand -Name "cleanup_audit" -FilePath $PythonExe -Arguments ($common + @("cleanup-audit", "--project-root", $ProjectRoot, "--archive-root", (Join-Path $CevitaHome "archive"), "--no-report")) -WorkingDirectory $ProjectRoot -OutDir $commandDir

$mcpTest = Join-Path $ProjectRoot "cevita_core\tests\mcp_config_smoke_test.py"
$mcpConfig = Join-Path $ProjectRoot "plugins\cevita\.mcp.json"
if (Test-Path -LiteralPath $mcpTest) {
  $summary.commands += Invoke-DiagnosticCommand -Name "mcp_config_smoke" -FilePath $PythonExe -Arguments @($mcpTest, $mcpConfig) -WorkingDirectory $ProjectRoot -OutDir $commandDir
}

$filesToCopy = @(
  @{ source = Join-Path $ProjectRoot "INSTALL_FOR_TESTERS.md"; target = "INSTALL_FOR_TESTERS.md" },
  @{ source = Join-Path $ProjectRoot "plugins\cevita\README.md"; target = "plugin_README.md" },
  @{ source = Join-Path $ProjectRoot "plugins\cevita\.codex-plugin\plugin.json"; target = "plugin.json" },
  @{ source = Join-Path $ProjectRoot "plugins\cevita\.mcp.json"; target = ".mcp.json" },
  @{ source = Join-Path $ProjectRoot "cevita_core\pyproject.toml"; target = "pyproject.toml" },
  @{ source = Join-Path $ProjectRoot "RELEASE_NOTES_0.3.19_OWNER_PASSWORD_HOTFIX.md"; target = "RELEASE_NOTES_0.3.19_OWNER_PASSWORD_HOTFIX.md" },
  @{ source = Join-Path $ProjectRoot "RELEASE_NOTES_0.3.18_COMMERCIAL_HARDENING.md"; target = "RELEASE_NOTES_0.3.18_COMMERCIAL_HARDENING.md" },
  @{ source = Join-Path $ProjectRoot "RELEASE_NOTES_0.3.17_COMMERCIAL_INSTALLER_UX.md"; target = "RELEASE_NOTES_0.3.17_COMMERCIAL_INSTALLER_UX.md" },
  @{ source = Join-Path $ProjectRoot "RELEASE_NOTES_0.3.16_IDLE_GPU_LOCAL_LEARNING.md"; target = "RELEASE_NOTES_0.3.16_IDLE_GPU_LOCAL_LEARNING.md" },
  @{ source = Join-Path $ProjectRoot "RELEASE_NOTES_0.3.15_NO_CONSOLE_RESIDENT.md"; target = "RELEASE_NOTES_0.3.15_NO_CONSOLE_RESIDENT.md" },
  @{ source = Join-Path $ProjectRoot "RELEASE_NOTES_0.3.14_INSTALLER_HOTFIX.md"; target = "RELEASE_NOTES_0.3.14_INSTALLER_HOTFIX.md" },
  @{ source = Join-Path $ProjectRoot "RELEASE_NOTES_0.3.13_LOCAL_MINI_MODEL.md"; target = "RELEASE_NOTES_0.3.13_LOCAL_MINI_MODEL.md" },
  @{ source = Join-Path $ProjectRoot "docs\AGENT_COMPATIBILITY.md"; target = "AGENT_COMPATIBILITY.md" },
  @{ source = Join-Path $ProjectRoot "docs\PILOT_ONBOARDING.md"; target = "PILOT_ONBOARDING.md" },
  @{ source = Join-Path $ProjectRoot "docs\TESTER_FEEDBACK_FORM.md"; target = "TESTER_FEEDBACK_FORM.md" },
  @{ source = Join-Path $CevitaHome "reports\self_check_latest.json"; target = "reports\self_check_latest.json" },
  @{ source = Join-Path $CevitaHome "reports\self_check_latest.md"; target = "reports\self_check_latest.md" },
  @{ source = Join-Path $CevitaHome "reports\cleanup_latest.json"; target = "reports\cleanup_latest.json" },
  @{ source = Join-Path $CevitaHome "reports\cleanup_latest.md"; target = "reports\cleanup_latest.md" },
  @{ source = Join-Path $CevitaHome "reports\quality_gates\quality_gate_latest.json"; target = "reports\quality_gate_latest.json" },
  @{ source = Join-Path $CevitaHome "reports\system_diagnostics\system_noise_latest.json"; target = "reports\system_noise_latest.json" },
  @{ source = Join-Path $CevitaHome "learning_vault\manifest.json"; target = "learning_vault_manifest.json" },
  @{ source = Join-Path $CevitaHome "index\software_assets.json"; target = "software_assets.json" }
)

foreach ($item in $filesToCopy) {
  $destination = Join-Path $fileDir $item.target
  Copy-IfExists -Source $item.source -Destination $destination
  if (Test-Path -LiteralPath $destination) {
    $summary.copied_files += $item.target
  }
}

$summaryPath = Join-Path $staging "summary.json"
$summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $summaryPath -Encoding UTF8

$zipPath = Join-Path $OutputDir "Cevita_diagnostics_$stamp.zip"
if (Test-Path -LiteralPath $zipPath) {
  Remove-Item -LiteralPath $zipPath -Force
}
Compress-Archive -Path (Join-Path $staging "*") -DestinationPath $zipPath -Force

Write-Host ""
Write-Host "Cevita diagnostics package created:"
Write-Host $zipPath
Write-Output (@{
  status = "ok"
  diagnostics_zip = $zipPath
  summary = $summaryPath
} | ConvertTo-Json -Depth 8)

