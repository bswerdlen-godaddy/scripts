# claude-tools

Enable or disable CLI tools for Claude Code from one JSON registry. For each tool it keeps the installed binary, an optional symlink in the per-user bin directory (`LOCAL_BIN` in the script), and the tool's Claude permission rules in `~/.claude/settings.json` in step with the registry's `enabled` flag.

Python 3 standard library only. No dependencies.

## Usage

```
./claude-tools list                       # installed / enabled / permissions / symlink state
./claude-tools status                     # exit 1 if machine or settings drift from the registry
./claude-tools enable tokei               # install if needed, link, add permissions
./claude-tools disable tokei              # remove script-added permissions, uninstall
./claude-tools sync                       # apply the registry's enabled flags (never uninstalls)
```

Flags go after the command. Tools can be named by `name`, binary (`rg`), or symlink (`fd`).

| Flag | Meaning |
|---|---|
| `--dry-run` | Print the plan, install/uninstall commands, and diffs. Writes nothing and runs nothing. |
| `--yes`, `-y` | Do not ask before installing or uninstalling. Without a terminal, install/uninstall is refused unless this is given. |
| `--no-install` | Touch only permissions and the `enabled` flag. No install, link, or uninstall. |
| `--keep-installed` | `disable`: remove permissions but leave the tool installed. |
| `--config PATH` | Registry (default: `claude-tools.json` next to the script). |
| `--settings PATH` | Claude settings (default: `~/.claude/settings.json`). |

Exit codes: `0` ok, `1` failure or drift, `2` usage (unknown tool), `130` interrupted.

## Registry schema (`claude-tools.json`)

```json
{
  "version": 1,
  "tools": [
    {
      "name": "fd",
      "binary": "fdfind",
      "check": ["fdfind", "--version"],
      "symlink": {"name": "fd", "target": "fdfind"},
      "description": "Fast file finder.",
      "rationale": "Why the permissions are what they are.",
      "install": [["sudo", "apt-get", "install", "-y", "fd-find"]],
      "install_note": "optional, shown when there is no automatic install",
      "uninstall": [["sudo", "apt-get", "remove", "-y", "fd-find"]],
      "enabled": false,
      "permissions": {
        "allow": [],
        "ask": ["Bash(fd *)"],
        "deny": ["Bash(fd *-x*)", "Bash(fd *-X*)", "Bash(fd *--exec*)"]
      }
    }
  ]
}
```

- `binary`: the executable that must be on `PATH` after install. Used for the installed check.
- `check`: argv run to confirm the tool works, or `null` to check `PATH` only.
- `symlink` (optional): creates `<LOCAL_BIN>/<name>` pointing at `which(<target>)`. Only created if the link path is free.
- `install` / `uninstall`: lists of argv arrays, run without a shell. `sudo` appears only in apt commands.
- `enabled`: written by the script. Edit it by hand only if you know what the machine state is.
- `permissions`: Claude permission strings, e.g. `Bash(tokei *)`.
- The script adds `state` (what it added or created) to each tool. It is pruned when empty. Do not edit it by hand.

## Safety notes

- **settings.json**: parsed before any change; the script refuses to write if it does not parse. Other keys are never touched. Writes go to a temp file that is then renamed over the original (atomic). Before each write, `settings.json.bak.<timestamp>` is created; only the 5 newest are kept. Symlinked settings files are written at their real path.
- **Ownership**: the script only removes rules it added (recorded in `state`). A rule that was already in settings.json before `enable` is never removed by `disable`. A rule needed by another enabled tool is handed to that tool instead of being removed.
- **Conflicts**: a rule is not added to a list if the identical string is already in another list (for example an `ask` rule that is already `allow`). The script reports it and skips it.
- **Symlinks**: `disable` removes a symlink only if the script created it.
- **Install and uninstall** show their commands first and ask for confirmation unless `--yes`.
- **sync never uninstalls**. Use `disable` to uninstall.
- Partial failures (for example install succeeded but the settings write failed) are reported; run `status` to see what is out of sync.

## Adding a tool

1. Append an entry to `tools` in `claude-tools.json` with `"enabled": false`.
2. Choose `permissions` by policy: read-only tools go in `allow`. Anything that can run commands or write files goes in `ask`, with `deny` for the dangerous flags. Never add an `allow` rule for a tool that executes or writes.
3. Run `./claude-tools list` to check that it parses, then `./claude-tools enable <name> --dry-run`.

## Tests

No test suite is shipped. The checks used during drafting were: `enable`/`disable` round trip against a copy of settings.json (byte-identical afterwards), double enable (no change, no backup), shared rules across two tools, conflicting list skip, corrupt JSON refusal, backup pruning, and `--dry-run` not writing.
