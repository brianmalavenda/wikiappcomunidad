# wiki-app

Wiki por temas (Flask) que usa tu vault de Obsidian en GitHub como base de datos. Cada tema apunta a una carpeta del vault; la app clona el repo, indexa las notas en SQLite y las sirve con navegación, búsqueda y API.

## Probar en local (sin Docker)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
VAULT_PATH=/mnt/c/Users/vanes/OneDrive/Documentos/Notas/wikiComunidad DATA_DIR=DATA_DIR="$HOME/wiki-data" flask --app "app:create_app" run --port 8000
```

## Definir los temas

Archivo `.wiki/topics.yaml` **dentro del vault** (Obsidian ignora las carpetas con punto). Agregar un tema es editar este archivo y hacer `git push`:

```yaml
- slug: redes-descentralizadas        # va en la URL: /t/redes-descentralizadas/
  titulo: Redes descentralizadas
  descripcion: Teoría de redes P2P.
  carpeta: 07_Teoria/Redes descentralizadas
  tipo: wiki                          # wiki | noticias
```

- **wiki:** la portada es la nota `00 Indice` (o la primera). Barra lateral con subcarpetas y secciones de la nota abierta, backlinks y anterior/siguiente.
- **noticias:** listado por fecha (más nueva primero) con filtro por etiqueta. Frontmatter de cada nota: `fecha`, `autor`, `fuente`, `url`, `tags`. El título sale del primer `# H1`.
- Sin `topics.yaml`, todo el vault se muestra como un único tema.

## Enlaces entre notas

`[[Nota]]`, `[[Nota#Sección]]`, `[[#Sección]]` y `[[Nota|alias]]` funcionan como en Obsidian. Se busca primero en el mismo tema y después en todos. Para apuntar a otro tema de forma explícita: `[[homeserver:01a Recursos]]`. Los enlaces a notas inexistentes se muestran atenuados.

## Variables de entorno

| Variable | Para qué |
|---|---|
| `VAULT_REPO_URL`, `VAULT_BRANCH` | Repo público (o privado con `GITHUB_TOKEN`) y rama. Vacío = usar `VAULT_PATH` como carpeta local |
| `SYNC_INTERVAL_MIN` | Minutos entre `git pull` (0 = solo al arrancar o por webhook) |
| `WEBHOOK_SECRET` | Habilita `POST /api/sync` |
| `SITE_TITLE`, `SITE_TAGLINE` | Textos de la portada |
| `BEHIND_PROXY` | `1` si va detrás de NGINX |
| `DATA_DIR`, `VAULT_PATH`, `TOPICS_FILE` | Rutas (en Docker: `/data`) |

## Docker

```bash
docker build -t TU_USUARIO/wiki-app:0.1.0 .
docker push TU_USUARIO/wiki-app:0.1.0
# en el servidor: copiar docker-compose.yml y .env (desde .env.example)
docker compose up -d && docker compose ps      # debe quedar "healthy"
```

La imagen **no contiene notas**: el vault se clona en el volumen `/data`. Para actualizar contenido no hay que reconstruir nada.

### Actualización inmediata con webhook de GitHub

En el repo del vault: Settings → Webhooks → Add webhook. Payload URL `https://TU_DOMINIO/api/sync`, Content type `application/json`, Secret = `WEBHOOK_SECRET`, evento *push*. (Sin webhook se actualiza solo cada `SYNC_INTERVAL_MIN`.) También se puede forzar con:

```bash
curl -X POST -H "Authorization: Bearer $WEBHOOK_SECRET" https://TU_DOMINIO/api/sync
```

## API (solo lectura)

| Endpoint | Devuelve |
|---|---|
| `GET /api/topics` | Temas con cantidad de notas |
| `GET /api/topics/<tema>` | Tema y lista de notas |
| `GET /api/topics/<tema>/notes/<nota>` | HTML, índice de secciones, backlinks, anterior/siguiente |
| `GET /api/topics/<tema>/feed?tag=` | Notas por fecha (más nuevas primero) |
| `GET /api/search?q=&topic=` | Búsqueda de texto completo |
| `POST /api/sync` | Sincroniza y reindexa (requiere secreto) |
| `GET /healthz` | Estado, commit e índice |

## Estructura

`app/sync.py` (git) → `app/indexer.py` (SQLite + FTS5) → `app/markdown.py` (wikilinks, callouts, HTML sanitizado) → `app/repo.py` (consultas) → `app/api.py` y `app/views.py` (API y páginas con Jinja2).

## Límites actuales

- Adjuntos e imágenes locales del vault (`![[img.png]]`) se muestran como texto `[adjunto: …]`.
- Los diagramas Mermaid se muestran como bloque de código.
- Todo es público: no hay login ni temas privados todavía.
- El índice se regenera completo en cada sincronización (suficiente para cientos de notas).
