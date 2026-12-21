// CI/CD pipeline: GitHub -> build -> unit test -> Docker images -> Selenium -> Minikube -> Prometheus/Grafana -> cleanup
// Any failing stage stops the pipeline, so later stages only run when everything before them passed.
pipeline {
    agent any

    parameters {
        string(name: 'DOCKERHUB_USER', defaultValue: 'chaudary138', description: 'DockerHub username (images go to <user>/microshop-*)')
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '30', description: 'Time to run the demos before cleanup starts')
        booleanParam(name: 'CLEANUP', defaultValue: true, description: 'Untick to keep the app running after the build (e.g. before a rolling-update demo)')
    }

    triggers { githubPush() }   // GitHub webhook -> start a build on every push

    options {
        skipDefaultCheckout()     // checkout happens explicitly in the Fetch stage
        disableConcurrentBuilds() // builds share Minikube and Docker; run them one at a time
        buildDiscarder(logRotator(numToKeepStr: '15'))
    }

    environment {
        SERVICES = 'users orders frontend'
        NS = 'microshop'
        REGISTRY = "${params.DOCKERHUB_USER}"
        PIP_NO_CACHE_DIR = '1'
        PIP_DISABLE_PIP_VERSION_CHECK = '1'
        FT = 'microshop-ft'   // docker compose project used for functional tests
    }

    stages {
        stage('Fetch Code') {
            steps {
                script {
                    def scmVars = checkout scm
                    env.TAG = "${env.BUILD_NUMBER}-${scmVars.GIT_COMMIT.take(7)}"
                    echo """Repository : ${scmVars.GIT_URL}
Branch     : ${scmVars.GIT_BRANCH}
Commit     : ${scmVars.GIT_COMMIT}
Image tag  : ${env.TAG}"""
                }
                sh 'git remote -v && git status && git log -1 --stat'
                script {
                    if (env.REGISTRY == 'CHANGE_ME') {
                        error 'Set the DOCKERHUB_USER default in the Jenkinsfile to your DockerHub username.'
                    }
                }
            }
        }

        stage('Build') {
            agent { docker { image 'python:3.12-slim'; reuseNode true } }
            steps {
                sh '''
                    for s in $SERVICES; do
                        echo "===== Building $s ====="
                        rm -rf services/$s/.venv
                        python -m venv services/$s/.venv
                        services/$s/.venv/bin/pip install -q -r services/$s/requirements.txt -r requirements-test.txt
                        services/$s/.venv/bin/python -m compileall -q services/$s/app.py
                        (cd services/$s && .venv/bin/python -c "import app; print('import OK')")
                    done
                '''
            }
        }

        stage('Unit Tests') {
            agent { docker { image 'python:3.12-slim'; reuseNode true } }
            steps {
                sh '''
                    rc=0
                    for s in $SERVICES; do
                        echo "===== Testing $s ====="
                        (cd services/$s && .venv/bin/python -m pytest -v --junitxml=test-results.xml) || rc=1
                    done
                    exit $rc
                '''
            }
            post { always { junit 'services/*/test-results.xml' } }
        }

        stage('Docker Images') {
            steps {
                script {
                    docker.withRegistry('', 'dockerhub-creds') {
                        for (s in env.SERVICES.split()) {
                            def img = docker.build("${env.REGISTRY}/microshop-${s}:${env.TAG}",
                                                   "--build-arg VERSION=${env.TAG} services/${s}")
                            img.push()          // <user>/microshop-<svc>:<build>-<commit>
                            img.push('latest')
                        }
                    }
                }
                sh 'docker images "$REGISTRY/microshop-*"'
            }
        }

        stage('Functional Tests (Selenium)') {
            steps {
                sh '''
                    rm -rf tests/functional/screenshots tests/functional/report.html tests/functional/results.xml
                    FRONTEND_PORT=5050 docker compose -p $FT --profile test up -d --no-build
                '''
                script {
                    docker.image('python:3.12-slim').inside("--network ${env.FT}_default -e APP_URL=http://frontend:5000 -e SELENIUM_URL=http://selenium:4444") {
                        sh '''
                            python -m venv /tmp/ft && /tmp/ft/bin/pip install -q -r tests/functional/requirements.txt
                            cd tests/functional
                            /tmp/ft/bin/python -m pytest -v --junitxml=results.xml --html=report.html --self-contained-html
                        '''
                    }
                }
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'tests/functional/results.xml'
                    publishHTML(target: [reportDir: 'tests/functional', reportFiles: 'report.html',
                                         reportName: 'Selenium Report', keepAll: true,
                                         alwaysLinkToLastBuild: true, allowMissing: true])
                    archiveArtifacts artifacts: 'tests/functional/screenshots/*.png', allowEmptyArchive: true
                    sh 'docker compose -p $FT --profile test logs --no-color > compose-logs.txt 2>&1 || true'
                    archiveArtifacts artifacts: 'compose-logs.txt', allowEmptyArchive: true
                    sh 'docker compose -p $FT --profile test down -v --remove-orphans || true'
                }
            }
        }

        stage('Deploy to Kubernetes') {
            steps {
                sh '''
                    kubectl config current-context
                    # put the real image names/tags into the manifests, then apply them in file order
                    for f in k8s/*.yaml; do
                        sed -e "s|DOCKERHUB_USER|$REGISTRY|g" -e "s|IMAGE_TAG|$TAG|g" "$f"; echo "---"
                    done | kubectl apply -f -
                    for d in postgres users orders frontend; do
                        kubectl -n $NS rollout status deployment/$d --timeout=300s
                    done
                    kubectl -n $NS get deploy,svc,pv,pvc,hpa,pods -o wide
                    curl -fsS --retry 10 --retry-delay 3 --retry-all-errors "http://$(minikube ip):30080/health"
                '''
            }
        }

        stage('Monitoring (Prometheus + Grafana)') {
            steps {
                sh '''
                    helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
                    helm upgrade --install mon prometheus-community/kube-prometheus-stack \
                        -n monitoring --create-namespace -f monitoring/values.yaml --wait --timeout 15m
                    kubectl apply -f monitoring/servicemonitor.yaml
                    kubectl -n monitoring create configmap microshop-dashboard \
                        --from-file=monitoring/microshop-dashboard.json --dry-run=client -o yaml \
                      | kubectl label --local -f - grafana_dashboard=1 -o yaml | kubectl apply -f -
                    kubectl -n monitoring get pods,svc
                    echo "Grafana    : http://$(minikube ip):30300  (read-only without login; admin password: kubectl -n monitoring get secret mon-grafana -o jsonpath='{.data.admin-password}' | base64 -d)"
                    echo "Prometheus : http://$(minikube ip):30090"
                '''
            }
        }

        stage('Cleanup') {
            when { expression { params.CLEANUP } }
            steps {
                echo "Cleanup starts in ${params.CLEANUP_DELAY_MINUTES} minutes: run the demos now (README.md > Demos)."
                sleep(time: Integer.parseInt(params.CLEANUP_DELAY_MINUTES), unit: 'MINUTES')
                sh '''
                    docker compose -p $FT --profile test down -v --remove-orphans || true
                    # only this app's containers/images; the Minikube node is itself a container and must stay
                    docker ps -aq --filter "name=$FT" | xargs -r docker rm -f
                    for s in $SERVICES; do
                        docker ps -aq --filter "ancestor=$REGISTRY/microshop-$s" | xargs -r docker rm -f
                    done
                    docker images -q --filter "reference=$REGISTRY/microshop-*" | sort -u | xargs -r docker rmi -f
                    kubectl delete namespace $NS --ignore-not-found --wait=true   # Deployments, Services, HPA, PVC, Secret
                    kubectl delete pv postgres-pv --ignore-not-found
                    # delete operator-managed objects while the operator still runs: if the operator goes
                    # first, their finalizers are never cleared and the namespace stays "Terminating" forever
                    kubectl -n monitoring delete prometheuses,servicemonitors --all --ignore-not-found --wait=true --timeout=120s || true
                    helm uninstall mon -n monitoring --wait --timeout 5m || true
                    kubectl delete namespace monitoring --ignore-not-found --timeout=180s || true
                    docker ps -a; docker images; kubectl get all -A | head -40
                '''
            }
        }
    }

    post {
        success { echo "Pipeline OK. Images: ${env.REGISTRY}/microshop-{users,orders,frontend}:${env.TAG}" }
        failure { echo 'Pipeline FAILED: later stages were skipped. See the red stage above.' }
    }
}
