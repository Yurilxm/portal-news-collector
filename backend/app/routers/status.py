"""Resumo agregado de status por portal (seletores detectados, contagens, período)."""

from fastapi import APIRouter

from ..news_scraper import db
from ..schemas import StatusResumoOut

router = APIRouter()


@router.get("", response_model=StatusResumoOut)
def status_geral():
    portais = db.list_portais()
    agregados = db.status_por_portal()
    linhas = []

    for p in portais:
        mask = db.get_mask(p["id"])
        agr = agregados.get(p["id"])
        total = agr["total"] if agr else 0
        desconhecidas = agr["desconhecidas"] if agr else 0
        periodo = f"{agr['data_min']} a {agr['data_max']}" if agr and agr["data_min"] else None
        ultima_coleta = agr["ultima_coleta"] if agr else None

        if not mask:
            status = "sem_mascara"
        elif total == 0:
            status = "sem_noticias"
        else:
            status = "ok"

        linhas.append({
            "portal_id": p["id"],
            "nome": p["nome"],
            "url_listagem": p["url_listagem"],
            "ativo": bool(p["ativo"]),
            "dias_retroativos": p["dias_retroativos"],
            "status": status,
            "total_noticias": total,
            "data_desconhecida": desconhecidas,
            "periodo_coberto": periodo,
            "ultima_coleta": ultima_coleta,
            "mascara_detectada_em": mask["atualizado_em"] if mask else None,
            "link_selector": mask["link_selector"] if mask else None,
            "title_selector": mask.get("title_selector") if mask else None,
            "date_selector": mask.get("date_selector") if mask else None,
            "author_selector": mask.get("author_selector") if mask else None,
        })

    return {
        "portais_cadastrados": len(portais),
        "portais_com_noticias": sum(1 for l in linhas if l["total_noticias"] > 0),
        "portais_sem_dados": sum(1 for l in linhas if l["total_noticias"] == 0),
        "total_noticias": sum(l["total_noticias"] for l in linhas),
        "portais": linhas,
    }
