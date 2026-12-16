#!/usr/bin/env bash
# Ubuntu workstation setup. Runs each step in order and stops on the first failure.
#   1. apt update + upgrade
#   2. claude-tools sync (install enabled tools, including cargo when a tool
#      needs it, and apply their Claude permissions)
#
# Usage: setup.sh [--yes]   (--yes skips the claude-tools prompts)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
YES=()
for arg in "$@"; do
  case "$arg" in
    -y|--yes) YES=(--yes) ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

step() { printf '\n==> %s\n' "$*"; }

step "apt: update catalog and upgrade packages"
sudo apt-get update
sudo apt-get upgrade -y

# cargo install puts binaries (difft, watchexec) in ~/.cargo/bin, which claude-tools
# must be able to find to verify the install.
export PATH="$HOME/.cargo/bin:$PATH"

step "claude-tools sync"
"$HERE/claude-tools" sync "${YES[@]}"

step "done"
