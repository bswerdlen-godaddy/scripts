#!/usr/bin/env bash

# Absolute path to the directory containing this script
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

alias ccu='npx --yes ccusage@latest claude'

gh_clone() {
  local repo="$1"

  # Ensure an argument in the 'owner/repo' format is provided
  if [[ -z "$repo" || "$repo" != */* ]]; then
    echo "Usage: gh_clone <owner>/<repo>" >&2
    return 1
  fi

  local target_dir="$HOME/dev/github/$repo"

  # Create parent directories (e.g., $HOME/dev/github/lanbaoshen)
  mkdir -p "$(dirname "$target_dir")"

  # Clone the repository into the target path
  gh repo clone "$repo" "$target_dir"
}

. "${SCRIPT_DIR}/alias.pass.sh"