# MicroShop: CI/CD, Kubernetes autoscaling and monitoring for a microservices app

A small online-shop app made of three Python (Flask) microservices and a PostgreSQL database.
Jenkins builds, tests, packages and deploys it to Minikube, and Prometheus + Grafana monitor it.

## Architecture

```
            Browser / Selenium / Locust
                       │  NodePort 30080
                ┌──────▼──────┐
                │  frontend   │  web UI (2 pods)
                └──┬───────┬──┘
          HTTP     │       │    HTTP
        ┌──────────▼┐     ┌▼──────────┐
        │ users-svc │◄────┤ orders-svc│  orders checks that the user exists
        │ (2 pods)  │HTTP │ (HPA 2-8) │  /orders/stats is CPU-heavy (drives the HPA)
        └─────┬─────┘     └─────┬─────┘
              └──────┬──────────┘  SQL
              ┌──────▼──────┐
              │ PostgreSQL  │── PVC ── PV (hostPath)
              └─────────────┘
   Prometheus scrapes /metrics on every service (ServiceMonitor) + kube-state-metrics + cAdvisor
   Grafana shows the "MicroShop" dashboard
```

| Service | Endpoints | Talks to |
|---|---|---|
| frontend | `/`, `/users/add`, `/orders/add`, `/stats`, `/health`, `/metrics` | users, orders |
| users | `GET/POST /users`, `GET /users/<id>`, `/health`, `/metrics` | Postgres |
| orders | `GET/POST /orders`, `GET /orders/stats`, `/health`, `/metrics` | users, Postgres |

## Repository layout

| Path | What |
|---|---|
| `services/<svc>/` | app code, `Dockerfile`, `requirements.txt`, pytest unit tests |
| `Jenkinsfile` | the pipeline (stages below) |
| `docker-compose.yml` | the whole app in Docker; used by the Selenium stage |
| `tests/functional/` | Selenium WebDriver tests (screenshots on failure) |
| `k8s/` | Namespace, Secret, PV, PVC, Deployments, Services, HPA |
| `monitoring/` | kube-prometheus-stack values, ServiceMonitor, Grafana dashboard JSON |
| `load/locustfile.py` | Locust workload (fixed or stepped) |
| `scripts/` | EC2 setup, load test, HPA recorder, fault test, rolling update, result comparison |

## Pipeline stages

1. **Fetch Code**: checkout from GitHub (webhook-triggered), prints repo URL, branch, commit, `git status`.
2. **Build**: in a `python:3.12-slim` Docker agent, creates a venv per service and installs its dependencies.
3. **Unit Tests**: pytest per service, JUnit results published; a failure stops the pipeline.
4. **Docker Images**: builds `<user>/microshop-<svc>:<build>-<commit>` + `latest`, pushes to DockerHub.
5. **Functional Tests (Selenium)**: starts the app + Selenium Chrome with docker compose, runs UI workflows, publishes the JUnit + HTML report and failure screenshots.
6. **Deploy to Kubernetes**: applies `k8s/` with the new image tag (rolling update when already deployed), waits for rollouts, checks `/health`.
7. **Monitoring**: installs kube-prometheus-stack with Helm, adds the ServiceMonitor and the Grafana dashboard, prints the Grafana password.
8. **Cleanup**: waits `CLEANUP_DELAY_MINUTES`, then removes the app's containers and images, the `microshop` namespace, the PV, and the monitoring stack.

## Opening the UIs from your laptop

Minikube's IP (192.168.49.2) only exists inside the EC2 server, so tunnel through SSH (PowerShell on Windows):

```
ssh -i your-key.pem -L 8081:192.168.49.2:30080 -L 3000:192.168.49.2:30300 -L 9090:192.168.49.2:30090 ubuntu@<EC2-IP>
```

Then open: app http://localhost:8081 · Grafana http://localhost:3000 (admin / password from the Monitoring stage log) · Prometheus http://localhost:9090.

## Demos (run on the EC2 server, in the repo folder, after a build with CLEANUP unticked)

**1. Horizontal scaling (HPA).** Two SSH windows:
```bash
scripts/watch-hpa.sh                       # window 1: records CPU % and replicas every 10 s
STEPPED=1 scripts/load-test.sh stepped     # window 2: 10 -> 30 -> 60 -> 100 -> 10 users over 12 min
```
Also: `kubectl -n microshop get hpa -w`, and the Grafana panels *Orders replicas* and *Orders CPU vs request*.

**2. Performance before vs after scaling.**
```bash
kubectl delete -f k8s/35-orders-hpa.yaml -f k8s/45-frontend-hpa.yaml && kubectl -n microshop scale deploy orders frontend --replicas=1
scripts/load-test.sh noscale-normal 10 3
scripts/load-test.sh noscale-high 60 3
kubectl apply -f k8s/35-orders-hpa.yaml -f k8s/45-frontend-hpa.yaml && sleep 60
scripts/load-test.sh hpa-normal 10 3
scripts/load-test.sh hpa-high 60 3
python3 scripts/compare.py results/noscale-*_stats.csv results/hpa-*_stats.csv
```

**3. Fault tolerance.** `scripts/fault-test.sh`: force-kills a users pod and crashes a frontend container while sending requests; prints the replacement pod, the restart count and how many requests succeeded.

**4. Rolling update.**
- *Through the pipeline:* run a build with **CLEANUP unticked**, change something (e.g. a word in the frontend page), push. The next build rolls out the new version; refresh the page while it runs.
- *By script:* `scripts/rolling-update.sh <older-tag>` (tags are on DockerHub). Prints which versions answered during the rollout and the HTTP codes (should be all 200).

**5. Grafana.** Dashboards → *MicroShop - Kubernetes & Application*: pod CPU/memory, replicas, restarts, pod availability, request throughput, p95/avg response time, 5xx errors.

Save `results/` and screenshots for the report.

## Run locally (optional, needs Docker)

```bash
docker compose up --build        # http://localhost:5000
```
Unit tests without Docker: `cd services/users && pip install -r requirements.txt pytest && python -m pytest`.
Selenium tests with a local Edge browser: start the services, then in `tests/functional` run
`APP_URL=http://127.0.0.1:5000 SELENIUM_URL=local python -m pytest --html=report.html`.
