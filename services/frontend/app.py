"""frontend: web UI; talks to users-svc and orders-svc over HTTP."""
import os

import requests
from flask import Flask, redirect, render_template_string, request, url_for
from prometheus_client import CollectorRegistry
from prometheus_flask_exporter import PrometheusMetrics

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>MicroShop</title>
<style>body{font-family:sans-serif;max-width:860px;margin:2rem auto}table{border-collapse:collapse;width:100%}
td,th{border:1px solid #ccc;padding:4px 8px;text-align:left}form{margin:1rem 0}#message{padding:8px;background:#eef}</style>
</head><body>
<h1>MicroShop</h1>
{% if msg %}<div id="message">{{ msg }}</div>{% endif %}
<h2>Users</h2>
<form method="post" action="{{ url_for('add_user') }}">
  <input id="user-name" name="name" placeholder="Name" required maxlength="100">
  <button id="add-user" type="submit">Add user</button>
</form>
<table id="users-table"><tr><th>ID</th><th>Name</th></tr>
{% for u in users %}<tr><td>{{ u.id }}</td><td>{{ u.name }}</td></tr>{% endfor %}</table>
<h2>Orders</h2>
<form method="post" action="{{ url_for('add_order') }}">
  <select id="order-user" name="user_id">{% for u in users %}<option value="{{ u.id }}">{{ u.name }}</option>{% endfor %}</select>
  <input id="order-item" name="item" placeholder="Item" required maxlength="100">
  <input id="order-qty" name="qty" type="number" value="1" min="1" max="1000">
  <button id="place-order" type="submit">Place order</button>
</form>
<table id="orders-table"><tr><th>ID</th><th>User</th><th>Item</th><th>Qty</th></tr>
{% for o in orders %}<tr><td>{{ o.id }}</td><td>{{ names.get(o.user_id, o.user_id) }}</td><td>{{ o.item }}</td><td>{{ o.qty }}</td></tr>{% endfor %}</table>
<p><a id="stats-link" href="{{ url_for('stats') }}">Order report</a></p>
<footer id="version">version {{ version }}</footer>
</body></html>"""


def create_app(users_url=None, orders_url=None):
    app = Flask(__name__)
    PrometheusMetrics(app, registry=CollectorRegistry())
    users_url = users_url or os.environ.get("USERS_URL", "http://users:5000")
    orders_url = orders_url or os.environ.get("ORDERS_URL", "http://orders:5000")
    version = os.environ.get("APP_VERSION", "dev")

    def fetch(url):
        try:
            r = requests.get(url, timeout=5)
            r.raise_for_status()
            return r.json(), None
        except requests.RequestException as e:
            return [], f"Service unavailable: {url.split('/')[2]} ({type(e).__name__})"

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "frontend", "version": version}

    @app.get("/")
    def index():
        users, err1 = fetch(f"{users_url}/users")
        orders, err2 = fetch(f"{orders_url}/orders")
        msg = request.args.get("msg") or err1 or err2
        names = {u["id"]: u["name"] for u in users}
        return render_template_string(PAGE, users=users, orders=orders, names=names, msg=msg, version=version)

    def forward(url, payload, ok_msg):
        try:
            r = requests.post(url, json=payload, timeout=5)
            msg = ok_msg if r.status_code == 201 else f"Error: {r.json().get('error', r.status_code)}"
        except (requests.RequestException, ValueError):
            msg = "Error: service unavailable"
        return redirect(url_for("index", msg=msg))

    @app.post("/users/add")
    def add_user():
        name = request.form.get("name", "")
        return forward(f"{users_url}/users", {"name": name}, f"User '{name.strip()}' added")

    @app.post("/orders/add")
    def add_order():
        f = request.form
        return forward(f"{orders_url}/orders",
                       {"user_id": f.get("user_id"), "item": f.get("item", ""), "qty": f.get("qty", 1)},
                       f"Order for '{f.get('item', '').strip()}' placed")

    @app.get("/stats")
    def stats():
        try:
            r = requests.get(f"{orders_url}/orders/stats", timeout=30)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            return {"error": "orders service unavailable"}, 503

    return app
