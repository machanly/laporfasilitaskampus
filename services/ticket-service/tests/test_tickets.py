import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    from app import main

    published = []
    monkeypatch.setattr(main, "fetch_facility", lambda fid: {"id": fid} if fid == 1 else None)
    monkeypatch.setattr(main, "publish_ticket_resolved", lambda t: published.append(t))
    with TestClient(main.app) as c:
        c.published = published
        yield c


def test_create_ticket_for_existing_facility(client):
    r = client.post("/tickets", json={"facility_id": 1, "description": "Proyektor mati total"})
    assert r.status_code == 201
    assert r.json()["status"] == "open"


def test_create_ticket_for_unknown_facility_returns_404(client):
    r = client.post("/tickets", json={"facility_id": 99, "description": "Proyektor mati total"})
    assert r.status_code == 404


def test_resolving_ticket_publishes_event_once(client):
    tid = client.post("/tickets", json={"facility_id": 1, "description": "AC tidak dingin"}).json()["id"]
    client.patch(f"/tickets/{tid}/status", json={"status": "in_progress"})
    assert client.published == []
    client.patch(f"/tickets/{tid}/status", json={"status": "resolved"})
    client.patch(f"/tickets/{tid}/status", json={"status": "resolved"})
    assert len(client.published) == 1


def test_invalid_status_rejected(client):
    tid = client.post("/tickets", json={"facility_id": 1, "description": "Lampu mati total"}).json()["id"]
    assert client.patch(f"/tickets/{tid}/status", json={"status": "selesai"}).status_code == 422
