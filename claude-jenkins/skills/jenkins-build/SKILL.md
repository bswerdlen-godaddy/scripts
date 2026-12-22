---
name: jenkins-build
description: Start a Jenkins build, with parameters. Use when the user asks to run, trigger or kick off a job. Requires the user's confirmation of the exact command first.
model: haiku
---

# Jenkins: build

Starts work, so confirm first.

1. Show the exact command and wait for the user's yes:
   `jenkins_cli build JOB [-p KEY=VALUE]... -w`
   Repeating `-p` for several parameters is untested against this server; if it fails, say so and ask.
2. Only after a yes, run it. Use `-w` (return when the build starts) and not `-s` or `-f`; the hook blocks those, because the wrapper buffers output and an interrupt would cancel the job.
3. Then watch with the jenkins-status skill and read the log with the jenkins-logs skill.

Will not do: build without a yes, guess parameter values, or run deletes or config changes. Never delete; point to the Jenkins UI or give the user the command.
