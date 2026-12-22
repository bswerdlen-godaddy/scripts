---
name: jenkins-rerun
description: Restart a Jenkins pipeline build from a stage. Use when the user asks to rerun from a stage. Replays go through the Jenkins UI. Requires the user's confirmation of the exact command first.
model: haiku
---

# Jenkins: rerun

Starts work, so confirm first.

- `jenkins_cli restart-from-stage -j JOB [-n BUILD] -s STAGE` (Declarative Pipelines only; omit `-n` for the last build).

Show the exact command and wait for the user's yes, run it only after, then watch with jenkins-status.

Will not do: replay a pipeline (`replay-pipeline` is blocked; point the user to the Jenkins UI) or edit a pipeline. Never delete.
