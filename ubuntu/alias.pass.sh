#!/usr/bin/env bash
#aignore

### SAFETY WRAPPERS ###
# Launch Claude Code with API key injected from pass (never stored on disk in settings.json)
claude() {
  local api_key
  api_key="$(pass show gd/claude/token)" || return 1
  ANTHROPIC_API_KEY="${api_key}" command claude "$@"
}

jenkins_cli() {
  # Adjust these pass paths to match the entries you create in your password store.
  # `head -n1` ensures only the first line is read if you store metadata on lower lines.
  # The jar only reads JENKINS_URL, JENKINS_USER_ID and JENKINS_API_TOKEN
  # (JENKINS_USERNAME/JENKINS_PASSWORD are ignored and give an anonymous session).
  # Secrets are scoped to the java process, not exported into the shell.
  local url user token output exit_code
  url="$(pass show gd/gpd/jenkins/url | head -n1)"
  user="$(pass show gd/gpd/jenkins/username | head -n1)"
  token="$(pass show gd/gpd/jenkins/token | head -n1)"

  if [ -z "$url" ] || [ -z "$user" ] || [ -z "$token" ]; then
    echo "Jenkins CLI error: failed to read url/username/token from pass." >&2
    return 1
  fi

  # Run without 'exec' and capture both stdout and stderr
  output=$(JENKINS_URL="$url" JENKINS_USER_ID="$user" JENKINS_API_TOKEN="$token" \
    java -jar "$HOME/tools/jenkins-cli/jenkins-cli.jar" -http "$@" 2>&1)
  exit_code=$?

  if [ $exit_code -ne 0 ]; then
    echo "Jenkins CLI error (exit code $exit_code):" >&2
    echo "$output" >&2
    return $exit_code
  fi

  echo "$output"
}
