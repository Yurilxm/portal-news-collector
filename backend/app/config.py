"""Caminhos centralizados do backend (evita depender de contagem de parents)."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "scraper.db"
DATA_DIR = BASE_DIR / "data"
