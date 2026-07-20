#!/usr/bin/env bash
# Portal News Collector — script de instalação (Linux/macOS)
# Uso: chmod +x install.sh && ./install.sh

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/.venv"
REQUIREMENTS="$ROOT/backend/requirements.txt"
ENV_EXAMPLE="$ROOT/.env.example"
ENV_FILE="$ROOT/.env"
DATA_DIR="$ROOT/backend/data"

step()  { echo -e "\n\033[36m==> $1\033[0m"; }
ok()    { echo -e "    \033[32mOK:\033[0m $1"; }
warn()  { echo -e "    \033[33mAVISO:\033[0m $1"; }
fail()  { echo -e "\033[31mERRO: $1\033[0m" >&2; exit 1; }

echo ""
echo " Portal News Collector — Instalação"
echo "===================================="

# --- Python ---
step "Verificando Python 3.11+"
PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then
        version=$("$cmd" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
        major=${version%%.*}
        minor=${version#*.}
        if [ "$major" -gt 3 ] || { [ "$major" -eq 3 ] && [ "$minor" -ge 11 ]; }; then
            PYTHON="$cmd"
            break
        fi
    fi
done
[ -n "$PYTHON" ] || fail "Python 3.11+ não encontrado."
ok "Python encontrado ($PYTHON, versão $version)"

# --- venv ---
step "Criando ambiente virtual (.venv)"
if [ ! -d "$VENV" ]; then
    "$PYTHON" -m venv "$VENV"
    ok "Ambiente virtual criado"
else
    ok "Ambiente virtual já existe"
fi

# shellcheck disable=SC1091
source "$VENV/bin/activate"

# --- dependências ---
step "Instalando dependências Python"
pip install --upgrade pip -q
pip install -r "$REQUIREMENTS"
ok "Dependências instaladas"

# --- playwright ---
step "Instalando Chromium (Playwright)"
python -m playwright install chromium
ok "Chromium instalado"

# --- .env ---
step "Configurando variáveis de ambiente"
if [ ! -f "$ENV_FILE" ]; then
    cp "$ENV_EXAMPLE" "$ENV_FILE"
    ok ".env criado a partir de .env.example"
    warn "Revise o arquivo .env (URL do Ollama, portas, etc.)"
else
    ok ".env já existe — mantido sem alterações"
fi

# --- pastas ---
step "Preparando pastas de dados"
mkdir -p "$DATA_DIR"
ok "Pasta backend/data pronta"

# --- teste Ollama ---
step "Testando conexão com Ollama (se habilitado)"
(
    cd "$ROOT/backend"
    python -c "
from app.config import OLLAMA_ENABLED, OLLAMA_BASE_URL, OLLAMA_MODEL
from app.news_scraper import ollama_client
if not OLLAMA_ENABLED:
    print('DESABILITADO')
else:
    s = ollama_client.verificar_status()
    if s['online'] and s['modelo_disponivel']:
        print(f'OK|{OLLAMA_BASE_URL}|{OLLAMA_MODEL}')
    elif s['online']:
        print(f\"SEM_MODELO|{OLLAMA_MODEL}|{','.join(s['modelos_instalados'])}\")
    else:
        print(f\"OFFLINE|{OLLAMA_BASE_URL}|{s.get('erro','')}\")
" 2>/dev/null || echo "SKIP"
) | while IFS= read -r line; do
    case "$line" in
        DESABILITADO) ok "Ollama desabilitado no .env (OLLAMA_ENABLED=false)" ;;
        OK\|*) IFS='|' read -r _ url model <<< "$line"; ok "Ollama online em $url — modelo $model" ;;
        SEM_MODELO\|*) IFS='|' read -r _ model models <<< "$line"; warn "Ollama online, mas modelo '$model' não encontrado"; warn "Modelos instalados: $models" ;;
        OFFLINE\|*) IFS='|' read -r _ url err <<< "$line"; warn "Ollama offline em $url — resumos IA não funcionarão até conectar" ;;
        SKIP) warn "Não foi possível testar Ollama" ;;
    esac
done

echo ""
echo -e "\033[32m Instalação concluída!\033[0m"
echo ""
echo " Próximos passos:"
echo ""
echo "   1. Ative o ambiente virtual:"
echo "      source .venv/bin/activate"
echo ""
echo "   2. Inicie o backend (terminal 1):"
echo "      ./start.sh backend"
echo ""
echo "   3. Inicie o frontend (terminal 2):"
echo "      ./start.sh frontend"
echo ""
echo "   4. Acesse:"
echo "      Frontend:  http://localhost:8080"
echo "      API docs:  http://localhost:8000/docs"
echo ""
