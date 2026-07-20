# Portal News Collector — iniciar backend ou frontend (Windows)
# Uso: .\start.ps1 backend   |   .\start.ps1 frontend

param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet("backend", "frontend")]
    [string]$Servico
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$VenvUvicorn = Join-Path $Root ".venv\Scripts\uvicorn.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Ambiente virtual nao encontrado. Execute primeiro: .\install.ps1" -ForegroundColor Red
    exit 1
}

switch ($Servico) {
    "backend" {
        Write-Host "Iniciando backend em http://localhost:8000" -ForegroundColor Cyan
        Write-Host "Documentacao: http://localhost:8000/docs" -ForegroundColor DarkGray
        Set-Location (Join-Path $Root "backend")
        & $VenvUvicorn app.main:app --reload --host 0.0.0.0 --port 8000
    }
    "frontend" {
        Write-Host "Iniciando frontend em http://localhost:8080" -ForegroundColor Cyan
        Set-Location (Join-Path $Root "frontend")
        & $VenvPython -m http.server 8080
    }
}
