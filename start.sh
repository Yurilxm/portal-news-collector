#!/usr/bin/env bash
# Portal News Collector — iniciar backend ou frontend (Linux/macOS)
# Uso: ./start.sh backend   |   ./start.sh frontend

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/.venv"

usage() {
    echo "Uso: $0 {backend|frontend}"
    exit 1
}

[ $# -eq 1 ] || usage
[ -d "$VENV" ] || { echo "Ambiente virtual não encontrado. Execute primeiro: ./install.sh"; exit 1; }

# shellcheck disable=SC1091
source "$VENV/bin/activate"

case "$1" in
    backend)
        echo -e "\033[36mIniciando backend em http://localhost:8000\033[0m"
        echo "Documentação: http://localhost:8000/docs"
        cd "$ROOT/backend"
        uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
        ;;
    frontend)
        echo -e "\033[36mIniciando frontend em http://localhost:8080\033[0m"
        cd "$ROOT/frontend"
        python -m http.server 8080
        ;;
    *)
        usage
        ;;
esac
