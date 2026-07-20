"""Gravação das notícias coletadas em disco (Markdown com front-matter)."""

from pathlib import Path

from ..config import DATA_DIR
from .utils import slugify


def _yaml_escapar(valor):
    if valor is None:
        return '""'
    texto = str(valor).replace('"', '\\"')
    return f'"{texto}"'


def salvar_noticia_md(portal_nome, titulo, url, data_publicacao, autor, conteudo, resumo=None):
    portal_slug = slugify(portal_nome)
    data_str = data_publicacao.strftime("%Y-%m-%d") if data_publicacao else "sem-data"
    pasta = DATA_DIR / portal_slug / data_str
    pasta.mkdir(parents=True, exist_ok=True)

    arquivo = pasta / f"{slugify(titulo)}.md"
    contador = 1
    while arquivo.exists():
        contador += 1
        arquivo = pasta / f"{slugify(titulo)}-{contador}.md"

    front_matter = (
        "---\n"
        f"titulo: {_yaml_escapar(titulo)}\n"
        f"url: {_yaml_escapar(url)}\n"
        f"portal: {_yaml_escapar(portal_nome)}\n"
        f"data_publicacao: {_yaml_escapar(data_str)}\n"
        f"autor: {_yaml_escapar(autor)}\n"
    )
    if resumo:
        front_matter += f"resumo: {_yaml_escapar(resumo)}\n"
    front_matter += "---\n\n"
    arquivo.write_text(front_matter + (conteudo or ""), encoding="utf-8")
    return str(arquivo)


def remover_arquivo(caminho):
    """Remove o .md de uma notícia do disco (silencioso se já não existir)."""
    if not caminho:
        return
    try:
        Path(caminho).unlink(missing_ok=True)
    except Exception:
        pass
