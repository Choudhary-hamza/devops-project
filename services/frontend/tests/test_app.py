import pytest
import requests

import app as fe


class FakeResp:
    def __init__(self, status, data):
        self.status_code, self._data = status, data

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError()


@pytest.fixture
def client():
    return fe.create_app("http://users", "http://orders").test_client()


def test_health(client):
    assert client.get("/health").json["service"] == "frontend"


def test_index_shows_users_and_orders(client, monkeypatch):
    data = {"http://users/users": [{"id": 1, "name": "Ali"}],
            "http://orders/orders": [{"id": 5, "user_id": 1, "item": "Laptop", "qty": 2}]}
    monkeypatch.setattr(fe.requests, "get", lambda url, timeout: FakeResp(200, data[url]))
    html = client.get("/").get_data(as_text=True)
    assert "Ali" in html and "Laptop" in html


def test_index_survives_backend_down(client, monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError()
    monkeypatch.setattr(fe.requests, "get", boom)
    r = client.get("/")
    assert r.status_code == 200 and "Service unavailable" in r.get_data(as_text=True)


def test_add_user_forwards_and_redirects(client, monkeypatch):
    sent = {}
    def post(url, json, timeout):
        sent.update(url=url, json=json)
        return FakeResp(201, {"id": 1})
    monkeypatch.setattr(fe.requests, "post", post)
    r = client.post("/users/add", data={"name": "Sara"})
    assert r.status_code == 302 and "added" in r.headers["Location"]
    assert sent == {"url": "http://users/users", "json": {"name": "Sara"}}


def test_add_order_shows_backend_error(client, monkeypatch):
    monkeypatch.setattr(fe.requests, "post", lambda url, json, timeout: FakeResp(404, {"error": "user not found"}))
    r = client.post("/orders/add", data={"user_id": "9", "item": "Pen", "qty": "1"})
    assert "user+not+found" in r.headers["Location"] or "user%20not%20found" in r.headers["Location"]
