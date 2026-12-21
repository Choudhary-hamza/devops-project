#!/usr/bin/env bash
# One-time setup of an Ubuntu 24.04 EC2 instance (t3.xlarge, 30 GB):
# Docker, Jenkins, kubectl, Minikube (run by the jenkins user), Helm.
# Run as the default "ubuntu" user:  bash scripts/setup-ec2.sh
set -euo pipefail

echo "== Packages: Java 21, Docker, compose, git, curl"
sudo apt-get update
sudo apt-get install -y fontconfig openjdk-21-jre docker.io docker-compose-v2 git curl conntrack python3

echo "== Jenkins (official apt repo)"
sudo install -d -m 0755 /etc/apt/keyrings
sudo wget -qO /etc/apt/keyrings/jenkins-keyring.asc https://pkg.jenkins.io/debian-stable/jenkins.io-2026.key
echo "deb [signed-by=/etc/apt/keyrings/jenkins-keyring.asc] https://pkg.jenkins.io/debian-stable binary/" \
  | sudo tee /etc/apt/sources.list.d/jenkins.list >/dev/null
sudo apt-get update
sudo apt-get install -y jenkins

echo "== Docker access for jenkins and ubuntu"
sudo usermod -aG docker jenkins
sudo usermod -aG docker ubuntu
sudo systemctl enable --now docker
sudo systemctl restart jenkins

echo "== kubectl, minikube, helm"
cd /tmp
curl -fsSLO "https://dl.k8s.io/release/$(curl -fsSL https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -m 0755 kubectl /usr/local/bin/kubectl
curl -fsSLO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install -m 0755 minikube-linux-amd64 /usr/local/bin/minikube
curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

echo "== Start Minikube as jenkins (so the pipeline can use it)"
sudo -u jenkins -H minikube start --driver=docker --cpus=4 --memory=8g
sudo -u jenkins -H minikube addons enable metrics-server   # HPA needs CPU metrics

echo "== Give the ubuntu user kubectl access too (for the demo scripts)"
mkdir -p ~/.kube
sudo -u jenkins -H kubectl config view --flatten > ~/.kube/config
chmod 600 ~/.kube/config

echo
echo "Done. Log out and back in (docker group), then open http://<EC2-public-IP>:8080"
echo "Jenkins unlock password:"
sudo cat /var/lib/jenkins/secrets/initialAdminPassword
echo
echo "After an EC2 stop/start run:  sudo -u jenkins -H minikube start"
