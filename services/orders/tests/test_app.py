import pytest
import requests

import app as orders_app


class FakeResp:
    def __init__(self, status):
        self.status_code = status


@pytest.fixture
def client(tmp_path, monkeypatch):
    # users-svc stub: user 1 exists, everyone else is 404
    monkeypatch.setattr(orders_app.requests, "get",
                        lambda url, timeout: FakeResp(200 if url.endswith("/users/1") else 404))
    return orders_app.create_app(f"sqlite:///{tmp_path}/test.db", "http://users").test_client()


def test_health(client):
    assert client.get("/health").json["service"] == "orders"


def test_create_order_for_existing_user(client):
    r = client.post("/orders", json={"user_id": 1, "item": "Laptop", "qty": 2})
    assert r.status_code == 201
    assert client.get("/orders").json == [{"id": 1, "user_id": 1, "item": "Laptop", "qty": 2}]


def test_unknown_user_rejected(client):
    assert client.post("/orders", json={"user_id": 7, "item": "Pen"}).status_code == 404
    assert client.get("/orders").json == []


@pytest.mark.parametrize("body", [{}, {"user_id": "x", "item": "Pen"}, {"user_id": 1, "item": ""},
                                  {"user_id": 1, "item": "Pen", "qty": 0}])
def test_bad_input(client, body):
    assert client.post("/orders", json=body).status_code == 400


def test_users_service_down(client, monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError()
    monkeypatch.setattr(orders_app.requests, "get", boom)
    assert client.post("/orders", json={"user_id": 1, "item": "Pen"}).status_code == 503


def test_stats(client):
    client.post("/orders", json={"user_id": 1, "item": "Pen"})
    r = client.get("/orders/stats?rounds=10").json
    assert r["orders"] == 1 and len(r["checksum"]) == 16
