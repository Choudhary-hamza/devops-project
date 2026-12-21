"""orders-svc: stores orders; checks with users-svc that the user exists."""
import hashlib
import os
import time

import requests
from flask import Flask, jsonify, request
from prometheus_client import CollectorRegistry
from prometheus_flask_exporter import PrometheusMetrics
from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine, insert, select

metadata = MetaData()
orders = Table("orders", metadata,
               Column("id", Integer, primary_key=True),
               Column("user_id", Integer, nullable=False),
               Column("item", String(100), nullable=False),
               Column("qty", Integer, nullable=False))


def connect(url):
    engine = create_engine(url, pool_pre_ping=True)
    for attempt in range(30):  # the database pod may start after us
        try:
            metadata.create_all(engine)
            return engine
        except Exception:
            if attempt == 29:
                raise
            time.sleep(2)


def create_app(db_url=None, users_url=None):
    app = Flask(__name__)
    PrometheusMetrics(app, registry=CollectorRegistry())
    engine = connect(db_url or os.environ["DATABASE_URL"])
    users_url = users_url or os.environ.get("USERS_URL", "http://users:5000")

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "orders"}

    @app.get("/orders")
    def list_orders():
        with engine.connect() as c:
            rows = c.execute(select(orders).order_by(orders.c.id.desc()).limit(50)).mappings().all()
        return jsonify([dict(r) for r in rows])

    @app.post("/orders")
    def add_order():
        body = request.get_json(silent=True) or {}
        item = str(body.get("item") or "").strip()
        try:
            user_id, qty = int(body.get("user_id")), int(body.get("qty", 1))
        except (TypeError, ValueError):
            return {"error": "user_id and qty must be integers"}, 400
        if not item or len(item) > 100 or not 1 <= qty <= 1000:
            return {"error": "item required (max 100 chars), qty 1-1000"}, 400
        try:
            r = requests.get(f"{users_url}/users/{user_id}", timeout=3)
        except requests.RequestException:
            return {"error": "users service unavailable"}, 503
        if r.status_code == 404:
            return {"error": "user not found"}, 404
        if r.status_code != 200:
            return {"error": "users service error"}, 502
        with engine.begin() as c:
            new_id = c.execute(insert(orders).values(user_id=user_id, item=item, qty=qty)).inserted_primary_key[0]
        return {"id": new_id, "user_id": user_id, "item": item, "qty": qty}, 201

    @app.get("/orders/stats")
    def stats():
        # Deliberately CPU-heavy "report" so load tests can push CPU and trigger the HPA.
        rounds = min(int(request.args.get("rounds", 20000)), 200000)
        h = b"microshop"
        for _ in range(rounds):
            h = hashlib.sha256(h).digest()
        with engine.connect() as c:
            total = len(c.execute(select(orders.c.id)).all())
        return {"orders": total, "checksum": h.hex()[:16]}

    return app
