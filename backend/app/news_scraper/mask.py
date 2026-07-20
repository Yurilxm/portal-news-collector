"""Detecção e aplicação da 'máscara' de extração de um portal."""

from . import db
from .extractor import derive_field_selectors, extract_generic
from .fetcher import fetch_html, fetch_listing_html
from .link_discovery import apply_selector, discover_article_links
from .utils import cliques_para_horas

AMOSTRAS_PARA_DETECCAO = 5


def detectar_mascara(portal, log=None, progresso=None, cancelado=None):
    """Roda a detecção heurística completa para um portal e salva o resultado.

    Retorna dict com o resumo da detecção (selector, urls de amostra, campos
    derivados e uma prévia dos títulos) para exibição na UI.
    """
    log = log or (lambda msg: None)
    progresso = progresso or (lambda atual, total: None)
    cancelado = cancelado or (lambda: False)
    max_cliques = cliques_para_horas(portal["dias_retroativos"] * 24)
    html_listagem = fetch_listing_html(portal["url_listagem"], max_cliques=max_cliques, log=log, cancelado=cancelado)
    link_selector, urls = discover_article_links(html_listagem, portal["url_listagem"])

    if not link_selector or not urls:
        raise ValueError(
            "Não foi possível identificar um padrão de links de matérias nesta listagem."
        )

    amostra_urls = urls[:AMOSTRAS_PARA_DETECCAO]
    paginas_html = []
    referencias = []
    previa = []
    progresso(0, len(amostra_urls))
    for idx, url in enumerate(amostra_urls, start=1):
        if cancelado():
            log("Detecção cancelada pelo usuário.")
            break
        try:
            html = fetch_html(url)
        except Exception:
            progresso(idx, len(amostra_urls))
            continue
        if not html:
            progresso(idx, len(amostra_urls))
            continue
        dados = extract_generic(html, url, portal_nome=portal["nome"])
        paginas_html.append(html)
        referencias.append(dados)
        previa.append({"url": url, "titulo": dados.get("titulo"), "data": dados.get("data")})
        progresso(idx, len(amostra_urls))

    if not paginas_html:
        raise ValueError("Encontrei links de matérias, mas não consegui baixar nenhuma amostra.")

    campos = derive_field_selectors(paginas_html, referencias)

    db.save_mask(
        portal_id=portal["id"],
        link_selector=link_selector,
        title_selector=campos.get("titulo"),
        date_selector=campos.get("data"),
        author_selector=campos.get("autor"),
        body_selector=None,
        confianca={"amostras": len(paginas_html), "total_links_listagem": len(urls)},
    )

    return {
        "link_selector": link_selector,
        "total_links_listagem": len(urls),
        "campos_detectados": campos,
        "previa": previa,
    }


def obter_links_portal(portal, mask, min_links=3, log=None, horas=None, cancelado=None,
                        pular_redeteccao=False):
    """Aplica a máscara salva para achar links na listagem. Se retornar poucos
    links, redetecta automaticamente (self-healing) e devolve os novos links —
    a menos que `pular_redeteccao=True`, que força usar só a máscara já salva
    (mesmo que ela volte poucos/nenhum link), sem gastar tempo reanalisando."""
    log = log or (lambda msg: None)
    horas_efetivas = horas if horas is not None else portal["dias_retroativos"] * 24
    max_cliques = cliques_para_horas(horas_efetivas)
    html_listagem = fetch_listing_html(portal["url_listagem"], max_cliques=max_cliques, log=log, cancelado=cancelado)

    if mask and mask.get("link_selector"):
        urls = apply_selector(html_listagem, portal["url_listagem"], mask["link_selector"])
        if len(urls) >= min_links or pular_redeteccao:
            return urls, mask

    if pular_redeteccao:
        raise ValueError(
            "Nenhum padrão detectado ainda para este portal. Detecte o padrão "
            "antes de buscar, ou desmarque a opção de usar só o padrão já detectado."
        )

    detectar_mascara(portal, log=log, cancelado=cancelado)
    nova_mask = db.get_mask(portal["id"])
    urls = apply_selector(html_listagem, portal["url_listagem"], nova_mask["link_selector"])
    return urls, nova_mask


def detectar_varios(portal_ids=None, log=None, progresso=None, cancelado=None):
    """Detecta o padrão de vários portais de uma vez. Se `portal_ids` for
    informado, roda só neles; senão, roda em todos os ativos. Uma falha num
    portal não interrompe os demais."""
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
            log("Detecção em lote cancelada pelo usuário.")
            break
        log(f"--- {portal['nome']} ---")
        try:
            resumo = detectar_mascara(portal, log=log, cancelado=cancelado)
            resultados[portal["nome"]] = {"status": "ok", **resumo}
        except Exception as exc:
            log(f"Falha em {portal['nome']}: {exc}")
            resultados[portal["nome"]] = {"status": "erro", "erro": str(exc)}
        progresso(idx, len(portais))
    return resultados
