#!/usr/bin/env bash
# Configures Jenkins after setup-ec2.sh, without the web setup wizard:
# plugins, the "microshop" pipeline job (Pipeline from SCM + GitHub webhook trigger),
# and a CSP setting so the Selenium HTML report renders.
# Usage: bash scripts/configure-jenkins.sh <github-repo-url>
set -euo pipefail
REPO=${1:?usage: $0 <github-repo-url>}
JH=/var/lib/jenkins
PLUGINS="workflow-aggregator git github docker-workflow junit htmlpublisher pipeline-stage-view"

wait_up() { until curl -s -o /dev/null http://localhost:8080/login; do sleep 5; done; }

echo "== Skip setup wizard (admin user from the first start stays), allow styled HTML reports"
sudo mkdir -p /etc/systemd/system/jenkins.service.d
sudo tee /etc/systemd/system/jenkins.service.d/override.conf >/dev/null <<'EOF'
[Service]
Environment="JAVA_OPTS=-Djava.awt.headless=true -Djenkins.install.runSetupWizard=false -Dhudson.model.DirectoryBrowserSupport.CSP="
EOF

echo "== Install plugins (with dependencies) from the update center"
sudo mkdir -p $JH/init.groovy.d
sudo tee $JH/init.groovy.d/install-plugins.groovy >/dev/null <<EOF
import jenkins.model.Jenkins
def j = Jenkins.get()
def missing = "$PLUGINS".split().findAll { !j.pluginManager.getPlugin(it) }
if (missing) {
  j.updateCenter.updateAllSites()
  j.pluginManager.install(missing, false).each { it.get() }
  println "Installed: " + missing
}
new File("$JH/plugins-done").text = "ok"
EOF
sudo chown -R jenkins:jenkins $JH/init.groovy.d
sudo rm -f $JH/plugins-done
sudo systemctl daemon-reload && sudo systemctl restart jenkins
until sudo test -f $JH/plugins-done; do sleep 5; done
sudo rm -f $JH/init.groovy.d/install-plugins.groovy

echo "== Create the pipeline job"
sudo mkdir -p $JH/jobs/microshop
sudo tee $JH/jobs/microshop/config.xml >/dev/null <<EOF
<?xml version='1.1' encoding='UTF-8'?>
<flow-definition plugin="workflow-job">
  <description>MicroShop CI/CD: GitHub -&gt; build -&gt; test -&gt; Docker -&gt; Selenium -&gt; Minikube -&gt; Prometheus/Grafana</description>
  <keepDependencies>false</keepDependencies>
  <properties>
    <com.coravy.hudson.plugins.github.GithubProjectProperty plugin="github">
      <projectUrl>${REPO%.git}/</projectUrl>
    </com.coravy.hudson.plugins.github.GithubProjectProperty>
    <org.jenkinsci.plugins.workflow.job.properties.PipelineTriggersJobProperty>
      <triggers>
        <com.cloudbees.jenkins.GitHubPushTrigger plugin="github"><spec></spec></com.cloudbees.jenkins.GitHubPushTrigger>
      </triggers>
    </org.jenkinsci.plugins.workflow.job.properties.PipelineTriggersJobProperty>
  </properties>
  <definition class="org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition" plugin="workflow-cps">
    <scm class="hudson.plugins.git.GitSCM" plugin="git">
      <configVersion>2</configVersion>
      <userRemoteConfigs><hudson.plugins.git.UserRemoteConfig><url>$REPO</url></hudson.plugins.git.UserRemoteConfig></userRemoteConfigs>
      <branches><hudson.plugins.git.BranchSpec><name>*/main</name></hudson.plugins.git.BranchSpec></branches>
      <extensions/>
    </scm>
    <scriptPath>Jenkinsfile</scriptPath>
    <lightweight>true</lightweight>
  </definition>
  <disabled>false</disabled>
</flow-definition>
EOF
sudo chown -R jenkins:jenkins $JH/jobs
sudo systemctl restart jenkins
wait_up
echo "== Check: anonymous access must be refused (security on)"
curl -s -o /dev/null -w "GET /job/microshop/ as anonymous -> HTTP %{http_code} (403 = secured)\n" http://localhost:8080/job/microshop/
sudo ls $JH/plugins | grep -E '^(git|github|docker-workflow|junit|htmlpublisher|workflow-aggregator|pipeline-stage-view)\.jpi$'
