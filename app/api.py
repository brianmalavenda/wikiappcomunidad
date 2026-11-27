"""API REST de solo lectura (más POST /api/sync protegido para el webhook de GitHub)."""
import hashlib
import hmac
import threading

from flask import Blueprint, abort, current_app, jsonify, request

from . import repo, service

bp = Blueprint("api", __name__, url_prefix="/api")


def _brief(n):
    return {k: n[k] for k in ("slug", "title", "folder", "fecha", "autor", "fuente", "url", "tags", "excerpt")}


@bp.get("/topics")
def topics():
    return jsonify(repo.topics())


@bp.get("/topics/<slug>")
def topic(slug):
    t = repo.topic(slug) or abort(404)
    return jsonify({**t, "notes": [_brief(n) for n in repo.notes_of(slug, by_date=t["tipo"] == "noticias")]})


@bp.get("/topics/<slug>/notes/<note_slug>")
def note(slug, note_slug):
    n = repo.note(slug, note_slug) or abort(404)
    prev, nxt = repo.prev_next(slug, n["ord"])
    return jsonify({"topic": slug, "slug": n["slug"], "title": n["title"], "path": n["path"], "tags": n["tags"],
                    "fecha": n["fecha"], "autor": n["autor"], "fuente": n["fuente"], "url": n["url"], "html": n["html"],
                    "toc": repo.headings(n["id"]), "backlinks": repo.backlinks(n["id"]), "prev": prev, "next": nxt})


@bp.get("/topics/<slug>/feed")
def feed(slug):
    repo.topic(slug) or abort(404)
    tag = request.args.get("tag")
    items = [_brief(n) for n in repo.notes_of(slug, by_date=True) if not tag or tag in n["tags"]]
    return jsonify(items)


@bp.get("/search")
def search():
    res = repo.search(request.args.get("q", ""), request.args.get("topic"))
    return jsonify([{**r, "snip": str(r["snip"])} for r in res])


def _authorized():
    secret = current_app.config["WEBHOOK_SECRET"]
    if not secret:
        return False
    sig = request.headers.get("X-Hub-Signature-256", "")
    if sig:
        exp = "sha256=" + hmac.new(secret.encode(), request.get_data(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, exp)
    return hmac.compare_digest(request.headers.get("Authorization", ""), f"Bearer {secret}")


@bp.post("/sync")
def sync():
    if not _authorized():
        abort(403)
    cfg = current_app.config
    threading.Thread(target=service.refresh, args=(dict(cfg),), daemon=True).start()
    return jsonify({"status": "sincronización iniciada"}), 202
