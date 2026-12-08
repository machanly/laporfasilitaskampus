import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("DISABLE_CONSUMER", "1")
    from app import main

    with TestClient(main.app) as c:
        yield c


def test_event_is_saved_as_notification(client):
    from app import main

    main.save_notification(
        {"event_id": "e1", "ticket_id": 7, "facility_id": 1, "reporter": "budi"}
    )
    data = client.get("/notifications").json()
    assert len(data) == 1
    assert data[0]["recipient"] == "budi"
    assert "#7" in data[0]["message"]


def test_unknown_route_returns_problem_details(client):
    r = client.get("/tidak-ada")
    assert r.status_code == 404
    assert r.headers["content-type"].startswith("application/problem+json")
