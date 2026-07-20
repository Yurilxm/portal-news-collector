"""Camada de HTTP: sessão com headers, timeout e retry simples."""

import time

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

_session = None


def get_session():
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"})
    return _session


def fetch_html(url, timeout=15, tentativas=2, delay=1.0):
    """Baixa uma URL e devolve o HTML (str) ou None em caso de falha."""
    session = get_session()
    ultimo_erro = None
    for tentativa in range(tentativas):
        try:
            resp = session.get(url, timeout=timeout)
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or resp.encoding
            return resp.text
        except requests.RequestException as exc:
            ultimo_erro = exc
            time.sleep(delay)
    if ultimo_erro:
        raise ultimo_erro
    return None


def fetch_listing_html(url, usar_navegador=True, max_cliques=15, log=None, cancelado=None):
    """Busca o HTML de uma página de listagem. Quando possível, usa um
    navegador headless clicando em 'carregar mais' para cobrir mais notícias
    do que o primeiro lote estático. Se o navegador falhar por qualquer
    motivo (não instalado, timeout, bloqueio), cai para o fetch HTTP simples."""
    log = log or (lambda msg: None)
    if usar_navegador:
        try:
            from .browser import render_listing_html
            return render_listing_html(url, max_cliques=max_cliques, cancelado=cancelado)
        except Exception as exc:
            log(f"Navegador headless indisponível ({exc}); usando fetch HTTP simples.")
    return fetch_html(url)
