param(
  [string]$ProjectRoot = "",
  [string]$CevitaHome = "",
  [Alias("CoreInstallPath", "CevitaCore")]
  [string]$InstalledCore = "",
  [switch]$SkipCodexCacheCleanup
)

$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

function Write-Utf8NoBom {
  param(
    [string]$Path,
    [string]$Text
  )
  $encoding = [System.Text.UTF8Encoding]::new($false)
  [System.IO.File]::WriteAllText($Path, $Text, $encoding)
}

function ConvertTo-SafeName {
  param([string]$Text)
  $safe = $Text
  foreach ($char in [System.IO.Path]::GetInvalidFileNameChars()) {
    $safe = $safe.Replace([string]$char, "_")
  }
  $safe = $safe.Replace("\", "_").Replace("/", "_").Replace(":", "_")
  return $safe
}

function Test-SamePath {
  param([string]$A, [string]$B)
  if (-not $A -or -not $B) { return $false }
  return [System.IO.Path]::GetFullPath($A).TrimEnd("\").Equals(
    [System.IO.Path]::GetFullPath($B).TrimEnd("\"),
    [System.StringComparison]::OrdinalIgnoreCase
  )
}

function Test-LegacyText {
  param([string]$Text)
  if (-not $Text) { return $false }
  $oldAgentName = "smart" + "brain"
  $oldAgentRuntime = $oldAgentName + "_runtime"
  $oldSpacedAgentName = "smart\s+" + "brain"
  return ($Text -match "$oldAgentName|$oldSpacedAgentName|$oldAgentRuntime|Cevita_020_install_extract|E:\\Cevita_local|Documents\\Cevita_core|Documents\\Cevita")
}

function Move-ToBackup {
  param(
    [string]$Path,
    [string]$BackupRoot,
    [string]$Reason
  )

  if (-not (Test-Path -LiteralPath $Path)) {
    return @{
      path = $Path
      action = "skip"
      reason = "missing"
    }
  }

  $resolved = [System.IO.Path]::GetFullPath($Path)
  $safe = ConvertTo-SafeName $resolved
  $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
  $destination = Join-Path $BackupRoot "$safe-$stamp"
  try {
    Move-Item -LiteralPath $resolved -Destination $destination -Force
    return @{
      path = $resolved
      action = "moved-to-backup"
      backup = $destination
      reason = $Reason
    }
  } catch {
    return @{
      path = $resolved
      action = "failed"
      reason = $Reason
      error = $_.Exception.Message
    }
  }
}

function Copy-RuntimeIfTargetEmpty {
  param(
    [string]$LegacyRuntime,
    [string]$TargetRuntime
  )

  $legacyDb = Join-Path $LegacyRuntime "db\cevita.sqlite"
  $targetDb = Join-Path $TargetRuntime "db\cevita.sqlite"
  if (-not (Test-Path -LiteralPath $legacyDb)) {
    return @{
      legacy = $LegacyRuntime
      action = "skip"
      reason = "legacy database not found"
    }
  }
  if (Test-Path -LiteralPath $targetDb) {
    return @{
      legacy = $LegacyRuntime
      action = "skip"
      reason = "target runtime already has database"
    }
  }

  New-Item -ItemType Directory -Path $TargetRuntime -Force | Out-Null
  foreach ($child in @("core", "db", "index", "learning_vault", "memory", "permissions")) {
    $src = Join-Path $LegacyRuntime $child
    $dst = Join-Path $TargetRuntime $child
    if (Test-Path -LiteralPath $src) {
      if (Test-Path -LiteralPath $dst) {
        Remove-Item -LiteralPath $dst -Recurse -Force
      }
      Copy-Item -LiteralPath $src -Destination $dst -Recurse -Force
    }
  }
  return @{
    legacy = $LegacyRuntime
    action = "migrated-to-current-runtime"
    target = $TargetRuntime
  }
}

if (-not $ProjectRoot) {
  $ProjectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..\..")).Path
} else {
  $ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
}

if (-not $CevitaHome) {
  if (Test-Path -LiteralPath "D:\") {
    $CevitaHome = "D:\Cevita\runtime"
  } else {
    $CevitaHome = Join-Path $env:LOCALAPPDATA "Cevita\runtime"
  }
}
$CevitaHome = [System.IO.Path]::GetFullPath($CevitaHome)

if (-not $InstalledCore) {
  if (Test-Path -LiteralPath "D:\") {
    $InstalledCore = "D:\Cevita\core"
  } else {
    $InstalledCore = Join-Path $env:LOCALAPPDATA "Cevita\core"
  }
}
$InstalledCore = [System.IO.Path]::GetFullPath($InstalledCore)

$reportRoot = Join-Path $CevitaHome "reports\upgrade_cleanup"
$backupRoot = Join-Path $CevitaHome "upgrade_backups"
New-Item -ItemType Directory -Path $reportRoot -Force | Out-Null
New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null

$summary = [ordered]@{
  ok = $true
  checked_at = (Get-Date).ToString("s")
  project_root = $ProjectRoot
  cevita_home = $CevitaHome
  installed_core = $InstalledCore
  migrations = @()
  moved_paths = @()
  disabled_tasks = @()
  task_failures = @()
  startup_shortcuts = @()
  cache_cleanup = @()
  pycache_removed = @()
  admin_followup_commands = @()
}

$legacyRuntimeCandidateRaw = @(
  (Join-Path $env:USERPROFILE "Documents\Cevita"),
  "D:\Cevita_local\runtime",
  "E:\Cevita_local\runtime"
)
$legacyRuntimeCandidates = @()
foreach ($candidate in $legacyRuntimeCandidateRaw) {
  if ($candidate -and -not (Test-SamePath $candidate $CevitaHome)) {
    $legacyRuntimeCandidates += $candidate
  }
}

foreach ($candidate in $legacyRuntimeCandidates) {
  if (Test-Path -LiteralPath $candidate) {
    $summary.migrations += (Copy-RuntimeIfTargetEmpty -LegacyRuntime $candidate -TargetRuntime $CevitaHome)
    $summary.moved_paths += (Move-ToBackup -Path $candidate -BackupRoot $backupRoot -Reason "legacy runtime home; keep one active Cevita path")
  }
}

$legacyCoreCandidateRaw = @(
  (Join-Path $env:USERPROFILE "Documents\Cevita_core"),
  "D:\Cevita_local\core",
  "E:\Cevita_local\core"
)
$legacyCoreCandidates = @()
foreach ($candidate in $legacyCoreCandidateRaw) {
  if ($candidate -and -not (Test-SamePath $candidate $InstalledCore)) {
    $legacyCoreCandidates += $candidate
  }
}

foreach ($candidate in $legacyCoreCandidates) {
  if (Test-Path -LiteralPath $candidate) {
    $summary.moved_paths += (Move-ToBackup -Path $candidate -BackupRoot $backupRoot -Reason "legacy installed core source")
  }
}

$cevitaChineseName = [string]::Concat(
  [char]0x80FD,
  [char]0x529B,
  [char]0x8FDB,
  [char]0x5316,
  [char]0x4F53
)
$legacyExtractRoots = @(
  (Join-Path $env:USERPROFILE ("Documents\" + $cevitaChineseName)),
  (Join-Path $env:USERPROFILE "Documents")
)
foreach ($root in $legacyExtractRoots) {
  if (-not (Test-Path -LiteralPath $root)) { continue }
  foreach ($pattern in @("Cevita_tester_0.3.2*", "Cevita_0.3.2*")) {
    foreach ($candidate in Get-ChildItem -LiteralPath $root -Directory -Filter $pattern -ErrorAction SilentlyContinue) {
      if (-not (Test-SamePath $candidate.FullName $ProjectRoot)) {
        $summary.moved_paths += (Move-ToBackup -Path $candidate.FullName -BackupRoot $backupRoot -Reason "legacy extracted tester package")
      }
    }
  }
}

if (-not $SkipCodexCacheCleanup) {
  $codexPersonalCache = Join-Path $env:USERPROFILE ".codex\plugins\cache\personal"
  $oldAgentCacheName = "smart" + "brain"
  foreach ($name in @("cevita", $oldAgentCacheName)) {
    $candidate = Join-Path $codexPersonalCache $name
    if (Test-Path -LiteralPath $candidate) {
      $summary.cache_cleanup += (Move-ToBackup -Path $candidate -BackupRoot $backupRoot -Reason "stale Codex plugin cache; force agent to reload installed package")
    }
  }
}

$startupFolders = @(
  (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup"),
  (Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs\Startup")
)

foreach ($folder in $startupFolders) {
  if (-not (Test-Path -LiteralPath $folder)) { continue }
  foreach ($lnk in Get-ChildItem -LiteralPath $folder -Filter "*.lnk" -ErrorAction SilentlyContinue) {
    try {
      $shell = New-Object -ComObject WScript.Shell
      $shortcut = $shell.CreateShortcut($lnk.FullName)
      $text = "$($shortcut.TargetPath) $($shortcut.Arguments) $($shortcut.WorkingDirectory)"
      if (Test-LegacyText $text) {
        $summary.startup_shortcuts += (Move-ToBackup -Path $lnk.FullName -BackupRoot $backupRoot -Reason "legacy startup shortcut")
      }
    } catch {
      $summary.startup_shortcuts += @{
        path = $lnk.FullName
        action = "failed"
        error = $_.Exception.Message
      }
    }
  }
}

try {
  $tasks = Get-ScheduledTask -ErrorAction Stop
  foreach ($task in $tasks) {
    $fullName = "$($task.TaskPath)$($task.TaskName)"
    $actionText = (($task.Actions | ForEach-Object { "$($_.Execute) $($_.Arguments)" }) -join " ")
    $isLegacy = ($task.TaskName -eq "Codex_Admin_Runner") -or (Test-LegacyText $actionText)
    if (-not $isLegacy) { continue }

    try {
      Disable-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath | Out-Null
      $summary.disabled_tasks += @{
        task = $fullName
        action = $actionText
        result = "disabled"
      }
    } catch {
      $summary.ok = $false
      $summary.task_failures += @{
        task = $fullName
        action = $actionText
        result = "needs-admin"
        error = $_.Exception.Message
      }
      $summary.admin_followup_commands += "Disable-ScheduledTask -TaskPath `"$($task.TaskPath)`" -TaskName `"$($task.TaskName)`""
    }
  }
} catch {
  $summary.ok = $false
  $summary.task_failures += @{
    result = "task-scan-failed"
    error = $_.Exception.Message
  }
}

foreach ($root in @($ProjectRoot, $InstalledCore)) {
  if (-not (Test-Path -LiteralPath $root)) { continue }
  foreach ($cache in Get-ChildItem -LiteralPath $root -Directory -Recurse -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq "__pycache__" }) {
    try {
      Remove-Item -LiteralPath $cache.FullName -Recurse -Force
      $summary.pycache_removed += $cache.FullName
    } catch {
      $summary.cache_cleanup += @{
        path = $cache.FullName
        action = "failed"
        error = $_.Exception.Message
      }
    }
  }
}

$json = $summary | ConvertTo-Json -Depth 8
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$reportPath = Join-Path $reportRoot "upgrade_cleanup_$stamp.json"
$latestPath = Join-Path $reportRoot "upgrade_cleanup_latest.json"
Write-Utf8NoBom -Path $reportPath -Text ($json + "`n")
Write-Utf8NoBom -Path $latestPath -Text ($json + "`n")

Write-Host "Cevita upgrade cleanup report: $reportPath"
if ($summary.admin_followup_commands.Count -gt 0) {
  Write-Host "Some legacy scheduled tasks need an elevated PowerShell to disable:"
  foreach ($cmd in $summary.admin_followup_commands) {
    Write-Host "  $cmd"
  }
}
