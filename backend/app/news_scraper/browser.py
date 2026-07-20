"""Renderização da listagem via navegador headless (Playwright), clicando em
botões de 'carregar mais' para cobrir mais do que o primeiro lote estático."""

import re
import time

from playwright.sync_api import sync_playwright

from .fetcher import USER_AGENT

LOAD_MORE_TEXT_RE = re.compile(
    r"carregar mais|ver mais|mostrar mais|not[íi]cias mais antigas|"
    r"pr[óo]xima p[áa]gina|load more|show more|more articles",
    re.IGNORECASE,
)

MAX_CLIQUES_PADRAO = 15
TEMPO_LIMITE_PADRAO_S = 120
CLIQUES_SEM_NOVIDADE_LIMITE = 2


def _botao_carregar_mais(page):
    loc = page.locator("button, a, [role='button']").filter(has_text=LOAD_MORE_TEXT_RE)
    try:
        if loc.count() == 0:
            return None
    except Exception:
        return None
    primeiro = loc.first
    try:
        if not primeiro.is_visible():
            return None
    except Exception:
        return None
    return primeiro


def render_listing_html(url, max_cliques=MAX_CLIQUES_PADRAO, timeout=20000,
                         tempo_limite_s=TEMPO_LIMITE_PADRAO_S, cancelado=None):
    """Abre a listagem num Chromium headless e clica em 'carregar mais'
    repetidamente (até estabilizar, atingir o limite de cliques ou o teto de
    tempo). Retorna o HTML final. `cancelado()`, se informado, é checado
    entre cada clique (essa etapa costuma ser a mais demorada da coleta)."""
    cancelado = cancelado or (lambda: False)
    inicio = time.monotonic()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(user_agent=USER_AGENT)
            # 'domcontentloaded' é usado em vez de 'networkidle' pois sites com
            # muitos anúncios/trackers às vezes nunca ficam "idle" dentro do
            # timeout, o que abortaria a carga inteira sem tentar nenhum clique.
            page.goto(url, timeout=timeout, wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            try:
                page.wait_for_load_state("networkidle", timeout=8000)
            except Exception:
                pass

            cliques_sem_novidade = 0
            for _ in range(max_cliques):
                if cancelado() or time.monotonic() - inicio > tempo_limite_s:
                    break
                botao = _botao_carregar_mais(page)
                if not botao:
                    break
                tamanho_antes = len(page.content())
                try:
                    botao.click(timeout=3000)
                except Exception:
                    break
                page.wait_for_timeout(1200)
                try:
                    page.wait_for_load_state("networkidle", timeout=5000)
                except Exception:
                    pass
                tamanho_depois = len(page.content())
                if tamanho_depois <= tamanho_antes:
                    cliques_sem_novidade += 1
                    if cliques_sem_novidade >= CLIQUES_SEM_NOVIDADE_LIMITE:
                        break
                else:
                    cliques_sem_novidade = 0

            return page.content()
        finally:
            browser.close()
