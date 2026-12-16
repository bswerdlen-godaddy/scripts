#!/usr/bin/env bash
# Install the Rust toolchain (rustup + cargo) for the current user on Ubuntu.
# No sudo for rustup itself; the C toolchain (build-essential) needs sudo via apt.
#
# Usage: install-cargo.sh [--yes] [--uninstall]
set -euo pipefail

YES=0
UNINSTALL=0
for arg in "$@"; do
  case "$arg" in
    -y|--yes) YES=1 ;;
    --uninstall) UNINSTALL=1 ;;
    -h|--help) sed -n '2,5p' "$0"; exit 0 ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

confirm() {
  [ "$YES" -eq 1 ] && return 0
  [ -t 0 ] || { echo "no TTY; re-run with --yes" >&2; exit 1; }
  read -r -p "$1 [y/N] " reply
  [[ "$reply" =~ ^[Yy]$ ]]
}

if [ "$UNINSTALL" -eq 1 ]; then
  command -v rustup >/dev/null 2>&1 || [ -x "$HOME/.cargo/bin/rustup" ] || { echo "rustup not installed"; exit 0; }
  confirm "Remove rustup, cargo and ~/.cargo, ~/.rustup?" || exit 1
  "${HOME}/.cargo/bin/rustup" self uninstall -y
  exit 0
fi

if [ -x "$HOME/.cargo/bin/cargo" ] || command -v cargo >/dev/null 2>&1; then
  echo "cargo already installed: $("$HOME/.cargo/bin/cargo" --version 2>/dev/null || cargo --version)"
  exit 0
fi

# cargo compiles C code for many crates; it needs a linker/compiler.
if ! command -v cc >/dev/null 2>&1; then
  echo "C compiler missing; need: sudo apt-get install -y build-essential"
  confirm "Run it now?" || exit 1
  sudo apt-get install -y build-essential
fi
command -v curl >/dev/null 2>&1 || { echo "curl required: sudo apt-get install -y curl" >&2; exit 1; }

confirm "Download and run the rustup installer from sh.rustup.rs (minimal profile, ~1 GB in ~/.cargo and ~/.rustup)?" || exit 1

# Download to a file first (not curl | sh) so it is inspectable and not run if truncated.
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl --proto '=https' --tlsv1.2 -fsSL https://sh.rustup.rs -o "$tmp/rustup-init.sh"
sh "$tmp/rustup-init.sh" -y --profile minimal --no-modify-path

echo
echo "Installed: $("$HOME/.cargo/bin/cargo" --version)"
echo "Add to your shell profile (not modified by this script):"
# shellcheck disable=SC2016  # literal $HOME is intended
echo '  export PATH="$HOME/.cargo/bin:$PATH"'
echo "Install crates with:  cargo install --locked <crate>"
