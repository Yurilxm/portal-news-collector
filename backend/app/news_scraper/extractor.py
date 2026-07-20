"""Extração de conteúdo de matérias: motor genérico (trafilatura) + derivação
de seletores específicos por portal a partir de amostras."""

import json
import re
from urllib.parse import urljoin

import trafilatura
from bs4 import BeautifulSoup
from lxml import etree

from .link_discovery import _clean_classes  # reaproveita normalização de classes
from .utils import parse_data

WHITESPACE_RE = re.compile(r"\s+")
SITE_SUFFIX_RE = re.compile(r"\s*[\|\-–—]\s*[^|\-–—]{2,40}$")

TAGS_IGNORADAS = {"script", "style", "noscript", "head", "title", "meta", "link", "html"}

PLAYERS_VIDEO_RE = re.compile(
    r"(youtube(-nocookie)?\.com/embed|player\.vimeo\.com|dailymotion\.com/embed|"
    r"players\.brightcove\.net|globoplay\.globo\.com|cdn\.jwplayer\.com|"
    r"fast\.player\.liquidplatform\.com)",
    re.IGNORECASE,
)


def _norm(texto):
    return WHITESPACE_RE.sub(" ", texto or "").strip()


def _remover_sufixo_site(titulo, portal_nome):
    """Remove um sufixo tipo ' | Nome do Portal' do título, só quando o texto
    após o separador bate com o nome cadastrado do portal (evita cortar
    títulos que legitimamente têm um traço/pipe no meio da frase)."""
    if not titulo or not portal_nome:
        return titulo
    match = re.search(r"\s*[\|\-–—]\s*(.+)$", titulo)
    if match and match.group(1).strip().lower() == portal_nome.strip().lower():
        return titulo[:match.start()].strip()
    return titulo


def _imagem_meta_tags(html):
    """Fallback quando o trafilatura não acha imagem: lê og:image / twitter:image."""
    soup = BeautifulSoup(html, "lxml")
    for seletor in ('meta[property="og:image"]', 'meta[name="twitter:image"]', 'meta[property="og:image:url"]'):
        tag = soup.select_one(seletor)
        if tag and tag.get("content"):
            return tag["content"].strip()
    return None


def extract_generic(html, url, portal_nome=None):
    """Extração genérica via trafilatura. Retorna dict com titulo/corpo/data/autor/imagem."""
    resultado = trafilatura.extract(
        html, url=url, output_format="json", with_metadata=True,
        favor_precision=True,
    )
    if not resultado:
        return {"titulo": None, "corpo": None, "data": None, "autor": None, "imagem_url": _imagem_meta_tags(html)}
    dados = json.loads(resultado)
    return {
        "titulo": _remover_sufixo_site(dados.get("title"), portal_nome),
        "corpo": dados.get("text"),
        "data": dados.get("date"),
        "autor": dados.get("author"),
        "imagem_url": dados.get("image") or _imagem_meta_tags(html),
    }


def _imagens_do_corpo(html, url):
    """Usa a extração em XML do trafilatura (delimitada ao conteúdo do
    artigo) pra achar imagens embutidas no corpo, sem pegar propaganda/menu."""
    try:
        xml = trafilatura.extract(
            html, url=url, output_format="xml", include_images=True, favor_precision=True,
        )
        if not xml:
            return []
        arvore = etree.fromstring(xml.encode("utf-8"))
        return [urljoin(url, g.get("src")) for g in arvore.iter("graphic") if g.get("src")]
    except Exception:
        return []


VIDEO_OBJECT_RE = re.compile(r"schema\.org/VideoObject", re.IGNORECASE)


def _videos_microdata(soup, url):
    """Muitos portais marcam o player de vídeo com microdata schema.org
    (itemtype=VideoObject) pra SEO — isso fica no HTML puro mesmo quando o
    player em si é montado via JavaScript (que não conseguimos executar)."""
    videos = []
    for escopo in soup.find_all(attrs={"itemtype": VIDEO_OBJECT_RE}):
        meta = escopo.find("meta", attrs={"itemprop": "contentUrl"}) or escopo.find("meta", attrs={"itemprop": "embedUrl"})
        if meta and meta.get("content"):
            videos.append(urljoin(url, meta["content"].strip()))
    return videos


def _videos_json_ld(soup, url):
    """Mesma ideia da microdata, mas no formato JSON-LD (<script
    type="application/ld+json"> com "@type": "VideoObject")."""
    videos = []
    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            dados = json.loads(tag.string or "")
        except Exception:
            continue
        itens = dados if isinstance(dados, list) else [dados]
        for item in itens:
            if not isinstance(item, dict):
                continue
            tipo = item.get("@type")
            tipos = tipo if isinstance(tipo, list) else [tipo]
            if "VideoObject" not in tipos:
                continue
            for campo in ("contentUrl", "embedUrl"):
                if item.get(campo):
                    videos.append(urljoin(url, item[campo]))
    return videos


def _videos_da_pagina(html, url):
    soup = BeautifulSoup(html, "lxml")
    videos = []

    videos.extend(_videos_microdata(soup, url))
    videos.extend(_videos_json_ld(soup, url))

    for seletor in ('meta[property="og:video:secure_url"]', 'meta[property="og:video:url"]', 'meta[property="og:video"]'):
        tag = soup.select_one(seletor)
        if tag and tag.get("content"):
            videos.append(urljoin(url, tag["content"].strip()))

    for video_tag in soup.find_all("video"):
        if video_tag.get("src"):
            videos.append(urljoin(url, video_tag["src"]))
        for source in video_tag.find_all("source"):
            if source.get("src"):
                videos.append(urljoin(url, source["src"]))

    for iframe in soup.find_all("iframe", src=True):
        if PLAYERS_VIDEO_RE.search(iframe["src"]):
            videos.append(urljoin(url, iframe["src"]))

    return videos


