import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("JWT_SECRET", "rahasia-khusus-test")
    monkeypatch.setenv("SEED_USER_PASSWORD", "pw-user-test")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", "pw-admin-test")
    monkeypatch.setenv("DISABLE_REVERIFY", "1")
    from app import main
    from app.resilience import CircuitBreaker

    published = []
    monkeypatch.setattr(main, "breaker", CircuitBreaker())
    monkeypatch.setattr(main, "pause", lambda s: None)
    monkeypatch.setattr(main, "facility_request", lambda fid: {"id": fid} if fid == 1 else None)
    monkeypatch.setattr(main, "publish_ticket_resolved", lambda t: published.append(t))
    with TestClient(main.app) as c:
        c.published = published
        yield c


def login(client, username, password):
    r = client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def user(client):
    return login(client, "mahasiswa", "pw-user-test")


@pytest.fixture()
def admin(client):
    return login(client, "admin", "pw-admin-test")


def new_ticket(client, headers, desc="Proyektor mati total"):
    r = client.post("/tickets", json={"facility_id": 1, "description": desc}, headers=headers)
    assert r.status_code == 201
    return r.json()["id"]


def test_login_wrong_password_returns_401_problem(client):
    r = client.post("/auth/login", json={"username": "admin", "password": "salah"})
    assert r.status_code == 401
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["code"] == "ERR-AUTH-002"


def test_create_ticket_without_token_is_rejected(client):
    r = client.post("/tickets", json={"facility_id": 1, "description": "Proyektor mati total"})
    assert r.status_code == 401
    assert r.json()["code"] == "ERR-AUTH-001"


def test_invalid_token_is_rejected(client):
    r = client.get("/tickets", headers={"Authorization": "Bearer token-palsu"})
    assert r.status_code == 401


def test_user_creates_ticket_with_own_name_as_reporter(client, user):
    tid = new_ticket(client, user)
    assert client.get(f"/tickets/{tid}", headers=user).json()["reporter"] == "mahasiswa"


def test_create_ticket_for_unknown_facility_returns_404_problem(client, user):
    r = client.post("/tickets", json={"facility_id": 99, "description": "Proyektor mati total"}, headers=user)
    assert r.status_code == 404
    assert r.json()["code"] == "ERR-FAC-001"


def test_user_cannot_change_status(client, user):
    tid = new_ticket(client, user)
    r = client.patch(f"/tickets/{tid}/status", json={"status": "resolved"}, headers=user)
    assert r.status_code == 403
    assert r.json()["code"] == "ERR-AUTH-003"
    assert client.published == []


def test_admin_resolving_ticket_publishes_event_once(client, user, admin):
    tid = new_ticket(client, user)
    client.patch(f"/tickets/{tid}/status", json={"status": "in_progress"}, headers=admin)
    assert client.published == []
    client.patch(f"/tickets/{tid}/status", json={"status": "resolved"}, headers=admin)
    client.patch(f"/tickets/{tid}/status", json={"status": "resolved"}, headers=admin)
    assert len(client.published) == 1
    assert client.published[0]["reporter"] == "mahasiswa"


def test_user_sees_only_own_tickets_but_admin_sees_all(client, user, admin):
    new_ticket(client, user)
    new_ticket(client, admin, "AC tidak dingin sama sekali")
    assert len(client.get("/tickets", headers=user).json()) == 1
    assert len(client.get("/tickets", headers=admin).json()) == 2


def test_user_cannot_read_other_users_ticket(client, user, admin):
    tid = new_ticket(client, admin)
    assert client.get(f"/tickets/{tid}", headers=user).status_code == 403


def test_invalid_status_returns_422_problem_with_errors(client, user, admin):
    tid = new_ticket(client, user)
    r = client.patch(f"/tickets/{tid}/status", json={"status": "selesai"}, headers=admin)
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "ERR-VAL-001"
    assert body["errors"][0]["field"].endswith("status")
