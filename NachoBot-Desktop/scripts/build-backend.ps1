$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$desktopDir = Split-Path -Parent $scriptDir
$repoRoot = Split-Path -Parent $desktopDir
$webuiDir = Join-Path $repoRoot "NachoBot-WebUI"
$venvDir = Join-Path $webuiDir ".venv"
$pythonExe = Join-Path $venvDir "Scripts\python.exe"
$backendDir = Join-Path $desktopDir "backend"

if (!(Test-Path $pythonExe)) {
    python -m venv $venvDir
}

& $pythonExe -m pip install --upgrade pip
Push-Location $webuiDir
try {
    & $pythonExe -m pip install -e ".[dev]"
    & $pythonExe -m PyInstaller `
        --name nachobot-webui `
        --onefile `
        --clean `
        --add-data "nachobot_webui/static;nachobot_webui/static" `
        "nachobot_webui/__main__.py"
}
finally {
    Pop-Location
}

New-Item -ItemType Directory -Force -Path $backendDir | Out-Null
Copy-Item -Force (Join-Path $webuiDir "dist\nachobot-webui.exe") (Join-Path $backendDir "nachobot-webui.exe")
Write-Host "Backend sidecar copied to $backendDir"
