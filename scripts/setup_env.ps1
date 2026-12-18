<#
.SYNOPSIS
    Set up the Universal Image Studio Python 3.12+ virtual environment on Windows.
#>
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "uv is required. Install from https://docs.astral.sh/uv/ or use python -m venv."
}

uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"

Write-Host ""
Write-Host "Environment ready."
Write-Host "Run app:   .venv\Scripts\python.exe -m universal_image_studio"
