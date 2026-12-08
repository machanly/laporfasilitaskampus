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


def test_correlation_id_is_echoed_in_response_and_error_body(client):
    r = client.get("/facilities/9999", headers={"X-Correlation-ID": "abc-123"})
    assert r.headers["X-Correlation-ID"] == "abc-123"
    assert r.json()["correlation_id"] == "abc-123"


def test_correlation_id_is_generated_when_missing(client):
    r = client.get("/facilities")
    assert r.headers["X-Correlation-ID"]


def test_json_log_contains_correlation_id():
    import json
    import logging

    from app.observability import JsonFormatter, correlation_id_var

    token = correlation_id_var.set("cid-777")
    try:
        record = logging.LogRecord("test", logging.INFO, __file__, 1, "halo", None, None)
        line = json.loads(JsonFormatter("facility-service").format(record))
    finally:
        correlation_id_var.reset(token)
    assert line["correlation_id"] == "cid-777"
    assert line["service"] == "facility-service"
    assert line["message"] == "halo"
