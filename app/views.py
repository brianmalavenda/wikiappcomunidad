"""Páginas HTML."""
from flask import Blueprint, abort, render_template, request

from . import repo

bp = Blueprint("views", __name__)


@bp.get("/")
def home():
    return render_template("home.html", items=repo.topics())


@bp.get("/t/<slug>/")
def topic(slug):
    t = repo.topic(slug) or abort(404)
    if t["tipo"] == "noticias":
        tag = request.args.get("tag", "")
        notes = repo.notes_of(slug, by_date=True)
        tags = sorted({x for n in notes for x in n["tags"]})
        if tag:
            notes = [n for n in notes if tag in n["tags"]]
        return render_template("feed.html", t=t, notes=notes, tags=tags, tag=tag, current_topic=slug)
    notes = repo.notes_of(slug)
    if not notes:
        return render_template("note.html", t=t, n=None, tree=[], current_topic=slug)
    first = next((n for n in notes if n["slug"] == "00-indice"), notes[0])
    return _note_page(t, first["slug"], home=True)


@bp.get("/t/<slug>/<note_slug>")
def note(slug, note_slug):
    t = repo.topic(slug) or abort(404)
    return _note_page(t, note_slug)


def _note_page(t, note_slug, home=False):
    n = repo.note(t["slug"], note_slug) or abort(404)
    prev, nxt = repo.prev_next(t["slug"], n["ord"])
    return render_template("note.html", t=t, n=n, toc=repo.headings(n["id"]), backlinks=repo.backlinks(n["id"]),
                           prev=prev, next=nxt, tree=repo.tree(t["slug"]), current_topic=t["slug"])


@bp.get("/buscar")
def buscar():
    q, tema = request.args.get("q", "").strip(), request.args.get("tema") or None
    return render_template("search.html", q=q, tema=tema, results=repo.search(q, tema) if q else [], current_topic=tema)
