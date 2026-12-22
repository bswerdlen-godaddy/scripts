---
name: jenkins-annotate
description: Mark a Jenkins build to keep forever, or set its description or display name. Use when the user asks to keep or pin a build, or to label or rename one. Requires the user's confirmation of the exact command first.
model: haiku
---

# Jenkins: annotate builds

Changes build metadata, so confirm first. Show the exact command and wait for the user's yes:

- `jenkins_cli keep-build JOB BUILD#`
- `jenkins_cli set-build-description JOB BUILD# "TEXT"`
- `jenkins_cli set-build-display-name JOB BUILD# "NAME"`

Pass the text inline and quoted. Do not use `=` or `-` to read from stdin; the hook blocks that.

Will not do: delete builds or purge history, or change job config. Never delete; give the user the command or point to the Jenkins UI.
