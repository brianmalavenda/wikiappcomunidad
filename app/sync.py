"""Sincroniza el vault desde GitHub con git (clone la primera vez, luego fetch + reset)."""
import logging
import os
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)


def _git(args, cwd=None, token=""):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=300, env=env)
    if r.returncode:
        msg = (r.stderr or r.stdout).strip()[-500:]
        if token:
            msg = msg.replace(token, "***")
        raise RuntimeError(f"git {args[0]} falló: {msg}")
    return r.stdout.strip()


def sync_vault(cfg):
    """Devuelve el hash corto del commit, o None si se usa una carpeta local."""
    url = cfg["VAULT_REPO_URL"]
    if not url:
        return None
    token = cfg.get("GITHUB_TOKEN", "")
    branch = cfg["VAULT_BRANCH"]
    auth = url.replace("https://", f"https://x-access-token:{token}@", 1) if token and url.startswith("https://") else url
    path = Path(cfg["VAULT_PATH"])
    if not (path / ".git").exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        _git(["clone", "--depth", "1", "--branch", branch, auth, str(path)], token=token)
    else:
        _git(["remote", "set-url", "origin", auth], cwd=path, token=token)
        _git(["fetch", "--depth", "1", "origin", branch], cwd=path, token=token)
        _git(["reset", "--hard", "FETCH_HEAD"], cwd=path, token=token)
    if token:  # no dejar el token guardado en .git/config
        _git(["remote", "set-url", "origin", url], cwd=path, token=token)
    return _git(["rev-parse", "--short", "HEAD"], cwd=path)
