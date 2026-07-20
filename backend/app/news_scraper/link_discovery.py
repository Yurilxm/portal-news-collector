"""Heurística para descobrir, numa página de listagem, o grupo de links
que corresponde às matérias (e derivar um seletor CSS reaproveitável)."""

import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

NOISE_PATH_PATTERNS = [
    r"/tag/", r"/tags/", r"/autor/", r"/author/", r"/categoria/", r"/category/",
    r"/busca", r"/search", r"/contato", r"/sobre", r"/about", r"/assine",
    r"/assinatura", r"/newsletter", r"/login", r"/cadastro", r"/anuncie",
    r"/publicidade", r"/politica-de-privacidade", r"/privacy", r"/termos",
    r"/rss", r"/feed", r"^mailto:", r"^tel:", r"^javascript:",
]
NOISE_RE = re.compile("|".join(NOISE_PATH_PATTERNS), re.IGNORECASE)

ARTICLE_URL_HINTS = re.compile(r"(/20\d{2}/|/20\d{2}-\d{2}(-\d{2})?/|-\d{4,}\.|\.html?$|/noticia|/materia|/news/)", re.IGNORECASE)

VALID_CLASS_RE = re.compile(r"^[A-Za-z0-9_-]+$")

CLASSES_INVISIVEIS = {
    "sr-only", "sr_only", "screen-reader-text", "screenreadertext",
    "visually-hidden", "visuallyhidden", "a11y-hidden", "u-sr-only",
}

MIN_GROUP_SIZE = 3
MIN_TEXT_LEN = 15


def _registrable_root(netloc):
    netloc = netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


def _same_domain(url_netloc, base_netloc):
    """Considera o mesmo domínio ou qualquer subdomínio dele (ex.: artigos de
    'esportes.r7.com' contam como do mesmo portal que 'www.r7.com')."""
    url_root = _registrable_root(url_netloc)
    base_root = _registrable_root(base_netloc)
    return url_root == base_root or url_root.endswith("." + base_root)


def _e_invisivel(a_tag):
    """Detecta links só para leitor de tela (ex.: classe 'sr-only'), que não
    devem virar a 'máscara' principal mesmo quando se repetem bastante."""
    classes = {c.lower() for c in (a_tag.get("class") or [])}
    if classes & CLASSES_INVISIVEIS:
        return True
    parent = a_tag.parent
    if parent:
        parent_classes = {c.lower() for c in (parent.get("class") or [])}
        if parent_classes & CLASSES_INVISIVEIS:
            return True
    return False


def _clean_classes(tag):
    if not tag:
        return ()
    classes = tag.get("class") or []
    return tuple(sorted(c for c in classes if VALID_CLASS_RE.match(c)))


def _signature(a_tag):
    parent = a_tag.parent
    parent_tag = parent.name if parent else None
    parent_classes = _clean_classes(parent)
    a_classes = _clean_classes(a_tag)
    return (parent_tag, parent_classes, a_tag.name, a_classes)


def _selector_from_signature(sig):
    parent_tag, parent_classes, a_tag, a_classes = sig
    parent_part = parent_tag or "*"
    if parent_classes:
        parent_part += "." + ".".join(parent_classes)
    a_part = a_tag
    if a_classes:
        a_part += "." + ".".join(a_classes)
    return f"{parent_part} > {a_part}" if parent_tag else a_part


def _candidate_links(html, base_url):
    """Retorna lista de (a_tag, href_absoluta, texto) para links válidos do mesmo domínio."""
    soup = BeautifulSoup(html, "lxml")
    base_netloc = urlparse(base_url).netloc
    candidatos = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or NOISE_RE.search(href) or _e_invisivel(a):
            continue
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)
        if parsed.scheme not in ("http", "https"):
            continue
        if not _same_domain(parsed.netloc, base_netloc):
            continue
        texto = a.get_text(strip=True)
        candidatos.append((a, absolute, texto))
    return soup, candidatos


def discover_article_links(html, base_url, min_group_size=MIN_GROUP_SIZE):
    """Detecta o grupo de links de matérias mais provável na listagem.

    Retorna (selector_css, [urls]) ou (None, []) se nada for encontrado com confiança.
    """
    soup, candidatos = _candidate_links(html, base_url)
    if not candidatos:
        return None, []

    grupos = {}
    for a, href, texto in candidatos:
        sig = _signature(a)
        grupos.setdefault(sig, []).append((href, texto))

    melhor_sig = None
    melhor_score = 0.0
    for sig, itens in grupos.items():
        urls_unicas = {href for href, _ in itens}
        if len(urls_unicas) < min_group_size:
            continue
        textos = [t for _, t in itens if t]
        if not textos:
            continue
        avg_len = sum(len(t) for t in textos) / len(textos)
        if avg_len < MIN_TEXT_LEN:
            continue
        hint_ratio = sum(1 for href, _ in itens if ARTICLE_URL_HINTS.search(href)) / len(itens)
        score = len(urls_unicas) * (1 + hint_ratio) * min(avg_len / MIN_TEXT_LEN, 3)
        if score > melhor_score:
            melhor_score = score
            melhor_sig = sig

    if melhor_sig is None:
        return None, []

    selector = _selector_from_signature(melhor_sig)
    urls = list(dict.fromkeys(href for href, _ in grupos[melhor_sig]))
    return selector, urls


def apply_selector(html, base_url, selector):
    """Aplica um seletor CSS já conhecido e devolve as URLs absolutas encontradas."""
    soup = BeautifulSoup(html, "lxml")
    base_netloc = urlparse(base_url).netloc
    urls = []
    try:
        elementos = soup.select(selector)
    except Exception:
        return []
    for el in elementos:
        href = el.get("href")
        if not href:
            continue
        absolute = urljoin(base_url, href.strip())
        parsed = urlparse(absolute)
        if parsed.scheme not in ("http", "https") or not _same_domain(parsed.netloc, base_netloc):
            continue
        urls.append(absolute)
    return list(dict.fromkeys(urls))
