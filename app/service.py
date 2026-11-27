"""Orquesta sincronización + reindexado y la sincronización periódica."""
import logging
import threading
import time

from .indexer import build_index
from .sync import sync_vault

log = logging.getLogger(__name__)
_lock = threading.Lock()
state = {"commit": None, "indexed_at": None, "error": None, "topics": 0, "notes": 0}


def refresh(cfg):
    with _lock:
        state["error"] = None
        try:
            state["commit"] = sync_vault(cfg)
        except Exception as e:  # seguimos con lo que haya en disco
            log.error("Sincronización fallida: %s", e)
            state["error"] = str(e)
        try:
            state.update(build_index(cfg))
            state["indexed_at"] = int(time.time())
        except Exception as e:
            log.exception("Indexado fallido")
            state["error"] = str(e)
    return dict(state)


def start_periodic(cfg):
    minutes = cfg["SYNC_INTERVAL_MIN"]
    if minutes <= 0 or not cfg["VAULT_REPO_URL"]:
        return

    def loop():
        while True:
            time.sleep(minutes * 60)
            refresh(cfg)

    threading.Thread(target=loop, daemon=True, name="vault-sync").start()
