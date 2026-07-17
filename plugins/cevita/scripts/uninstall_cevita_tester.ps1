param(
  [Alias("CevitaHome")]
  [string]$CevitaHome = "",
  [Alias("CoreInstallPath", "CevitaCore")]
  [string]$InstalledCore = "",
  [string]$PythonExe = $env:CEVITA_PYTHON,
  [switch]$RemoveInstalledCore,
  [switch]$RemovePluginConfig,
  [switch]$ArchiveRuntime,
  [switch]$RemoveRuntime
)

$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
if ([System.Console]::OutputEncoding.WebName -ne "utf-8") {
  [System.Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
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

function Assert-UserPath {
  param([string]$Path)

  $full = [System.IO.Path]::GetFullPath($Path)
  $allowedRoots = @(
    [System.IO.Path]::GetFullPath((if (Test-Path -LiteralPath "D:\") { "D:\Cevita" } else { Join-Path $env:LOCALAPPDATA "Cevita" })),
    [System.IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA "Cevita"))
  )

  foreach ($root in $allowedRoots) {
    if ($full.StartsWith($root.TrimEnd('\'), [System.StringComparison]::OrdinalIgnoreCase)) {
      return $full
    }
  }

  throw "Refusing to modify path outside expected user data roots: $full"
}

if (-not $CevitaHome) {
  $CevitaHome = Resolve-DefaultCevitaHome
}
if (-not $InstalledCore) {
  $InstalledCore = Resolve-DefaultInstalledCore
}

$CevitaHome = Assert-UserPath $CevitaHome
$InstalledCore = Assert-UserPath $InstalledCore
$PythonExe = Resolve-Python $PythonExe
$pluginRoot = Resolve-Path "$PSScriptRoot\.." -ErrorAction SilentlyContinue
$result = [ordered]@{
  status = "ok"
  runtime_home = $CevitaHome
  installed_core = $InstalledCore
  stopped_processes = @()
  actions = @()
}

$processes = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
  Where-Object {
    ($_.Name -in @("python.exe", "pythonw.exe")) -and
    $_.CommandLine -and
    $_.CommandLine.Contains("cevita.cli") -and
    $_.CommandLine.Contains("serve") -and
    $_.CommandLine.Contains($CevitaHome)
  }

foreach ($proc in $processes) {
  Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
  $result.stopped_processes += $proc.ProcessId
}

try {
  & $PythonExe -m pip uninstall -y cevita-core | Out-Host
  $result.actions += "pip_uninstall_cevita_core"
} catch {
  $result.actions += "pip_uninstall_failed_nonfatal"
}

if ($RemovePluginConfig -and $pluginRoot) {
  $mcp = Join-Path $pluginRoot.Path ".mcp.json"
  if (Test-Path -LiteralPath $mcp) {
    Remove-Item -LiteralPath $mcp -Force
    $result.actions += "removed_plugin_mcp_config"
  }
}

if ($RemoveInstalledCore -and (Test-Path -LiteralPath $InstalledCore)) {
  Remove-Item -LiteralPath $InstalledCore -Recurse -Force
  $result.actions += "removed_installed_core"
}

if (($ArchiveRuntime -or $RemoveRuntime) -and (Test-Path -LiteralPath $CevitaHome)) {
  $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
  $archiveParent = Split-Path -Parent $CevitaHome
  $archivePath = Join-Path $archiveParent "Cevita_runtime_backup_$stamp"
  Move-Item -LiteralPath $CevitaHome -Destination $archivePath
  $result.actions += "archived_runtime_to_$archivePath"
  if ($RemoveRuntime) {
    $result.actions += "runtime_was_archived_not_hard_deleted"
  }
}

Write-Output ($result | ConvertTo-Json -Depth 8)

