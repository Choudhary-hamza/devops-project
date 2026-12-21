"""users-svc: stores users in the database."""
import os
import time

from flask import Flask, jsonify, request
from prometheus_client import CollectorRegistry
from prometheus_flask_exporter import PrometheusMetrics
from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine, insert, select

metadata = MetaData()
users = Table("users", metadata,
              Column("id", Integer, primary_key=True),
              Column("name", String(100), nullable=False))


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


def create_app(db_url=None):
    app = Flask(__name__)
    PrometheusMetrics(app, registry=CollectorRegistry())
    engine = connect(db_url or os.environ["DATABASE_URL"])

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "users"}

    @app.get("/users")  # newest 50 only: keeps page size constant as data grows
    def list_users():
        with engine.connect() as c:
            rows = c.execute(select(users).order_by(users.c.id.desc()).limit(50)).mappings().all()
        return jsonify([dict(r) for r in rows])

    @app.get("/users/<int:user_id>")
    def get_user(user_id):
        with engine.connect() as c:
            row = c.execute(select(users).where(users.c.id == user_id)).mappings().first()
        return (jsonify(dict(row)), 200) if row else ({"error": "user not found"}, 404)

    @app.post("/users")
    def add_user():
        name = ((request.get_json(silent=True) or {}).get("name") or "").strip()
        if not name or len(name) > 100:
            return {"error": "name is required (max 100 chars)"}, 400
        with engine.begin() as c:
            new_id = c.execute(insert(users).values(name=name)).inserted_primary_key[0]
        return {"id": new_id, "name": name}, 201

    return app
