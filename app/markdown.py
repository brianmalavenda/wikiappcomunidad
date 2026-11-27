"""Markdown de Obsidian a HTML seguro: wikilinks, callouts, tareas, tablas con scroll."""
import re
import unicodedata

import nh3
from markdown_it import MarkdownIt

WIKI = re.compile(r"\[\[([^\]|]+?)(?:\|([^\]]+))?\]\]")
EMBED = re.compile(r"!\[\[([^\]]+)\]\]")
CODE = re.compile(r"(```[\s\S]*?```|~~~[\s\S]*?~~~|`[^`\n]*`)")
_md = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
_ATTRS = {"*": {"id", "class"}, "a": {"href", "title"}, "img": {"src", "alt"}, "code": {"class"}}


def slug(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9\s-]", "", s).strip()
    return re.sub(r"\s+", "-", s)


def _link(m, resolve, on_link):
    target, alias = m.group(1).strip(), m.group(2)
    name, _, head = target.partition("#")
    name, head = name.strip(), head.strip()
    label = alias or ((name + (" › " + head if head else "")) if name else head)
    label = label.replace("[", "(").replace("]", ")")
    if not name:                                    # [[#Sección]] dentro de la misma nota
        return f"[{label}](#{slug(head)})" if head else m.group(0)
    hit = resolve(name)
    if not hit:
        return f'[{label}](#nota-no-incluida "Nota no incluida")'
    on_link(hit)
    return f"[{label}](/t/{hit['topic']}/{hit['slug']}{'#' + slug(head) if head else ''})"


def render(body, resolve, on_link=lambda hit: None):
    """Devuelve (html, secciones h2/h3)."""
    parts = []
    for i, seg in enumerate(CODE.split(body)):
        if i % 2:
            parts.append(seg)
        else:
            seg = EMBED.sub(lambda m: f"*[adjunto: {m.group(1)}]*", seg)
            parts.append(WIKI.sub(lambda m: _link(m, resolve, on_link), seg))
    tokens = _md.parse("".join(parts))
    heads, used = [], {}
    for i, t in enumerate(tokens):
        if t.type != "heading_open":
            continue
        plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", tokens[i + 1].content)
        plain = re.sub(r"[`*_]", "", plain)
        a = slug(plain) or "seccion"
        n = used.get(a, 0)
        used[a] = n + 1
        a = f"{a}-{n}" if n else a
        t.attrSet("id", a)
        if t.tag in ("h2", "h3"):
            heads.append({"level": int(t.tag[1]), "text": plain, "anchor": a})
    html = _md.renderer.render(tokens, _md.options, {})
    html = re.sub(r"<blockquote>\s*<p>\[!(\w+)\][+-]?[ \t]*",
                  lambda m: f'<blockquote class="callout callout-{m.group(1).lower()}">\n<p><span class="callout-title">{m.group(1).lower()}</span> ', html)
    html = html.replace('<a href="#nota-no-incluida"', '<a class="miss" href="#nota-no-incluida"')
    html = html.replace("<li>[ ] ", "<li>☐ ").replace("<li>[x] ", "<li>☑ ").replace("<li>[X] ", "<li>☑ ")
    html = html.replace("<table>", '<div class="tw"><table>').replace("</table>", "</table></div>")
    return nh3.clean(html, attributes=_ATTRS), heads
