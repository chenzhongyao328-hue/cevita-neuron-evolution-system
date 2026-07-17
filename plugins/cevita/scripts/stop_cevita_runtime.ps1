param(
  [bool]$IncludeMcp = $true,
  [bool]$IncludeAgent = $true,
  [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

$result = [ordered]@{
  status = "ok"
  stopped_processes = @()
  note = "Stopped Cevita runtime processes only. No user data, memory, plugin files or installed core files were removed."
}

$processes = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
  Where-Object {
    ($_.Name -in @("python.exe", "pythonw.exe")) -and
    $_.CommandLine -and (
      ($IncludeMcp -and $_.CommandLine.Contains("cevita.mcp_server")) -or
      ($IncludeAgent -and $_.CommandLine.Contains("cevita.cli") -and $_.CommandLine.Contains("serve"))
    )
  }

foreach ($proc in $processes) {
  if (-not $DryRun) {
    Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
  }
  $result.stopped_processes += [ordered]@{
    pid = $proc.ProcessId
    name = $proc.Name
    command = $proc.CommandLine
    dry_run = [bool]$DryRun
  }
}

Write-Output ($result | ConvertTo-Json -Depth 8)
