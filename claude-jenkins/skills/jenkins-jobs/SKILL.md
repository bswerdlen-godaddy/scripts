---
name: jenkins-jobs
description: List Jenkins jobs, folders and views. Use when the user asks what jobs exist, what is in a folder or view, or wants to find a job by name.
model: haiku
---

# Jenkins: list jobs

Run (no confirmation needed, read-only):

- `jenkins_cli list-jobs [VIEW_OR_FOLDER]` to list jobs. Without an argument the result is untested; try a view name if it is empty.
- `jenkins_cli get-view VIEW` to show a view's definition (summarize; do not dump XML).

To find a job by name, filter the listing with `rg -i NAME` after the pipe.

Will not do: create, delete, copy, enable or disable jobs, or change views. For those, give the user the command to run themselves or point to the Jenkins UI. Never delete.
