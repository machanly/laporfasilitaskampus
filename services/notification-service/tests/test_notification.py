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


def test_consumer_logs_with_correlation_id_from_message_headers(client):
    import json
    import logging
    from types import SimpleNamespace

    from app import main
    from app.observability import JsonFormatter

    class Capture(logging.Handler):
        def __init__(self):
            super().__init__()
            self.lines = []

        def emit(self, record):
            self.lines.append(json.loads(JsonFormatter("notification-service").format(record)))

    class FakeChannel:
        acked = False

        def basic_ack(self, delivery_tag):
            self.acked = True

        def basic_nack(self, delivery_tag, requeue):
            pass

    capture = Capture()
    main.log.addHandler(capture)
    try:
        ch = FakeChannel()
        props = SimpleNamespace(headers={"correlation_id": "cid-event-1"})
        body = json.dumps({"event_id": "e9", "ticket_id": 3, "facility_id": 1, "reporter": "budi"})
        main.on_message(ch, SimpleNamespace(delivery_tag=1), props, body)
    finally:
        main.log.removeHandler(capture)
    assert ch.acked
    assert capture.lines and all(line["correlation_id"] == "cid-event-1" for line in capture.lines)
