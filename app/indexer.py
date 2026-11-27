"""Lee las carpetas de cada tema del vault y construye el índice SQLite (derivado y regenerable)."""
import json
import logging
import os
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path

import yaml

from .markdown import render, slug

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE topics(slug TEXT PRIMARY KEY, titulo TEXT, descripcion TEXT, carpeta TEXT, tipo TEXT,
                    orden INT, n_notas INT, actualizado TEXT);
CREATE TABLE notes(id INTEGER PRIMARY KEY, topic TEXT, slug TEXT, name TEXT, path TEXT, folder TEXT,
                   title TEXT, fecha TEXT, autor TEXT, fuente TEXT, url TEXT, tags TEXT, excerpt TEXT,
                   body TEXT, html TEXT, ord INT, UNIQUE(topic, slug));
CREATE TABLE headings(note_id INT, level INT, text TEXT, anchor TEXT, pos INT);
CREATE TABLE links(src INT, dst INT);
CREATE VIRTUAL TABLE fts USING fts5(title, body, tags, note_id UNINDEXED, topic UNINDEXED,
                                    tokenize='unicode61 remove_diacritics 2');
"""
FM = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.S)


def _natural(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(p))]


def load_topics(cfg):
    vault = Path(cfg["VAULT_PATH"])
    candidates = [Path(cfg["TOPICS_FILE"])] if cfg.get("TOPICS_FILE") else [vault / ".wiki" / "topics.yaml", vault / "topics.yaml"]
    for f in candidates:
        if f.is_file():
            data = yaml.safe_load(f.read_text(encoding="utf-8")) or []
            data = data.get("temas", []) if isinstance(data, dict) else data
            return [{"orden": i, **t} for i, t in enumerate(data) if isinstance(t, dict) and t.get("slug") and t.get("carpeta")]
    log.warning("No hay topics.yaml: se usa todo el vault como un único tema.")
    return [{"slug": "wiki", "titulo": cfg["SITE_TITLE"], "carpeta": ".", "tipo": "wiki", "orden": 0}]


def _meta_tags(v):
    if isinstance(v, str):
        v = re.split(r"[,\s]+", v)
    return [str(t).lstrip("#").strip() for t in (v or []) if str(t).strip()]


def _excerpt(body):
    in_code = False
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not s or s[0] in "#>|-*+![" or s.startswith("<"):
            continue
        s = re.sub(r"\[\[([^\]|]*\|)?([^\]]*)\]\]", r"\2", s)
        s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
        s = re.sub(r"[*_`]", "", s)
        if len(s) > 30:
            return s[:260] + ("…" if len(s) > 260 else "")
    return ""


def _read(path, base, topic, use_h1=False):
    # raw = path.read_text(encoding="utf-8", errors="replace")
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    meta, body = {}, raw
    m = FM.match(raw)
    if m:
        try:
            meta = yaml.safe_load(m.group(1)) or {}
        except yaml.YAMLError:
            meta = {}
        meta = meta if isinstance(meta, dict) else {}
        body = raw[m.end():]
    h1 = re.search(r"^# (.+)$", body, re.M) if use_h1 else None
    title = meta.get("title") or meta.get("titulo") or (h1.group(1).strip() if h1 else path.stem)
    f = meta.get("fecha")
    f = f.isoformat() if isinstance(f, (date, datetime)) else (str(f) if f else "")
    rel = path.relative_to(base)
    return {"topic": topic, "name": path.stem, "path": str(rel), "folder": str(rel.parent) if str(rel.parent) != "." else "",
            "title": str(title), "fecha": f,
            "autor": str(meta.get("autor") or ""), "fuente": str(meta.get("fuente") or ""), "url": str(meta.get("url") or ""),
            "tags": _meta_tags(meta.get("tags")), "body": body, "excerpt": _excerpt(body)}


def build_index(cfg):
    vault = Path(cfg["VAULT_PATH"])
    Path(cfg["DATA_DIR"]).mkdir(parents=True, exist_ok=True)
    tmp = cfg["DB_PATH"] + ".new"
    if os.path.exists(tmp):
        os.remove(tmp)
    topics, notes = [], []
    for t in load_topics(cfg):
        base = (vault / t["carpeta"]).resolve()
        if not base.is_dir() or vault.resolve() not in [base, *base.parents]:
            log.warning("Tema %s: la carpeta %r no existe en el vault.", t["slug"], t["carpeta"])
            continue
        files = sorted((p for p in base.rglob("*.md") if not any(x.startswith(".") for x in p.relative_to(base).parts)),
                       key=lambda p: _natural(p.relative_to(base)))
        used, tn = set(), []
        for i, p in enumerate(files):
            n = _read(p, base, t["slug"], t.get("tipo") == "noticias")
            s = slug(n["name"]) or f"nota-{i}"
            while s in used:
                s += "-2"
            used.add(s)
            n.update(slug=s, ord=i)
            tn.append(n)
        topics.append({**t, "tipo": t.get("tipo", "wiki"), "n_notas": len(tn)})
        notes.extend(tn)

    by_topic, glob = {}, {}
    for n in notes:
        by_topic.setdefault(n["topic"], {})[n["name"].lower()] = n
        glob.setdefault(n["name"].lower(), n)
    slugs = {t["slug"].lower(): t["slug"] for t in topics}

    def resolver(ctx):
        def resolve(name):
            if ":" in name:
                pre, _, rest = name.partition(":")
                if pre.strip().lower() in slugs:
                    return by_topic.get(slugs[pre.strip().lower()], {}).get(rest.strip().lower())
            return by_topic.get(ctx, {}).get(name.lower()) or glob.get(name.lower())
        return resolve

    db = sqlite3.connect(tmp)
    db.executescript(SCHEMA)
    edges = []
    for n in notes:
        body = n["body"] if re.search(r"^# ", n["body"], re.M) else f"# {n['title']}\n\n{n['body']}"
        hits = []
        n["html"], heads = render(body, resolver(n["topic"]), hits.append)
        cur = db.execute("INSERT INTO notes(topic,slug,name,path,folder,title,fecha,autor,fuente,url,tags,excerpt,body,html,ord) "
                         "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (n["topic"], n["slug"], n["name"], n["path"], n["folder"], n["title"], n["fecha"], n["autor"], n["fuente"],
                          n["url"], json.dumps(n["tags"], ensure_ascii=False), n["excerpt"], n["body"], n["html"], n["ord"]))
        n["id"] = cur.lastrowid
        db.executemany("INSERT INTO headings VALUES(?,?,?,?,?)", [(n["id"], h["level"], h["text"], h["anchor"], k) for k, h in enumerate(heads)])
        db.execute("INSERT INTO fts(title,body,tags,note_id,topic) VALUES(?,?,?,?,?)",
                   (n["title"], n["body"], " ".join(n["tags"]), n["id"], n["topic"]))
        edges.extend((n, h) for h in hits)
    for src, h in edges:
        db.execute("INSERT INTO links VALUES(?,?)", (src["id"], by_topic[h["topic"]][h["name"].lower()]["id"]))
    for t in topics:
        tn = [n for n in notes if n["topic"] == t["slug"]]
        last = max((n["fecha"] for n in tn if n["fecha"]), default="")
        db.execute("INSERT INTO topics VALUES(?,?,?,?,?,?,?,?)",
                   (t["slug"], t.get("titulo", t["slug"]), t.get("descripcion", ""), t["carpeta"], t["tipo"], t["orden"], len(tn), last))
    db.commit()
    db.close()
    os.replace(tmp, cfg["DB_PATH"])
    return {"topics": len(topics), "notes": len(notes)}
