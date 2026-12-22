---
name: jenkins-status
description: Check Jenkins build state, running builds, the queue, or pipeline stages. Use when the user asks if a build passed or is still running, what is queued, or which stage a pipeline is in. Also the way to watch a build after jenkins-build.
model: haiku
---

# Jenkins: status

Use the user's `jenkins_status` wrapper (it injects the Jenkins URL, user and token; never handle credentials). No confirmation needed, read-only.

- `jenkins_status status JOB [--build N|last|lastSuccessful|lastFailed] [--exit-code]`
- `jenkins_status running`
- `jenkins_status queue`
- `jenkins_status stages JOB [--build N]` (needs the Pipeline Stage View plugin)
- `--json` goes before the subcommand, for example `jenkins_status --json status JOB`.

JOB is a folder path such as `Folder/job` (no `/job/` segments). Exit codes: 0 ok, 2 usage/config, 3 not found, 4 auth, 5 other; with `--exit-code` on status, 10 building, 11 failed/unstable/aborted. Exit 2 usually means the wrapper did not inject the environment; tell the user, do not set variables yourself.

To watch a build, poll `status` every 20 to 30 seconds. Summarize result, duration and stage.

Will not do: start, stop, or change anything.
