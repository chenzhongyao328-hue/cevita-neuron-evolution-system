param(
  [string]$ProjectRoot = (Resolve-Path "$PSScriptRoot\..\..\..").Path,
  [Alias("CevitaHome")]
  [string]$CevitaHome = "",
  [string]$PythonExe = "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe",
  [int]$Port = 8765,
  [switch]$Resident,
  [int]$ResidentIntervalSeconds = 900
)

$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

if (-not (Test-Path $PythonExe)) {
  $PythonExe = (Get-Command python -ErrorAction Stop).Source
}

if (-not $CevitaHome) {
  $bestDrive = $null
  foreach ($driveName in @("D", "E", "F", "C")) {
    $drive = Get-PSDrive -Name $driveName -ErrorAction SilentlyContinue
    if ($drive -and (-not $bestDrive -or $drive.Free -gt $bestDrive.Free)) {
      $bestDrive = $drive
    }
  }
  if ($bestDrive) {
    $CevitaHome = "$($bestDrive.Name):\Cevita\runtime"
  } else {
    $CevitaHome = Join-Path $env:LOCALAPPDATA "Cevita\runtime"
  }
}

$ProjectRoot = (Resolve-Path $ProjectRoot).Path
$CevitaHome = [System.IO.Path]::GetFullPath($CevitaHome)
$logDir = Join-Path $CevitaHome "reports\agent"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

$stdout = Join-Path $logDir "cevita_agent.out.log"
$stderr = Join-Path $logDir "cevita_agent.err.log"
$env:CEVITA_HOME = $CevitaHome
$env:PYTHONPATH = Join-Path $ProjectRoot "cevita_core"

$existing = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($existing) {
  Write-Host "Cevita Agent already has a listener on http://127.0.0.1:$Port"
  return
}

$args = @(
  "-m", "cevita.cli",
  "--home", $CevitaHome,
  "serve",
  "--host", "127.0.0.1",
  "--port", "$Port",
  "--project-root", $ProjectRoot,
  "--quiet"
)
if ($Resident) {
  $args += @("--resident", "--resident-interval-seconds", "$ResidentIntervalSeconds")
}

$proc = Start-Process -FilePath $PythonExe -ArgumentList $args -WorkingDirectory $ProjectRoot -RedirectStandardOutput $stdout -RedirectStandardError $stderr -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 2

Write-Host "Cevita Agent started: http://127.0.0.1:$Port"
Write-Host "pid: $($proc.Id)"
Write-Host "stdout: $stdout"
Write-Host "stderr: $stderr"