def extrair_midias(html, url):
    """Tenta achar imagens e vídeos adicionais da matéria (além da imagem de
    capa). Best-effort: nunca levanta exceção, na pior das hipóteses devolve
    listas vazias."""
    try:
        imagens = _imagens_do_corpo(html, url)
    except Exception:
        imagens = []
    try:
        videos = _videos_da_pagina(html, url)
    except Exception:
        videos = []
    return {
        "imagens": list(dict.fromkeys(imagens)),
        "videos": list(dict.fromkeys(videos)),
    }


def _selector_de(tag):
    classes = _clean_classes(tag)
    if classes:
        return f"{tag.name}.{'.'.join(classes)}"
    return tag.name


def _find_selector_for_text(soup, alvo_texto, max_profundidade=4):
    """Procura o elemento cujo texto bate com alvo_texto (exato, ou o título sem
    o sufixo do site, ex.: ' | Portal X') e devolve um seletor CSS para ele."""
    alvo = _norm(alvo_texto)
    if not alvo:
        return None
    alvo_sem_sufixo = _norm(SITE_SUFFIX_RE.sub("", alvo))
    alternativas = {alvo}
    if alvo_sem_sufixo and len(alvo_sem_sufixo) >= 8:
        alternativas.add(alvo_sem_sufixo)

    raiz = soup.body or soup
    candidatos = []
    for tag in raiz.find_all(True):
        if tag.name in TAGS_IGNORADAS:
            continue
        descendentes = tag.find_all(True)
        if len(descendentes) > max_profundidade:
            continue
        if _norm(tag.get_text()) in alternativas:
            candidatos.append((len(descendentes), tag))
    if not candidatos:
        return None
    # prefere o elemento mais específico (menos descendentes = mais próximo do texto)
    candidatos.sort(key=lambda par: par[0])
    return _selector_de(candidatos[0][1])


def _find_date_selector(soup, data_referencia, max_profundidade=2, max_texto=60):
    """Procura um elemento pequeno cujo texto, ao ser parseado como data, bate
    com a data de referência (extraída pelo trafilatura). Datas quase sempre
    aparecem formatadas de um jeito diferente do valor ISO de referência, então
    aqui a comparação é feita pelo valor da data (ano/mês/dia), não pelo texto."""
    ref_dt = parse_data(data_referencia)
    if not ref_dt:
        return None
    raiz = soup.body or soup

    tags_time = raiz.find_all("time")
    outras_tags = [t for t in raiz.find_all(True) if t.name not in TAGS_IGNORADAS and t.name != "time"]

    for grupo in (tags_time, outras_tags):
        for tag in grupo:
            if len(tag.find_all(True)) > max_profundidade:
                continue
            texto = _norm(tag.get("datetime") or tag.get_text())
            if not texto or len(texto) > max_texto or not any(c.isdigit() for c in texto):
                continue
            candidato_dt = parse_data(texto)
            if candidato_dt and candidato_dt.date() == ref_dt.date():
                return _selector_de(tag)
    return None


def derive_field_selectors(paginas_html, valores_referencia):
    """Dado um conjunto de páginas (html) e os valores de referência extraídos
    pelo trafilatura para cada uma, tenta achar um seletor comum para cada campo.

    valores_referencia: lista de dicts {titulo, data, autor} na mesma ordem de paginas_html.
    Retorna dict {campo: seletor} apenas para campos com maioria de acerto (>=60%).
    """
    campos = ["titulo", "data", "autor"]
    candidatos = {campo: [] for campo in campos}

    for html, ref in zip(paginas_html, valores_referencia):
        soup = BeautifulSoup(html, "lxml")
        for campo in campos:
            valor = ref.get(campo)
            if not valor:
                candidatos[campo].append(None)
                continue
            if campo == "data":
                candidatos[campo].append(_find_date_selector(soup, valor))
            else:
                candidatos[campo].append(_find_selector_for_text(soup, valor))

    selecionados = {}
    total = len(paginas_html) or 1
    for campo in campos:
        contagem = {}
        for sel in candidatos[campo]:
            if sel:
                contagem[sel] = contagem.get(sel, 0) + 1
        if not contagem:
            continue
        melhor_sel, melhor_count = max(contagem.items(), key=lambda kv: kv[1])
        if melhor_count / total >= 0.6:
            selecionados[campo] = melhor_sel
    return selecionados


def extract_with_mask(html, url, mask, portal_nome=None):
    """Extrai campos usando os seletores da máscara quando disponíveis,
    caindo para o extrator genérico (trafilatura) nos demais campos."""
    generico = extract_generic(html, url, portal_nome=portal_nome)
    resultado = dict(generico)

    soup = None
    seletor_por_campo = {
        "titulo": mask.get("title_selector") if mask else None,
        "data": mask.get("date_selector") if mask else None,
        "autor": mask.get("author_selector") if mask else None,
    }
    if any(seletor_por_campo.values()):
        soup = BeautifulSoup(html, "lxml")

    for campo, seletor in seletor_por_campo.items():
        if not seletor:
            continue
        try:
            el = soup.select_one(seletor)
        except Exception:
            el = None
        if el:
            texto = _norm((campo == "data" and el.get("datetime")) or el.get_text())
            if texto:
                resultado[campo] = texto

    return resultado
