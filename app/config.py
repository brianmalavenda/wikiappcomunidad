"""Configuración por variables de entorno."""
import os
from pathlib import Path


def _e(key, default=""):
    return os.environ.get(key, default)


class Config:
    # --- Vault de Obsidian ---
    VAULT_REPO_URL = _e("VAULT_REPO_URL")            # https://github.com/usuario/repo.git (vacío = carpeta local)
    VAULT_BRANCH = _e("VAULT_BRANCH", "master")
    DATA_DIR = _e("DATA_DIR", "./data")
    VAULT_PATH = _e("VAULT_PATH", "")                # por defecto: DATA_DIR/vault
    TOPICS_FILE = _e("TOPICS_FILE")                  # por defecto: <vault>/.wiki/topics.yaml
    GITHUB_TOKEN = _e("GITHUB_TOKEN")                # solo para repos privados
    # --- Sincronización ---
    SYNC_INTERVAL_MIN = int(_e("SYNC_INTERVAL_MIN", "15"))   # 0 = sin sincronización periódica
    WEBHOOK_SECRET = _e("WEBHOOK_SECRET")            # vacío = POST /api/sync deshabilitado
    # --- Sitio ---
    SITE_TITLE = _e("SITE_TITLE", "Wiki")
    SITE_TAGLINE = _e("SITE_TAGLINE", "Guías, teoría y notas organizadas por tema.")
    BEHIND_PROXY = _e("BEHIND_PROXY", "0") == "1"


def finalize(cfg):
    """Completa valores derivados."""
    data = Path(cfg["DATA_DIR"])
    cfg["DATA_DIR"] = str(data)
    if not cfg.get("VAULT_PATH"):
        cfg["VAULT_PATH"] = str(data / "vault")
    cfg["DB_PATH"] = str(data / "index.sqlite")
