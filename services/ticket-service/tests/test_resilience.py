import pytest
from fastapi.testclient import TestClient

from app.resilience import CLOSED, HALF_OPEN, OPEN, CircuitBreaker


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


# ---------- circuit breaker ----------
def make_breaker(threshold=3, reset=10.0):
    clock = FakeClock()
    return CircuitBreaker(failure_threshold=threshold, reset_timeout=reset, clock=clock), clock


def test_breaker_opens_after_threshold_failures():
    b, _ = make_breaker()
    for _ in range(2):
        b.record_failure()
    assert b.state == CLOSED
    b.record_failure()
    assert b.state == OPEN
    assert b.allow() is False


def test_breaker_half_open_allows_single_probe_then_closes_on_success():
    b, clock = make_breaker()
    for _ in range(3):
        b.record_failure()
    clock.now = 10.0
    assert b.allow() is True
    assert b.state == HALF_OPEN
    assert b.allow() is False  # hanya satu percobaan
    b.record_success()
    assert b.state == CLOSED
    assert b.allow() is True


def test_breaker_reopens_when_probe_fails():
    b, clock = make_breaker()
    for _ in range(3):
        b.record_failure()
    clock.now = 10.0
    assert b.allow() is True
    b.record_failure()
    assert b.state == OPEN
    assert b.allow() is False


def test_success_resets_failure_count():
    b, _ = make_breaker()
    b.record_failure()
    b.record_failure()
    b.record_success()
    b.record_failure()
    b.record_failure()
    assert b.state == CLOSED


# ---------- retry, breaker, fallback di ticket-service ----------
@pytest.fixture()
def main(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("JWT_SECRET", "rahasia-khusus-test")
    monkeypatch.setenv("SEED_USER_PASSWORD", "pw-user-test")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", "pw-admin-test")
    monkeypatch.setenv("DISABLE_REVERIFY", "1")
    monkeypatch.setenv("FACILITY_RETRIES", "3")
    from app import main as m

    monkeypatch.setattr(m, "breaker", CircuitBreaker(failure_threshold=3, reset_timeout=10.0, clock=FakeClock()))
    monkeypatch.setattr(m, "pause", lambda s: None)
    return m


def test_retry_succeeds_after_transient_failures(main, monkeypatch):
    calls = {"n": 0}

    def flaky(fid):
        calls["n"] += 1
        if calls["n"] < 3:
            raise main.FacilityUnavailable("timeout")
        return {"id": fid}

    monkeypatch.setattr(main, "facility_request", flaky)
    result = main.lookup_facility(1)
    assert result.status == "found"
    assert calls["n"] == 3
    assert main.breaker.state == CLOSED


def test_lookup_unavailable_opens_breaker_and_skips_later_calls(main, monkeypatch):
    calls = {"n": 0}

    def down(fid):
        calls["n"] += 1
        raise main.FacilityUnavailable("connection refused")

    monkeypatch.setattr(main, "facility_request", down)
    assert main.lookup_facility(1).status == "unavailable"
    assert calls["n"] == 3
    assert main.breaker.state == OPEN
    assert main.lookup_facility(1).status == "unavailable"
    assert calls["n"] == 3  # breaker terbuka: tidak ada panggilan baru


def test_missing_facility_is_not_retried_and_not_a_failure(main, monkeypatch):
    calls = {"n": 0}

    def not_found(fid):
        calls["n"] += 1
        return None

    monkeypatch.setattr(main, "facility_request", not_found)
    assert main.lookup_facility(99).status == "missing"
    assert calls["n"] == 1
    assert main.breaker.state == CLOSED


def login(client, username, password):
    r = client.post("/auth/login", json={"username": username, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_ticket_is_accepted_with_fallback_when_facility_service_is_down(main, monkeypatch):
    def down(fid):
        raise main.FacilityUnavailable("down")

    monkeypatch.setattr(main, "facility_request", down)
    with TestClient(main.app) as client:
        user = login(client, "mahasiswa", "pw-user-test")
        r = client.post("/tickets", json={"facility_id": 1, "description": "Proyektor mati total"}, headers=user)
        assert r.status_code == 201
        assert r.json()["facility_verified"] is False
        assert client.get("/health").json()["facility_circuit_breaker"] == "open"


def test_system_recovers_and_reverifies_after_facility_service_returns(main, monkeypatch):
    state = {"up": False}

    def facility(fid):
        if not state["up"]:
            raise main.FacilityUnavailable("down")
        return {"id": fid}

    monkeypatch.setattr(main, "facility_request", facility)
    clock = main.breaker._clock
    with TestClient(main.app) as client:
        user = login(client, "mahasiswa", "pw-user-test")
        tid = client.post("/tickets", json={"facility_id": 1, "description": "Proyektor mati total"},
                          headers=user).json()["id"]
        assert main.breaker.state == OPEN
        state["up"] = True
        clock.now = 10.0  # masa tunggu breaker lewat
        assert main.reverify_pending() == 1
        assert main.breaker.state == CLOSED
        assert client.get(f"/tickets/{tid}", headers=user).json()["facility_verified"] is True
        r = client.post("/tickets", json={"facility_id": 1, "description": "AC tidak dingin sama sekali"},
                        headers=user)
        assert r.json()["facility_verified"] is True


def test_correlation_id_is_forwarded_to_facility_service(main, monkeypatch):
    captured = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"id": 1}

    def fake_get(url, timeout, headers):
        captured["headers"] = headers
        return FakeResponse()

    monkeypatch.setattr(main.httpx, "get", fake_get)
    with TestClient(main.app) as client:
        user = login(client, "mahasiswa", "pw-user-test")
        user["X-Correlation-ID"] = "cid-lintas-service"
        r = client.post("/tickets", json={"facility_id": 1, "description": "Proyektor mati total"}, headers=user)
    assert r.status_code == 201
    assert captured["headers"]["X-Correlation-ID"] == "cid-lintas-service"
    assert r.headers["X-Correlation-ID"] == "cid-lintas-service"
