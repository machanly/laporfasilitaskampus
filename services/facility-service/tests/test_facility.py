import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_list_facilities_returns_seed_data(client):
    r = client.get("/facilities")
    assert r.status_code == 200
    assert len(r.json()) >= 1


def test_get_facility_detail(client):
    r = client.get("/facilities/1")
    assert r.status_code == 200
    assert r.json()["id"] == 1


def test_get_unknown_facility_returns_404(client):
    assert client.get("/facilities/9999").status_code == 404


def test_error_uses_problem_details(client):
    r = client.get("/facilities/9999")
    assert r.headers["content-type"].startswith("application/problem+json")
    body = r.json()
    assert body["code"] == "ERR-FAC-001"
    assert body["status"] == 404
    assert "correlation_id" in body
