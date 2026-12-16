#!/usr/bin/env bash
#aignore

### SAFETY WRAPPERS ###
# Launch Claude Code with API key injected from pass (never stored on disk in settings.json)
claude() {
  local api_key
  api_key="$(pass show gd/claude/token)" || return 1
  ANTHROPIC_API_KEY="${api_key}" command claude "$@"
}

# Launch Jenkins MCP server with API key injected from pass
mcp_jenkins() {
  # Adjust these pass paths to match the entries you create in your password store.
  # `head -n1` ensures only the first line is read if you store metadata on lower lines.
  export JENKINS_URL="$(pass show gd/gpd/jenkins/url | head -n1)"
  export JENKINS_USERNAME="$(pass show gd/gpd/jenkins/username | head -n1)"
  export JENKINS_PASSWORD="$(pass show gd/gpd/jenkins/token | head -n1)"

  # Optional: uncomment if your Jenkins instance uses a self-signed internal cert
  # export JENKINS_VERIFY_SSL="false"

  # Replace the shell process with mcp-jenkins so stdio JSON-RPC framing stays intact
  # Pass "$@" through so you can add flags like `--read-only` from Claude's config
  exec uvx mcp-jenkins "$@"
}
