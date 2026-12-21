"""Workload for MicroShop. Run through scripts/load-test.sh.

Fixed load:   -u <users> -r <spawn rate>      (normal vs increased workload)
Stepped load: STEPPED=1  -> 10 -> 30 -> 60 -> 100 -> 10 users, to watch the HPA scale up and back down
"""
import os
import random

from locust import HttpUser, LoadTestShape, between, task


class Shopper(HttpUser):
    wait_time = between(0.5, 1.5)

    @task(3)
    def order_report(self):   # CPU-heavy: frontend -> orders-svc
        self.client.get("/stats", name="/stats")

    @task(2)
    def home(self):           # frontend -> users-svc + orders-svc -> Postgres
        self.client.get("/", name="/")

    @task(1)
    def add_user(self):
        self.client.post("/users/add", data={"name": f"load-{random.randint(1, 10**6)}"}, name="/users/add")


if os.environ.get("STEPPED") == "1":
    class Steps(LoadTestShape):
        # (end time in seconds, users, spawn rate)
        stages = [(120, 10, 5), (240, 30, 5), (360, 60, 5), (540, 100, 10), (720, 10, 10)]

        def tick(self):
            t = self.get_run_time()
            return next(((u, r) for end, u, r in self.stages if t < end), None)
