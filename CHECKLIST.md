# What I need from you

Everything in this repo (app, tests, Dockerfiles, Jenkinsfile, Kubernetes YAML, Prometheus/Grafana config, load and demo scripts, EC2 setup script) is already written.
What's left needs your accounts, your AWS bill, or your screenshots.

**Never paste passwords, tokens or .pem key contents into the chat.** Type them only into Jenkins/GitHub/DockerHub/AWS yourself.

## A. Send me these (in chat)
- [ ] **GitHub repo URL**: create an **empty** public repo (no README), e.g. `microshop-devops`.
- [ ] **DockerHub username** (username only).
- [ ] **EC2 public IP** (Elastic IP) once the server is up.
- [ ] **Report cover info**: name, reg. no., course, instructor, submission date.

## B. Accounts / AWS (you do)
- [ ] DockerHub: **Account Settings → Personal access tokens → Generate** (Read & Write). Keep it for step D.
- [ ] AWS EC2: launch **Ubuntu 24.04**, **t3.xlarge** (4 vCPU / 16 GB; smaller won't fit Jenkins + Minikube + Grafana), **30 GB gp3** disk, new key pair (keep the `.pem` safe).
- [ ] Security group inbound rules:
  | Port | Source | For |
  |---|---|---|
  | 22 | My IP | SSH |
  | 8080 | 0.0.0.0/0 | Jenkins + GitHub webhook |

  (App, Grafana and Prometheus are reached through an SSH tunnel, see README *Opening the UIs*, so no other ports are needed.)
- [ ] Allocate an **Elastic IP** and associate it (so the IP survives stop/start).
- [ ] **Stop the instance when not using it**: t3.xlarge costs ~USD 0.17/hour.

## C. Set up the server (you run; copy-paste)
```bash
ssh -i your-key.pem ubuntu@<EC2-IP>
git clone <your-repo-url> && cd <repo>
bash scripts/setup-ec2.sh          # ~10 min: Docker, Jenkins, kubectl, Minikube, Helm
```
At the end it prints the Jenkins unlock password.

## D. Jenkins UI: `http://<EC2-IP>:8080` (you click)
- [ ] Unlock → **Install suggested plugins** → create admin user.
- [ ] **Manage Jenkins → Plugins → Available**: install **Docker Pipeline**, **GitHub**, **HTML Publisher** (Git, Pipeline, JUnit come with the suggested set).
- [ ] **Manage Jenkins → Credentials → System → Global → Add**:
  Kind *Username with password*, **ID = `dockerhub-creds`**, username = DockerHub user, password = the access token from B.
- [ ] **New Item → Pipeline** (name `microshop`):
  - *Build Triggers*: tick **GitHub hook trigger for GITScm polling**
  - *Pipeline*: **Pipeline script from SCM** → Git → your repo URL → branch `*/main` → Script path `Jenkinsfile`
- [ ] Click **Build Now** once by hand. Jenkins only registers the webhook trigger and the parameters after a first run.
- [ ] So the Selenium HTML report shows with its styling: **Manage Jenkins → Script Console**, run this (repeat after each Jenkins restart):
  `System.setProperty("hudson.model.DirectoryBrowserSupport.CSP", "")`

## E. GitHub webhook (you click)
- [ ] Repo → **Settings → Webhooks → Add webhook**
  Payload URL `http://<EC2-IP>:8080/github-webhook/`, content type `application/json`, *Just the push event*.

## F. Run and collect evidence (you run, I tell you exactly what)
- [ ] **Build with Parameters**, untick **CLEANUP** → the app and Grafana stay up. Run all the demos in `README.md` > *Demos* (they take ~1 h, longer than the cleanup delay) and save screenshots plus the `results/` folder.
- [ ] Then change something small (e.g. a word on the frontend page), commit and push → the webhook starts a build by itself (rolling update to the new version), and this time the **Cleanup** stage runs.
- [ ] Screenshots to take: Stage View with all stages green, console of *Fetch Code*, unit test results, *Selenium Report*, DockerHub tags page, `kubectl get` output from *Deploy*, Grafana dashboard under load, HPA recorder output, fault test and rolling update output, Cleanup console.
- [ ] Put them in a `report/screenshots/` folder (or send them to me) → I write the final report (.docx).

## G. Optional
- [ ] If you'd rather I run the EC2 commands myself, tell me the **path** to your `.pem` file on this PC (not its contents).
- [ ] Confirm that a small self-written 3-service app is OK with your instructor (the brief says you *may* use an existing one, not *must*).
