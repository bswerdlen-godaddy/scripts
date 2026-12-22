---
name: jenkins-job-info
description: Summarize one Jenkins job's configuration (parameters, triggers, SCM, pipeline source, disabled state). Use when the user asks how a job is set up or what parameters it takes.
model: haiku
---

# Jenkins: job info

Run `jenkins_cli get-job JOB > ~/temp/claude/job-NAME.xml`, where NAME is the job path with `/` replaced by `_`, then read that file and summarize: type, description, disabled flag, parameters (name, type, default), triggers, SCM and branch, pipeline script path or inline script outline, and build discarder settings.

Never print raw XML. Redact in the summary: `authToken`, any credentials id, tokens, passwords, and secret-looking parameter defaults (show `[redacted]`). Tell the user the scratch file path and that it may hold sensitive values.

Will not do: change a job, or any config update, copy or delete. Give the user the command or point to the Jenkins UI.
