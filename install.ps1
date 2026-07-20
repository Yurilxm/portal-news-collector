# Portal News Collector - script de instalacao (Windows)
# Uso: .\install.ps1
# Se der erro de politica de execucao: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

$ErrorActionPreference = "Stop"

$Root = $PSScriptRoot
$VenvPath = Join-Path $Root ".venv"
$VenvPython = Join-Path $VenvPath "Scripts\python.exe"
$VenvPip = Join-Path $VenvPath "Scripts\pip.exe"
$Requirements = Join-Path $Root "backend\requirements.txt"
$EnvExample = Join-Path $Root ".env.example"
$EnvFile = Join-Path $Root ".env"

function Write-Step($msg) {
    Write-Host ""
    Write-Host "==> $msg" -ForegroundColor Cyan
}

function Write-Ok($msg) {
    Write-Host "    OK: $msg" -ForegroundColor Green
}

function Write-WarnMsg($msg) {
    Write-Host "    AVISO: $msg" -ForegroundColor Yellow
}

Write-Host ""
Write-Host " Portal News Collector - Instalacao" -ForegroundColor White
Write-Host "====================================" -ForegroundColor DarkGray

# --- Python ---
Write-Step "Verificando Python 3.11+"
$PythonCmd = $null
$version = $null
foreach ($cmd in @("python", "py")) {
    try {
        $version = & $cmd -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
        if ($version) {
            $parts = $version.Split(".")
            $major = [int]$parts[0]
            $minor = [int]$parts[1]
            if ($major -gt 3 -or ($major -eq 3 -and $minor -ge 11)) {
                $PythonCmd = $cmd
                break
            }
        }
    } catch {}
}

if (-not $PythonCmd) {
    Write-Host "ERRO: Python 3.11+ nao encontrado. Instale em https://www.python.org/downloads/" -ForegroundColor Red
    exit 1
}
Write-Ok "$PythonCmd versao $version"

# --- venv ---
Write-Step "Criando ambiente virtual (.venv)"
if (-not (Test-Path $VenvPython)) {
    & $PythonCmd -m venv $VenvPath
    Write-Ok "Ambiente virtual criado"
} else {
    Write-Ok "Ambiente virtual ja existe"
}

# --- dependencias ---
Write-Step "Instalando dependencias Python"
& $VenvPython -m pip install --upgrade pip -q
& $VenvPip install -r $Requirements
Write-Ok "Dependencias instaladas"

# --- playwright ---
Write-Step "Instalando Chromium (Playwright)"
& $VenvPython -m playwright install chromium
Write-Ok "Chromium instalado"

# --- .env ---
Write-Step "Configurando variaveis de ambiente"
if (-not (Test-Path $EnvFile)) {
    Copy-Item $EnvExample $EnvFile
    Write-Ok ".env criado a partir de .env.example"
    Write-WarnMsg "Revise o arquivo .env (URL do Ollama, portas, etc.)"
} else {
    Write-Ok ".env ja existe - mantido sem alteracoes"
}

# --- pastas de dados ---
Write-Step "Preparando pastas de dados"
$DataDir = Join-Path $Root "backend\data"
if (-not (Test-Path $DataDir)) {
    New-Item -ItemType Directory -Path $DataDir -Force | Out-Null
}
Write-Ok "Pasta backend\data pronta"

# --- teste Ollama (opcional) ---
Write-Step "Testando conexao com Ollama (se habilitado)"
try {
    Push-Location (Join-Path $Root "backend")
    $ollamaTest = & $VenvPython -c @"
from app.config import OLLAMA_ENABLED, OLLAMA_BASE_URL, OLLAMA_MODEL
from app.news_scraper import ollama_client
if not OLLAMA_ENABLED:
    print('DESABILITADO')
else:
    s = ollama_client.verificar_status()
    if s['online'] and s['modelo_disponivel']:
        print('OK|' + OLLAMA_BASE_URL + '|' + OLLAMA_MODEL)
    elif s['online']:
        print('SEM_MODELO|' + OLLAMA_MODEL + '|' + ','.join(s['modelos_instalados']))
    else:
        print('OFFLINE|' + OLLAMA_BASE_URL + '|' + str(s.get('erro', '')))
"@
    Pop-Location

    if ($ollamaTest -eq "DESABILITADO") {
        Write-Ok "Ollama desabilitado no .env (OLLAMA_ENABLED=false)"
    }
    elseif ($ollamaTest -like "OK|*") {
        $parts = $ollamaTest -split '\|'
        Write-Ok "Ollama online em $($parts[1]) - modelo $($parts[2])"
    }
    elseif ($ollamaTest -like "SEM_MODELO|*") {
        $parts = $ollamaTest -split '\|'
        Write-WarnMsg "Ollama online, mas modelo '$($parts[1])' nao encontrado"
        Write-WarnMsg "Modelos instalados: $($parts[2])"
    }
    elseif ($ollamaTest -like "OFFLINE|*") {
        $parts = $ollamaTest -split '\|'
        Write-WarnMsg "Ollama offline em $($parts[1]) - resumos IA nao funcionarao ate conectar"
    }
    else {
        Write-WarnMsg "Nao foi possivel testar Ollama"
    }
}
catch {
    Write-WarnMsg "Teste do Ollama ignorado: $_"
}

# --- conclusao ---
Write-Host ""
Write-Host " Instalacao concluida!" -ForegroundColor Green
Write-Host ""
Write-Host " Proximos passos:" -ForegroundColor White
Write-Host ""
Write-Host "   1. Ative o ambiente virtual:" -ForegroundColor DarkGray
Write-Host "      .\.venv\Scripts\Activate.ps1"
Write-Host ""
Write-Host "   2. Inicie o backend (terminal 1):" -ForegroundColor DarkGray
Write-Host "      .\start.ps1 backend"
Write-Host ""
Write-Host "   3. Inicie o frontend (terminal 2):" -ForegroundColor DarkGray
Write-Host "      .\start.ps1 frontend"
Write-Host ""
Write-Host "   4. Acesse:" -ForegroundColor DarkGray
Write-Host "      Frontend:  http://localhost:8080"
Write-Host "      API docs:  http://localhost:8000/docs"
Write-Host ""
