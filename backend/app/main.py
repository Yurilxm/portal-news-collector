"""Ponto de entrada do microserviço: `uvicorn app.main:app --reload --port 8000`."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .news_scraper import db
from .routers import jobs, noticias, portais, status

app = FastAPI(
    title="Raspador Inteligente de Notícias",
    description="Cadastro de portais, detecção automática de padrão de HTML e coleta de notícias.",
    version="1.0.0",
)

# Liberado para qualquer origem: pensado para ser consumido por outros
# backends/frontends. Restrinja allow_origins em produção se necessário.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    db.init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(portais.router, prefix="/api/portais", tags=["portais"])
app.include_router(noticias.router, prefix="/api/noticias", tags=["noticias"])
app.include_router(status.router, prefix="/api/status", tags=["status"])
app.include_router(jobs.router, prefix="/api/jobs", tags=["jobs"])
