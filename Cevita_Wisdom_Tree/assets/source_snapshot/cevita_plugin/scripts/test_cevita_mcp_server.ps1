param(
  [string]$ProjectRoot = (Resolve-Path "$PSScriptRoot\..\..\..").Path,
  [string]$PythonExe = $env:CEVITA_PYTHON
)

$ErrorActionPreference = "Stop"

if (-not $PythonExe) {
  $knownCodexPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
  if (Test-Path $knownCodexPython) {
    $PythonExe = (Resolve-Path $knownCodexPython).Path
  } else {
    $PythonExe = (Get-Command python -ErrorAction Stop).Source
  }
}

$ProjectRoot = (Resolve-Path $ProjectRoot).Path
& $PythonExe (Join-Path $ProjectRoot "cevita_core\tests\mcp_smoke_test.py")
