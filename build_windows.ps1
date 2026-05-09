$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$spec = Join-Path $projectRoot "ExpenseTracker.spec"

if (-not (Test-Path $python)) {
    throw "Virtual environment Python not found at $python"
}

if (-not (Test-Path $spec)) {
    throw "PyInstaller spec not found at $spec"
}

& $python -m pip install -r (Join-Path $projectRoot "requirements.txt")
& $python -m pip install pyinstaller
& $python -m PyInstaller --noconfirm --clean $spec

$builtExe = Join-Path $projectRoot "dist\Expense Tracker\Expense Tracker.exe"
if (-not (Test-Path $builtExe)) {
    throw "Build finished, but the executable was not found at $builtExe"
}

Write-Host ""
Write-Host "Build completed:"
Write-Host $builtExe
