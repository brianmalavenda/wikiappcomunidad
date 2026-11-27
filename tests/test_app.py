import shutil
from pathlib import Path

import pytest

from app import create_app

SAMPLE = Path(__file__).resolve().parent.parent / "sample_vault"


@pytest.fixture()
def client(tmp_path):
    app = create_app({"VAULT_PATH": str(SAMPLE), "DATA_DIR": str(tmp_path), "VAULT_REPO_URL": "", "TESTING": True,
                      "WEBHOOK_SECRET": "s3cret"}, start_background=False)
    return app.test_client()


def test_topics_api(client):
    r = client.get("/api/topics").get_json()
    assert [t["slug"] for t in r] == ["homeserver", "redes-descentralizadas", "periodismo"]
    assert r[0]["n_notas"] == 8


def test_home_and_topic_pages(client):
    assert b"Homeserver e infraestructura" in client.get("/").data
    assert client.get("/t/homeserver/").status_code == 200
    assert client.get("/t/inexistente/").status_code == 404


def test_note_render_and_links(client):
    n = client.get("/api/topics/homeserver/notes/02a-adguard-home-en-vm-debian-12").get_json()
    assert "/t/homeserver/02b-nginx-en-lxc-debian-12" in n["html"]
    assert 'class="callout callout-info"' in n["html"]
    assert any(h["anchor"] == "3-crear-la-vm-en-proxmox" for h in n["toc"])
    assert "<script" not in n["html"]


def test_cross_topic_link_and_backlinks(client):
    n = client.get("/api/topics/redes-descentralizadas/notes/00-indice").get_json()
    assert "/t/homeserver/01a-recursos" in n["html"]
    r = client.get("/api/topics/homeserver/notes/01a-recursos").get_json()
    assert any(b["topic"] == "redes-descentralizadas" for b in r["backlinks"])


def test_missing_link_marked(client):
    n = client.get("/api/topics/homeserver/notes/01b-equipamiento-de-red").get_json()
    assert 'class="miss"' in n["html"]


def test_news_feed_order_and_filter(client):
    f = client.get("/api/topics/periodismo/feed").get_json()
    assert [x["fecha"] for x in f] == ["2026-11-24", "2026-11-20"]
    assert len(client.get("/api/topics/periodismo/feed?tag=privacidad").get_json()) == 1
    assert b"Segunda nota de ejemplo" in client.get("/t/periodismo/").data


def test_search(client):
    r = client.get("/api/search?q=adguard").get_json()
    assert r and r[0]["topic"] == "homeserver"
    assert client.get("/api/search?q=privacidad&topic=periodismo").get_json()
    assert client.get("/buscar?q=proxmox").status_code == 200


def test_webhook_auth(client):
    assert client.post("/api/sync").status_code == 403
    assert client.post("/api/sync", headers={"Authorization": "Bearer s3cret"}).status_code == 202


def test_healthz_and_headers(client):
    r = client.get("/healthz")
    assert r.get_json()["notes"] == 12
    assert "Content-Security-Policy" in r.headers
