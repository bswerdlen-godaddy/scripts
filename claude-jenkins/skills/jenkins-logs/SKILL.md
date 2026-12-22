---
name: jenkins-logs
description: Read the tail of a Jenkins build's console log or the changes (commits) in builds. Use when the user asks why a build failed, wants the log, or what changed in a build.
model: haiku
---

# Jenkins: logs and changes

No confirmation needed, read-only.

- `jenkins_cli console JOB [BUILD] -n N` shows the last N lines (start with 100; BUILD is a number or `lastBuild`, `lastFailedBuild`).
- `jenkins_cli list-changes JOB RANGE` for the commits in a build; RANGE is `N`, `N,M` or `N-M`.

Use `-n`; the hook blocks `-f`. The `jenkins_cli` wrapper buffers output until the command exits, so following never streams. For an in-progress build, poll with the jenkins-status skill and re-read the tail.

Logs can contain secrets. Quote only the lines that matter, and do not write them to notes or tickets.

Will not do: follow mode, delete builds, purge history. For those, give the user the command or point to the Jenkins UI.
