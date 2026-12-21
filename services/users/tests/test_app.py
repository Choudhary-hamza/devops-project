import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    return create_app(f"sqlite:///{tmp_path}/test.db").test_client()


def test_health(client):
    assert client.get("/health").json["status"] == "ok"


def test_create_and_list_users(client):
    r = client.post("/users", json={"name": "Ali"})
    assert r.status_code == 201 and r.json["name"] == "Ali"
    assert [u["name"] for u in client.get("/users").json] == ["Ali"]


def test_get_user(client):
    uid = client.post("/users", json={"name": "Sara"}).json["id"]
    assert client.get(f"/users/{uid}").json["name"] == "Sara"
    assert client.get("/users/999").status_code == 404


@pytest.mark.parametrize("body", [{}, {"name": ""}, {"name": "   "}, {"name": "x" * 101}])
def test_rejects_bad_name(client, body):
    assert client.post("/users", json=body).status_code == 400


def test_metrics_exposed(client):
    client.get("/health")
    assert b"flask_http_request_total" in client.get("/metrics").data
