"""Endpoints de status e diagnóstico do Ollama."""

from fastapi import APIRouter

from ..news_scraper import ollama_client
from ..schemas import OllamaStatusOut

router = APIRouter()


@router.get("/status", response_model=OllamaStatusOut)
def status_ollama():
    return ollama_client.verificar_status()
