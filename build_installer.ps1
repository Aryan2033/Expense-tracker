$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$buildWindowsScript = Join-Path $projectRoot "build_windows.ps1"
$iss = Join-Path $projectRoot "ExpenseTrackerInstaller.iss"
$iscc = "C:\Users\ASUS\AppData\Local\Programs\Inno Setup 6\ISCC.exe"

if (-not (Test-Path $buildWindowsScript)) {
    throw "Build script not found at $buildWindowsScript"
}

if (-not (Test-Path $iss)) {
    throw "Installer script not found at $iss"
}

if (-not (Test-Path $iscc)) {
    throw "Inno Setup compiler not found at $iscc"
}

& $buildWindowsScript
& $iscc $iss

$installer = Join-Path $projectRoot "installer-dist\ExpenseTrackerSetup.exe"
if (-not (Test-Path $installer)) {
    throw "Installer build finished, but the setup executable was not found at $installer"
}

Write-Host ""
Write-Host "Installer completed:"
Write-Host $installer
