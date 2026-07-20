"""Listagem paginada das notícias coletadas, com filtro por portal(is) e ordenação."""

import math
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from ..news_scraper import db, ollama_client
from ..news_scraper.storage import remover_arquivo
from ..schemas import ApagarNoticiasOut, NoticiaOut, NoticiasPaginadoOut

router = APIRouter()

ORDENACOES_VALIDAS = {"coletado_desc", "data_desc", "data_asc"}


@router.get("", response_model=NoticiasPaginadoOut)
def listar_noticias(
    portal_id: Optional[list[int]] = Query(default=None, description="Pode repetir o parâmetro para filtrar vários portais."),
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
    ordenar: str = Query(default="coletado_desc", description="coletado_desc | data_desc | data_asc"),
    agrupar_portal: bool = Query(default=False, description="Ordena primeiro por portal, agrupando os resultados."),
    pagina: int = Query(default=1, ge=1),
    tamanho_pagina: int = Query(default=20, ge=1, le=200),
):
    if ordenar not in ORDENACOES_VALIDAS:
        ordenar = "coletado_desc"

    total = db.contar_noticias(portal_ids=portal_id, data_inicio=data_inicio, data_fim=data_fim)
    offset = (pagina - 1) * tamanho_pagina
    itens = db.list_noticias(
        portal_ids=portal_id, data_inicio=data_inicio, data_fim=data_fim,
        ordenar=ordenar, agrupar_portal=agrupar_portal, limit=tamanho_pagina, offset=offset,
    )

    return {
        "total": total,
        "pagina": pagina,
        "tamanho_pagina": tamanho_pagina,
        "total_paginas": max(1, math.ceil(total / tamanho_pagina)),
        "itens": itens,
    }


@router.delete("", response_model=ApagarNoticiasOut)
def apagar_noticias(
    portal_id: Optional[list[int]] = Query(default=None, description="Se informado, apaga só desses portais. Senão, apaga todas."),
):
    caminhos = db.listar_arquivos_noticias(portal_ids=portal_id)
    total = db.apagar_noticias(portal_ids=portal_id)
    for caminho in caminhos:
        remover_arquivo(caminho)
    return {"apagadas": total}


@router.post("/{noticia_id}/resumir", response_model=NoticiaOut)
def gerar_resumo(noticia_id: int):
    """Gera ou regenera o resumo IA de uma notícia já coletada."""
    if not ollama_client.esta_habilitado():
        raise HTTPException(status_code=503, detail="Ollama desabilitado. Ative OLLAMA_ENABLED no .env.")

    noticia = db.get_noticia(noticia_id)
    if not noticia:
        raise HTTPException(status_code=404, detail="Notícia não encontrada.")
    if not noticia.get("conteudo"):
        raise HTTPException(status_code=422, detail="Notícia sem conteúdo para resumir.")

    resumo = ollama_client.resumir_noticia(
        noticia.get("titulo"), noticia["conteudo"], portal_nome=noticia.get("portal_nome"),
    )
    if not resumo:
        raise HTTPException(status_code=502, detail="Falha ao gerar resumo via Ollama.")

    db.update_noticia_resumo(noticia_id, resumo)
    noticia = db.get_noticia(noticia_id)
    midias = db.midias_por_noticias([noticia_id])
    entrada = midias.get(noticia_id, {"imagens": [], "videos": []})
    noticia["imagens_extra"] = [u for u in entrada["imagens"] if u != noticia.get("imagem_url")]
    noticia["videos"] = entrada["videos"]
    return noticia
