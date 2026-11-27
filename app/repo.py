"""Consultas de solo lectura sobre el índice SQLite."""
import html
import json
import re
import sqlite3

from flask import current_app, g
from markupsafe import Markup


def db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DB_PATH"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_exc=None):
    d = g.pop("db", None)
    if d:
        d.close()


def _note(r):
    if r is None:
        return None
    d = dict(r)
    d["tags"] = json.loads(d.get("tags") or "[]")
    return d


def topics():
    return [dict(r) for r in db().execute("SELECT * FROM topics ORDER BY orden, titulo")]


def topic(slug):
    r = db().execute("SELECT * FROM topics WHERE slug=?", (slug,)).fetchone()
    return dict(r) if r else None


def notes_of(slug, by_date=False):
    order = "CASE WHEN fecha='' THEN 1 ELSE 0 END, fecha DESC, ord" if by_date else "ord"
    return [_note(r) for r in db().execute(
        f"SELECT id,topic,slug,name,folder,title,fecha,autor,fuente,url,tags,excerpt FROM notes WHERE topic=? ORDER BY {order}", (slug,))]


def note(topic_slug, slug):
    return _note(db().execute("SELECT * FROM notes WHERE topic=? AND slug=?", (topic_slug, slug)).fetchone())


def headings(note_id):
    return [dict(r) for r in db().execute("SELECT level,text,anchor FROM headings WHERE note_id=? ORDER BY pos", (note_id,))]


def backlinks(note_id):
    return [dict(r) for r in db().execute(
        "SELECT DISTINCT n.topic,n.slug,n.title FROM links l JOIN notes n ON n.id=l.src WHERE l.dst=? AND l.src!=? ORDER BY n.topic,n.ord",
        (note_id, note_id))]


def prev_next(topic_slug, ord_):
    q = "SELECT topic,slug,title FROM notes WHERE topic=? AND ord{}? ORDER BY ord {} LIMIT 1"
    p = db().execute(q.format("<", "DESC"), (topic_slug, ord_)).fetchone()
    n = db().execute(q.format(">", "ASC"), (topic_slug, ord_)).fetchone()
    return (dict(p) if p else None), (dict(n) if n else None)


def search(q, topic_slug=None, limit=30):
    tokens = re.findall(r"\w+", q or "")
    if not tokens:
        return []
    match = " ".join(f'"{t}"*' for t in tokens)
    sql = ("SELECT n.topic,n.slug,n.title,t.titulo AS topic_title, snippet(fts,1,char(2),char(3),'…',18) AS snip "
           "FROM fts JOIN notes n ON n.id=fts.note_id JOIN topics t ON t.slug=n.topic WHERE fts MATCH ?")
    args = [match]
    if topic_slug:
        sql += " AND n.topic=?"
        args.append(topic_slug)
    rows = db().execute(sql + " ORDER BY rank LIMIT ?", (*args, limit)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["snip"] = Markup(html.escape(d["snip"]).replace("\x02", "<mark>").replace("\x03", "</mark>"))
        out.append(d)
    return out


def tree(slug):
    """Notas del tema agrupadas por subcarpeta, en orden."""
    groups = {}
    for n in notes_of(slug):
        groups.setdefault(n["folder"], []).append(n)
    return list(groups.items())
