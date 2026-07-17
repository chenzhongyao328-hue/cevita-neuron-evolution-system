param(
  [string]$OutputRoot = "",
  [switch]$KeepStaging
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if ([string]::IsNullOrWhiteSpace($OutputRoot)) {
  $OutputRoot = Join-Path $scriptDir "release"
}

New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null

$pythonExe = ""
if ($env:PYTHON -and (Test-Path -LiteralPath $env:PYTHON)) {
  $pythonExe = $env:PYTHON
} elseif (Test-Path -LiteralPath "D:\python\python.exe") {
  $pythonExe = "D:\python\python.exe"
} else {
  $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
  if ($pythonCommand) {
    $pythonExe = $pythonCommand.Source
  }
}
if ([string]::IsNullOrWhiteSpace($pythonExe)) {
  throw "Python was not found. Install Python or set PYTHON to python.exe."
}

& $pythonExe (Join-Path $scriptDir "build_release_assets.py")
if ($LASTEXITCODE -ne 0) {
  throw "Asset build failed."
}

& $pythonExe (Join-Path $scriptDir "cevita_wisdom_tree.py") export
if ($LASTEXITCODE -ne 0) {
  throw "Wisdom tree export failed."
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$packageName = "Cevita_Wisdom_Tree_10Neurons_v0.5.0_$stamp"
$stagingName = "Cevita_Wisdom_Tree"
$stagingDir = Join-Path $OutputRoot $stagingName
$zipPath = Join-Path $OutputRoot "$packageName.zip"

if (Test-Path -LiteralPath $stagingDir) {
  $resolvedOutput = [System.IO.Path]::GetFullPath($OutputRoot)
  $resolvedStaging = [System.IO.Path]::GetFullPath($stagingDir)
  if (!$resolvedStaging.StartsWith($resolvedOutput, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to clean staging path outside output root: $resolvedStaging"
  }
  Remove-Item -LiteralPath $stagingDir -Recurse -Force
}

New-Item -ItemType Directory -Force -Path $stagingDir | Out-Null

$files = @(
  "LICENSE",
  "NOTICE",
  "README.md",
  "VERSION.txt",
  "config.json",
  "cevita_wisdom_tree.py",
  "quality_gate.py",
  "self_check.py",
  "full_acceptance_test.py",
  "tester_acceptance.py",
  "build_release_assets.py",
  "Package_Cevita_Wisdom_Tree.ps1",
  "START_HERE.bat",
  "Open_Cevita_Wisdom_Tree.bat",
  "Run_Cevita_Tester_Acceptance.bat",
  "Run_Cevita_Quality_Gate.bat",
  "Run_Cevita_Full_Acceptance.bat"
)

foreach ($file in $files) {
  $source = Join-Path $scriptDir $file
  if (!(Test-Path -LiteralPath $source)) {
    throw "Required file missing: $source"
  }
  Copy-Item -LiteralPath $source -Destination (Join-Path $stagingDir $file) -Force
}

foreach ($folder in @("data", "docs", "assets")) {
  $sourceFolder = Join-Path $scriptDir $folder
  if (!(Test-Path -LiteralPath $sourceFolder)) {
    throw "Required folder missing: $sourceFolder"
  }
  Copy-Item -LiteralPath $sourceFolder -Destination (Join-Path $stagingDir $folder) -Recurse -Force
}

$runtimeSource = Join-Path $scriptDir "runtime"
$runtimeStaging = Join-Path $stagingDir "runtime"
$exportsSource = Join-Path $runtimeSource "exports"
if (!(Test-Path -LiteralPath $exportsSource)) {
  throw "Required runtime export folder missing: $exportsSource"
}
New-Item -ItemType Directory -Force -Path $runtimeStaging | Out-Null
Copy-Item -LiteralPath $exportsSource -Destination (Join-Path $runtimeStaging "exports") -Recurse -Force
foreach ($runtimeFile in @("wisdom_tree_state.json")) {
  $sourceRuntimeFile = Join-Path $runtimeSource $runtimeFile
  if (Test-Path -LiteralPath $sourceRuntimeFile) {
    Copy-Item -LiteralPath $sourceRuntimeFile -Destination (Join-Path $runtimeStaging $runtimeFile) -Force
  }
}

$manifestPath = Join-Path $stagingDir "PACKAGE_MANIFEST.txt"
$manifestLines = New-Object System.Collections.Generic.List[string]
$manifestLines.Add("Package: $packageName")
$manifestLines.Add("Created: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')")
$manifestLines.Add("Product: Cevita")
$manifestLines.Add("")
$manifestLines.Add("Included files:")
Get-ChildItem -LiteralPath $stagingDir -Recurse -File |
  Sort-Object FullName |
  ForEach-Object {
    $relative = $_.FullName.Substring($stagingDir.Length + 1)
    $manifestLines.Add(("{0}`t{1}" -f $relative, $_.Length))
  }
[System.IO.File]::WriteAllLines($manifestPath, $manifestLines, [System.Text.UTF8Encoding]::new($false))

if (Test-Path -LiteralPath $zipPath) {
  Remove-Item -LiteralPath $zipPath -Force
}

Compress-Archive -LiteralPath $stagingDir -DestinationPath $zipPath -CompressionLevel Optimal

$zipItem = Get-Item -LiteralPath $zipPath
$sizeKB = [math]::Round($zipItem.Length / 1KB, 2)
$sizeMB = [math]::Round($zipItem.Length / 1MB, 2)
Write-Host "Created package: $zipPath"
Write-Host "Size: $sizeKB KB ($sizeMB MB)"

$archiveRoot = "D:\Cevita\archive\cevita_wisdom_tree_packages"
New-Item -ItemType Directory -Force -Path $archiveRoot | Out-Null
$resolvedArchive = [System.IO.Path]::GetFullPath($archiveRoot)
$resolvedOutputRoot = [System.IO.Path]::GetFullPath($OutputRoot)
if (!$resolvedArchive.StartsWith("D:\Cevita\archive", [System.StringComparison]::OrdinalIgnoreCase)) {
  throw "Refusing to archive packages outside D:\Cevita\archive: $resolvedArchive"
}
$oldPackages = Get-ChildItem -LiteralPath $OutputRoot -Filter "Cevita_Wisdom_Tree_10Neurons_v*.zip" -File |
  Where-Object { $_.FullName -ne $zipItem.FullName } |
  Sort-Object LastWriteTime
foreach ($oldPackage in $oldPackages) {
  $resolvedOldPackage = [System.IO.Path]::GetFullPath($oldPackage.FullName)
  if (!$resolvedOldPackage.StartsWith($resolvedOutputRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to move package outside output root: $resolvedOldPackage"
  }
  $destination = Join-Path $archiveRoot $oldPackage.Name
  if (Test-Path -LiteralPath $destination) {
    $baseName = [System.IO.Path]::GetFileNameWithoutExtension($oldPackage.Name)
    $destination = Join-Path $archiveRoot ("{0}_archived_{1}.zip" -f $baseName, (Get-Date -Format "yyyyMMdd_HHmmss"))
  }
  Move-Item -LiteralPath $oldPackage.FullName -Destination $destination
  Write-Host "Archived old package: $destination"
}

if ($KeepStaging) {
  Write-Host "Staging folder: $stagingDir"
} else {
  Remove-Item -LiteralPath $stagingDir -Recurse -Force
  Write-Host "Staging folder removed."
}
