"""Orquestra a coleta de notícias de um portal: links -> filtro por data -> extração -> salvar."""

import time

from ..config import DELAY_ENTRE_REQUISICOES
from . import db
from .extractor import extract_with_mask, extrair_midias
from .fetcher import fetch_html
from .mask import obter_links_portal
from .ollama_client import resumir_noticia, esta_habilitado
from .storage import salvar_noticia_md
from .utils import data_cutoff_horas, parse_data


def coletar_portal(portal, log=None, horas=None, progresso=None, cancelado=None, pular_redeteccao=False):
    """Coleta notícias novas de um portal. `log` reporta mensagens de
    progresso, `progresso(atual, total)` reporta o andamento numérico,
    `cancelado()` é checado a cada notícia e interrompe a coleta se disser
    True. `horas`, se informado, sobrepõe a janela retroativa configurada no
    portal só para esta execução. `pular_redeteccao=True` usa só a máscara já
    salva, sem tentar redetectar mesmo se achar poucos links. Retorna um
    resumo (dict)."""
    log = log or (lambda msg: None)
    progresso = progresso or (lambda atual, total: None)
    cancelado = cancelado or (lambda: False)
    resumo = {"novas": 0, "ignoradas_data": 0, "duplicadas": 0, "erros": 0, "total_links": 0}
    horas_efetivas = horas if horas is not None else portal["dias_retroativos"] * 24

    mask = db.get_mask(portal["id"])
    try:
        urls, mask = obter_links_portal(
            portal, mask, log=log, horas=horas_efetivas, cancelado=cancelado,
            pular_redeteccao=pular_redeteccao,
        )
    except Exception as exc:
        log(f"Falha ao obter links da listagem: {exc}")
        resumo["erros"] += 1
        return resumo

    resumo["total_links"] = len(urls)
    cutoff = data_cutoff_horas(horas_efetivas)

    progresso(0, len(urls))
    for idx, url in enumerate(urls, start=1):
        if cancelado():
            log("Coleta cancelada pelo usuário.")
            break

        if db.noticia_existe(url):
            resumo["duplicadas"] += 1
            progresso(idx, len(urls))
            continue

        try:
            html = fetch_html(url)
        except Exception as exc:
            log(f"Erro ao baixar {url}: {exc}")
            resumo["erros"] += 1
            progresso(idx, len(urls))
            continue

        try:
            dados = extract_with_mask(html, url, mask, portal_nome=portal["nome"])
        except Exception as exc:
            log(f"Erro ao extrair {url}: {exc}")
            resumo["erros"] += 1
            progresso(idx, len(urls))
            continue

        data_dt = parse_data(dados.get("data"))
        data_desconhecida = data_dt is None

        if data_dt is not None and data_dt < cutoff:
            resumo["ignoradas_data"] += 1
            progresso(idx, len(urls))
            continue

        titulo = dados.get("titulo") or url
        corpo = dados.get("corpo")

        resumo_ia = None
        if esta_habilitado() and corpo:
            resumo_ia = resumir_noticia(titulo, corpo, portal_nome=portal["nome"])
            if resumo_ia:
                log(f"Resumo IA: {resumo_ia[:80]}{'...' if len(resumo_ia) > 80 else ''}")

        arquivo_path = salvar_noticia_md(
            portal_nome=portal["nome"],
            titulo=titulo,
            url=url,
            data_publicacao=data_dt,
            autor=dados.get("autor"),
            conteudo=corpo,
            resumo=resumo_ia,
        )

        noticia_id = db.add_noticia(
            portal_id=portal["id"],
            url=url,
            titulo=titulo,
            data_publicacao=data_dt.isoformat() if data_dt else None,
            data_desconhecida=data_desconhecida,
            autor=dados.get("autor"),
            conteudo=corpo,
            imagem_url=dados.get("imagem_url"),
            arquivo_path=arquivo_path,
            resumo=resumo_ia,
        )
        if noticia_id:
            midias = extrair_midias(html, url)
            db.add_midias(noticia_id, imagens=midias["imagens"], videos=midias["videos"])
        resumo["novas"] += 1
        log(titulo)
        progresso(idx, len(urls))
        time.sleep(DELAY_ENTRE_REQUISICOES)

    return resumo


def coletar_varios(portal_ids=None, horas=None, log=None, progresso=None, cancelado=None,
                    pular_redeteccao=False):
    """Coleta vários portais de uma vez. Se `portal_ids` for informado, roda só
    neles (independente de estarem ativos); senão, roda em todos os ativos.
    `horas`, se informado, sobrepõe a janela retroativa de cada portal."""
    log = log or (lambda msg: None)
    progresso = progresso or (lambda atual, total: None)
    cancelado = cancelado or (lambda: False)

    if portal_ids:
        portais = [db.get_portal(pid) for pid in portal_ids]
        portais = [p for p in portais if p]
    else:
        portais = db.list_portais(apenas_ativos=True)

    resultados = {}
    progresso(0, len(portais))
    for idx, portal in enumerate(portais, start=1):
        if cancelado():
            log("Coleta em lote cancelada pelo usuário.")
            break
        log(f"--- {portal['nome']} ---")
        resultados[portal["nome"]] = coletar_portal(
            portal, log=log, horas=horas, cancelado=cancelado, pular_redeteccao=pular_redeteccao,
        )
        progresso(idx, len(portais))
    return resultados
