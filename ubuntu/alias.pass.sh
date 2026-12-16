#!/usr/bin/env bash
#aignore

### SAFETY WRAPPERS ###
# Launch Claude Code with API key injected from pass (never stored on disk in settings.json)
claude() {
  local api_key
  api_key="$(pass show gd/claude/token)" || return 1
  ANTHROPIC_API_KEY="${api_key}" command claude "$@"
}

jenkins_cli(){
  # Adjust these pass paths to match the entries you create in your password store.
  # `head -n1` ensures only the first line is read if you store metadata on lower lines.
  export JENKINS_URL="$(pass show gd/gpd/jenkins/url | head -n1)"
  export JENKINS_USERNAME="$(pass show gd/gpd/jenkins/username | head -n1)"
  export JENKINS_PASSWORD="$(pass show gd/gpd/jenkins/token | head -n1)"

  local output
  local exit_code

  # Run without 'exec' and capture both stdout and stderr
  output=$(java -jar "$HOME/tools/jenkins-cli/jenkins-cli.jar" -http "$@" 2>&1)
  exit_code=$?

  if [ $exit_code -ne 0 ]; then
    echo "Jenkins CLI error (exit code $exit_code):" >&2
    echo "$output" >&2
    return $exit_code
  fi

  echo "$output"
}
