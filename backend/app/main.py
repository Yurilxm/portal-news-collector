"""Ponto de entrada do microserviço: `uvicorn app.main:app --reload --port 8000`."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import CORS_ORIGINS, OLLAMA_ENABLED, OLLAMA_MODEL
from .news_scraper import db, ollama_client
from .routers import jobs, noticias, ollama, portais, status

app = FastAPI(
    title="Raspador Inteligente de Notícias",
    description="Cadastro de portais, detecção automática de padrão de HTML e coleta de notícias.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    db.init_db()


@app.get("/health")
def health():
    payload = {"status": "ok", "ollama": {"habilitado": OLLAMA_ENABLED, "modelo": OLLAMA_MODEL}}
    if OLLAMA_ENABLED:
        status_ollama = ollama_client.verificar_status()
        payload["ollama"]["online"] = status_ollama["online"]
        payload["ollama"]["modelo_disponivel"] = status_ollama["modelo_disponivel"]
    return payload


app.include_router(portais.router, prefix="/api/portais", tags=["portais"])
app.include_router(noticias.router, prefix="/api/noticias", tags=["noticias"])
app.include_router(status.router, prefix="/api/status", tags=["status"])
app.include_router(jobs.router, prefix="/api/jobs", tags=["jobs"])
app.include_router(ollama.router, prefix="/api/ollama", tags=["ollama"])
