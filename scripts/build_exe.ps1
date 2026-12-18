<#
.SYNOPSIS
    Build the Sreenil Pixel Windows executable via PyInstaller.
#>
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$VenvPyInstaller = Join-Path $ProjectRoot ".venv\Scripts\pyinstaller.exe"
if (Test-Path $VenvPyInstaller) {
    $PyInstaller = $VenvPyInstaller
} else {
    $Cmd = Get-Command pyinstaller -ErrorAction SilentlyContinue
    if (-not $Cmd) {
        Write-Error "PyInstaller not found at $VenvPyInstaller or on PATH. Run scripts\setup_env.ps1 first."
    }
    $PyInstaller = $Cmd.Source
}

& $PyInstaller --noconfirm --clean "scripts\universal_image_studio.spec"
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

$ExePath = Join-Path $ProjectRoot "dist\SreenilPixel\SreenilPixel.exe"
if (-not (Test-Path $ExePath)) {
    Write-Error "Expected executable missing: $ExePath"
}

Write-Host "Running smoke test on $ExePath..."
& $ExePath --smoke-test
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
Write-Host "Build and smoke test succeeded: $ExePath"
