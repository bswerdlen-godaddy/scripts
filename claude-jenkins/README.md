# claude-jenkins

A Claude Code plugin for guarded Jenkins operations. It reads jobs, status and logs freely, runs build, stop, rerun and annotate only after you confirm the exact command, and never deletes or changes configuration.

## Contents

- Agent `jenkins-operator` (haiku): the only agent. It follows the skills and is read-only unless it is handed your explicit yes.
- Eight skills (all `model: haiku`): `jenkins-jobs`, `jenkins-job-info`, `jenkins-status`, `jenkins-logs` (no confirmation); `jenkins-build`, `jenkins-stop`, `jenkins-rerun`, `jenkins-annotate` (confirm first).
- Hook [`hooks/allowlist.py`](hooks/allowlist.py), a PreToolUse hook on Bash that enforces the allow-list below. Tests: [`hooks/test_allowlist.py`](hooks/test_allowlist.py).

## Install

From a checkout of this repo, either load it for one session:

```
claude --plugin-dir /path/to/scripts/claude-jenkins
```

or add the `scripts` repo as a local marketplace (`.claude-plugin/marketplace.json` at the repo root) and install from it:

```
claude plugin marketplace add /path/to/scripts
claude plugin install claude-jenkins@bswerdlen-scripts
```

Check the manifest with `claude plugin validate scripts/claude-jenkins`. Skills appear as `/claude-jenkins:jenkins-status` and so on. Requires `python3` on PATH.

## Wrapper contract

- `jenkins_cli` is your existing shell function (see the Jenkins CLI notes in the vault). It reads the URL, user and token from `pass`, and runs the Jenkins CLI jar. The plugin never touches those entries.
- `jenkins_status` is a wrapper you provide. It must run `scripts/python/jenkins_status.py` with `JENKINS_URL`, `JENKINS_USER` and `JENKINS_API_TOKEN` injected for that process only. The plugin never sets, reads or prints those values, and no real values belong in this repo. The script is GET-only. Exit code 2 usually means the injection did not happen.

## Allow-list

Only these `jenkins_cli` subcommands pass the hook. Any option before the subcommand (`-s`, `-auth`, `-http`) is refused.

| Subcommand | Skill | Confirm |
|---|---|---|
| `list-jobs`, `get-view` | jenkins-jobs | no |
| `get-job` | jenkins-job-info | no |
| `console`, `list-changes` | jenkins-logs | no |
| `build` | jenkins-build | yes |
| `stop-builds`, `clear-queue` | jenkins-stop | yes |
| `restart-from-stage` | jenkins-rerun | yes |
| `keep-build`, `set-build-description`, `set-build-display-name` | jenkins-annotate | yes |
| `help`, `who-am-i`, `version` | any | no |

`jenkins_status` is allowed with `status`, `running`, `queue`, `stages` (optional `--json` first).

Extra refusals inside allowed subcommands: stdin of any kind into `jenkins_cli` (pipe, `<`, heredoc; `< /dev/null` is fine); `=` or `-` as the value of `set-build-description` and `set-build-display-name`; `console -f` and `build -f` (output is buffered, so they never stream); `build -s` (blocks, and an interrupt cancels the job; use `-w`).

The hook also refuses a command that uses `jenkins_cli` or `jenkins_status` together with `pass`, `gpg`, `env`, `printenv`, `JENKINS_*` variable names, `/proc/*/environ`, network or interpreter tools (curl, wget, nc, ssh, python and similar), or piping into a shell, `eval` or `xargs`. Direct `jenkins-cli.jar` use is refused. Commands that mention none of these names are not touched. A non-parseable command that mentions Jenkins is denied.

## Excluded, and why

Everything else is excluded:

- `delete-*`, `purge-job-history`: you have a standing rule of no deletes. The skills give you the command to run yourself or point to the UI.
- `create-*`, `update-*`, `copy-job`, `enable/disable-job`, `reload-job`, views, `apply-configuration`, `reload-*`: they change configuration.
- `groovy`, `groovysh`: arbitrary code on the controller.
- Credentials, plugin and node commands, `support`, `export-configuration`, `mail`, `session-id`: sensitive output or controller-wide impact.
- `restart`, `safe-restart`, `shutdown`, `safe-shutdown`, `quiet-down`: affect everyone.

## How to test

1. Hook unit tests, no Jenkins needed: `python3 -I hooks/test_allowlist.py` from this directory.
2. Dry run with skill-tester: have each skill produce the commands it would run for sample prompts, and check that confirm-first skills stop at the confirmation.
3. Live, read-only: `jenkins_cli who-am-i`, `jenkins-jobs`, `jenkins-job-info`, `jenkins-status`, `jenkins-logs` against a real job.
4. Live, generic script job: run `jenkins-build` on a harmless script job, watch it with `jenkins-status`, then read the process list from `jenkins-logs`.

## Caveats

- The `jenkins_cli` wrapper buffers output until the command exits. Streaming flags do nothing useful; poll with `jenkins-status`.
- Whether the wrapper forwards stdin to the Java process is unverified. `replay-pipeline` is not allowed (the CLI reads the script from stdin); replays go through the Jenkins UI.
- `jenkins_status stages` uses the wfapi, which needs the Pipeline Stage View plugin.
- Repeating `-p` for several parameters is unconfirmed in the CLI help.
- The hook is a lexical guard, not a sandbox. It cannot see through names built at run time without a Jenkins name in the text (for example `a=jenk; b=ins_cli; $a$b ...`, or decoding a string then piping it to a shell). It does not replace your permission settings; keep deny rules for destructive subcommands there too.
- Plugin agents cannot carry their own hooks or `permissionMode`, so the guard lives at plugin level and applies to all Bash calls while the plugin is enabled.
