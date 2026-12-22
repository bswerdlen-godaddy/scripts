---
name: jenkins-stop
description: Stop running Jenkins builds or clear the build queue. Use when the user asks to abort, cancel or stop a build, or to empty the queue. Requires the user's confirmation of the exact command first.
model: haiku
---

# Jenkins: stop and clear queue

Disruptive, so confirm first.

1. Check what is affected with the jenkins-status skill (`running`, `queue`).
2. Show the exact command and the impact, then wait for the user's yes:
   - `jenkins_cli stop-builds JOB` stops all running builds of that job (there is no per-build option).
   - `jenkins_cli clear-queue` removes every queued item for every user (no per-item option).
3. Only after a yes, run it, then re-check with jenkins-status.

Will not do: stop or clear without a yes, or any delete or purge. Never delete; point to the Jenkins UI or give the user the command.
