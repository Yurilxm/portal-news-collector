"""Cliente HTTP para a API do Ollama (resumo de notícias)."""

import logging

import requests

from ..config import (
    OLLAMA_BASE_URL,
    OLLAMA_ENABLED,
    OLLAMA_MAX_CONTENT_CHARS,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT,
)

logger = logging.getLogger(__name__)

PROMPT_RESUMO = """Você é um jornalista profissional. Resuma a notícia abaixo em 2 a 3 frases objetivas em português do Brasil.
Inclua apenas fatos presentes no texto. Não invente informações nem opine.

Título: {titulo}
Portal: {portal}
Conteúdo:
{conteudo}

Resumo:"""


def esta_habilitado():
    return OLLAMA_ENABLED


def verificar_status():
    """Verifica conectividade e se o modelo configurado está disponível."""
    info = {
        "habilitado": OLLAMA_ENABLED,
        "base_url": OLLAMA_BASE_URL,
        "modelo_configurado": OLLAMA_MODEL,
        "online": False,
        "versao": None,
        "modelo_disponivel": False,
        "modelos_instalados": [],
        "erro": None,
    }
    if not OLLAMA_ENABLED:
        return info

    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/version", timeout=10)
        resp.raise_for_status()
        info["online"] = True
        info["versao"] = resp.json().get("version")

        tags = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=10)
        tags.raise_for_status()
        nomes = [m["name"] for m in tags.json().get("models", [])]
        info["modelos_instalados"] = nomes
        info["modelo_disponivel"] = any(
            n == OLLAMA_MODEL or n.split(":")[0] == OLLAMA_MODEL.split(":")[0]
            for n in nomes
        )
    except requests.RequestException as exc:
        info["erro"] = str(exc)

    return info


def _gerar(prompt, system=None):
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3, "num_predict": 256},
    }
    if system:
        payload["system"] = system

    resp = requests.post(
        f"{OLLAMA_BASE_URL}/api/generate",
        json=payload,
        timeout=OLLAMA_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json().get("response", "").strip()


def resumir_noticia(titulo, conteudo, portal_nome=None):
    """Gera resumo da notícia via Ollama. Retorna None se desabilitado ou sem conteúdo."""
    if not OLLAMA_ENABLED or not conteudo or not conteudo.strip():
        return None

    texto = conteudo.strip()
    if len(texto) > OLLAMA_MAX_CONTENT_CHARS:
        texto = texto[:OLLAMA_MAX_CONTENT_CHARS] + "..."

    prompt = PROMPT_RESUMO.format(
        titulo=titulo or "Sem título",
        portal=portal_nome or "Desconhecido",
        conteudo=texto,
    )

    try:
        resumo = _gerar(prompt)
        return resumo or None
    except requests.RequestException as exc:
        logger.warning("Falha ao resumir notícia via Ollama: %s", exc)
        return None
