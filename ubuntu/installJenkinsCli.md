# Jenkins CLI Setup & Configuration Guide (Ubuntu 26.04)

This guide covers downloading, installing, and configuring the **Jenkins CLI** on Ubuntu 26.04, including trusting an internal corporate SSL certificate and using `pass` for secure API token retrieval.

## 1. Install Java & Download the CLI

Install the headless Java runtime and download `jenkins-cli.jar` directly from your Jenkins controller (using `-k` during download if the internal certificate is not yet trusted by `curl`):

```bash
sudo apt update && sudo apt install -y default-jre-headless

mkdir -p "$HOME/tools/jenkins-cli"
curl -fsSLk "https://jenkins.prod.gpd.int.gdcorp.tools/jnlpJars/jenkins-cli.jar" \
  -o "$HOME/tools/jenkins-cli/jenkins-cli.jar"
```

## 2. Trust the Internal SSL Certificate

Extract the server certificate and import it into Ubuntu's system Java truststore (`/etc/ssl/certs/java/cacerts`, default password `changeit`) so Java trusts your internal domain without disabling certificate checks:

```bash
openssl s_client -showcerts -connect jenkins.prod.gpd.int.gdcorp.tools:443 </dev/null 2>/dev/null \
  | openssl x509 -outform PEM > /tmp/jenkins-ca.pem

sudo keytool -importcert -noprompt -trustcacerts \
  -alias jenkins-corp-ca \
  -file /tmp/jenkins-ca.pem \
  -keystore /etc/ssl/certs/java/cacerts \
  -storepass changeit

rm /tmp/jenkins-ca.pem
```

## 3. Store Your API Token in `pass`

Generate an API token in the Jenkins web UI (**Your Username > Configure > API Token**), then store it in `pass`:

```bash
pass insert jenkins/api-token
```

## 4. Add Environment Variables & Wrapper Function

Add the following to your `~/.bashrc` (or `~/.zshrc`). This configuration:
* Sets your `JENKINS_URL` (with `https://`) and `JENKINS_USER_ID`.
* Fetches your API token dynamically from `pass` at runtime so it is not stored in plaintext in your environment.
* Forces `-http` transport to bypass WebSocket handshake blocks on corporate reverse proxies.
* Captures errors cleanly without using `exec` so your terminal session stays open if a command fails.

```bash
export JENKINS_URL="https://jenkins.prod.gpd.int.gdcorp.tools/"
export JENKINS_USER_ID="your-username"

jenkins-cli() {
    local output
    local exit_code
    local token

    # Fetch the API token from pass
    if ! token=$(pass show jenkins/api-token 2>/dev/null); then
        echo "Jenkins CLI error: Failed to retrieve API token from pass." >&2
        return 1
    fi

    # Run via HTTP transport without 'exec' so the shell stays open on error
    output=$(JENKINS_API_TOKEN="$token" java -jar "$HOME/tools/jenkins-cli/jenkins-cli.jar" -http "$@" 2>&1)
    exit_code=$?

    if [ $exit_code -ne 0 ]; then
        echo "Jenkins CLI error (exit code $exit_code):" >&2
        echo "$output" >&2
        return $exit_code
    fi

    echo "$output"
}
```

Reload your shell configuration and verify authentication:

```bash
source ~/.bashrc
jenkins-cli who-am-i
```

## Key Troubleshooting Takeaways

* **Avoid `exec` in shell functions:** Using `exec` replaces your interactive terminal process with Java, closing your session when Java exits.
* **Include `https://`:** Java's URL parser requires an explicit protocol scheme in `JENKINS_URL`.
* **Use `-http`:** Bypasses WebSocket handshake failures (`DeploymentException: Connection failed`) caused by corporate reverse proxies or load balancers.

## References & Documentation

* [Official Jenkins CLI Documentation](https://www.jenkins.io/doc/book/managing/cli/)
* [How to Install Java on Ubuntu 26.04 (Linuxize)](https://linuxize.com/post/install-java-on-ubuntu-26-04/)
* [avivsinai/jenkins-cli (Standalone Go Alternative)](https://github.com/avivsinai/jenkins-cli)
* [jenkins-zh/jenkins-cli (Standalone Alternative)](https://github.com/jenkins-zh/jenkins-cli)
