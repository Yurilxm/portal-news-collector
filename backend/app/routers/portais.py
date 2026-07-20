"""CRUD de portais + disparo de jobs (detectar padrão / coletar notícias)."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from .. import jobs
from ..news_scraper import db
from ..news_scraper.mask import detectar_mascara, detectar_varios
from ..news_scraper.pipeline import coletar_portal, coletar_varios
from ..schemas import JobRefOut, PortalIn, PortalOut

router = APIRouter()


def _get_portal_or_404(portal_id: int):
    portal = db.get_portal(portal_id)
    if not portal:
        raise HTTPException(status_code=404, detail="Portal não encontrado.")
    return portal


@router.get("", response_model=list[PortalOut])
def listar_portais():
    return db.list_portais()


@router.post("", response_model=PortalOut, status_code=201)
def criar_portal(portal: PortalIn):
    try:
        portal_id = db.add_portal(portal.nome, portal.url_listagem, portal.dias_retroativos, portal.ativo)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Não foi possível cadastrar: {exc}")
    return db.get_portal(portal_id)


@router.post("/coletar-todos", response_model=JobRefOut)
def coletar_todos(
    portal_id: Optional[list[int]] = Query(
        default=None,
        description="Pode repetir o parâmetro para rodar só nesses portais. Se omitido, roda em todos os portais ativos.",
    ),
    horas: Optional[float] = Query(
        default=None, gt=0, le=8760,
        description="Janela retroativa em horas para esta coleta (sobrepõe o padrão de cada portal).",
    ),
    pular_redeteccao: bool = Query(
        default=False,
        description="Se True, usa só a máscara já salva de cada portal, sem tentar redetectar mesmo se achar poucos links.",
    ),
):
    def tarefa(log, progresso, cancelado):
        return coletar_varios(
            portal_ids=portal_id, horas=horas, log=log, progresso=progresso, cancelado=cancelado,
            pular_redeteccao=pular_redeteccao,
        )

    job_id = jobs.criar_job("coletar_todos", tarefa)
    return {"job_id": job_id}


@router.post("/detectar-todos", response_model=JobRefOut)
def detectar_todos(
    portal_id: Optional[list[int]] = Query(
        default=None,
        description="Pode repetir o parâmetro para rodar só nesses portais. Se omitido, roda em todos os portais ativos.",
    ),
):
    def tarefa(log, progresso, cancelado):
        return detectar_varios(portal_ids=portal_id, log=log, progresso=progresso, cancelado=cancelado)

    job_id = jobs.criar_job("detectar_todos", tarefa)
    return {"job_id": job_id}


@router.get("/{portal_id}", response_model=PortalOut)
def obter_portal(portal_id: int):
    return _get_portal_or_404(portal_id)


@router.put("/{portal_id}", response_model=PortalOut)
def atualizar_portal(portal_id: int, portal: PortalIn):
    _get_portal_or_404(portal_id)
    db.update_portal(portal_id, portal.nome, portal.url_listagem, portal.dias_retroativos, portal.ativo)
    return db.get_portal(portal_id)


@router.delete("/{portal_id}", status_code=204)
def excluir_portal(portal_id: int):
    _get_portal_or_404(portal_id)
    db.delete_portal(portal_id)


@router.post("/{portal_id}/detectar", response_model=JobRefOut)
def detectar(portal_id: int):
    portal = _get_portal_or_404(portal_id)

    def tarefa(log, progresso, cancelado):
        return detectar_mascara(portal, log=log, progresso=progresso, cancelado=cancelado)

    job_id = jobs.criar_job("detectar", tarefa, portal_id=portal_id)
    return {"job_id": job_id}


@router.post("/{portal_id}/coletar", response_model=JobRefOut)
def coletar(
    portal_id: int,
    horas: Optional[float] = Query(default=None, gt=0, le=8760,
        description="Janela retroativa em horas para esta coleta (sobrepõe o padrão do portal)."),
    pular_redeteccao: bool = Query(
        default=False,
        description="Se True, usa só a máscara já salva, sem tentar redetectar mesmo se achar poucos links.",
    ),
):
    portal = _get_portal_or_404(portal_id)

    def tarefa(log, progresso, cancelado):
        return coletar_portal(
            portal, log=log, horas=horas, progresso=progresso, cancelado=cancelado,
            pular_redeteccao=pular_redeteccao,
        )

    job_id = jobs.criar_job("coletar", tarefa, portal_id=portal_id)
    return {"job_id": job_id}
