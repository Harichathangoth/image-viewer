<#
.SYNOPSIS
    Build the Windows installer (Inno Setup) and portable ZIP distribution.
#>
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$DistAppDir = Join-Path $ProjectRoot "dist\SreenilPixel"
if (-not (Test-Path (Join-Path $DistAppDir "SreenilPixel.exe"))) {
    & (Join-Path $PSScriptRoot "build_exe.ps1")
}

# Create portable ZIP archive
$ZipPath = Join-Path $ProjectRoot "dist\SreenilPixel-1.0.0-win64-portable.zip"
if (Test-Path $ZipPath) {
    Remove-Item $ZipPath -Force
}
Compress-Archive -Path "$DistAppDir\*" -DestinationPath $ZipPath
Write-Host "Portable ZIP created: $ZipPath"

# Compile Inno Setup installer if ISCC.exe is installed
$IsccCandidates = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
)
$Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    $Cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($Cmd) { $Iscc = $Cmd.Source }
}

if ($Iscc) {
    & $Iscc (Join-Path $ProjectRoot "installer\SreenilPixel.iss")
    Write-Host "Inno Setup installer compiled under dist\installer\"
} else {
    Write-Warning "Inno Setup 6 (ISCC.exe) not installed. Portable ZIP was built; run installer\SreenilPixel.iss with Inno Setup 6 to generate setup.exe."
}
