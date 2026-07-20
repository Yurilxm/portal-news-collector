"""Configurações centralizadas carregadas de variáveis de ambiente (.env)."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent

for env_path in (ROOT_DIR / ".env", BASE_DIR / ".env"):
    if env_path.exists():
        load_dotenv(env_path)
        break
else:
    load_dotenv()

DB_PATH = Path(os.getenv("DB_PATH", str(BASE_DIR / "scraper.db")))
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))

API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))

_cors = os.getenv("CORS_ORIGINS", "*").strip()
CORS_ORIGINS = ["*"] if _cors == "*" else [o.strip() for o in _cors.split(",") if o.strip()]

DELAY_ENTRE_REQUISICOES = float(os.getenv("DELAY_ENTRE_REQUISICOES", "1.0"))
MAX_JOBS_MANTIDOS = int(os.getenv("MAX_JOBS_MANTIDOS", "200"))

OLLAMA_ENABLED = os.getenv("OLLAMA_ENABLED", "false").lower() in ("1", "true", "yes", "on")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))
OLLAMA_MAX_CONTENT_CHARS = int(os.getenv("OLLAMA_MAX_CONTENT_CHARS", "6000"))
