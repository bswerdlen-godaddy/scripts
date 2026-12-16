#!/usr/bin/env bash
# Ubuntu workstation setup. Runs each step in order and stops on the first failure.
#   1. apt update + upgrade
#   2. install-cargo.sh (rustup + cargo)
#   3. claude-tools sync (install enabled tools, apply Claude permissions)
#
# Usage: setup.sh [--yes]   (--yes skips the confirmation prompts of steps 2 and 3)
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

step "cargo"
"$HERE/install-cargo.sh" "${YES[@]}"

# cargo is not on PATH yet in this shell if it was just installed.
export PATH="$HOME/.cargo/bin:$PATH"

step "claude-tools sync"
"$HERE/claude-tools" sync "${YES[@]}"

step "done"
