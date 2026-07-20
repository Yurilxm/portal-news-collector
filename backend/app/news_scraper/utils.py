"""Funções utilitárias: slugify e parsing de datas."""

from datetime import datetime, timedelta

import dateparser
from slugify import slugify as _slugify


def slugify(texto, max_len=80):
    return _slugify(texto or "sem-titulo")[:max_len] or "sem-titulo"


def parse_data(texto_data):
    """Tenta converter uma string de data (pt-BR ou ISO) em datetime. Retorna None se falhar."""
    if not texto_data:
        return None
    dt = dateparser.parse(
        texto_data,
        languages=["pt", "en"],
        settings={"RETURN_AS_TIMEZONE_AWARE": False},
    )
    return dt


def data_cutoff_horas(horas):
    """Data/hora de corte (em horas): notícias publicadas antes disso são ignoradas."""
    return datetime.now() - timedelta(hours=horas)


def cliques_para_horas(horas):
    """Estima quantos cliques em 'carregar mais' são necessários para cobrir
    a janela de horas configurada (heurística: portais publicam bastante
    conteúdo por dia, então é melhor pecar por excesso, com teto de tempo)."""
    dias_equivalentes = horas / 24
    return min(50, max(12, round(dias_equivalentes * 3)))
