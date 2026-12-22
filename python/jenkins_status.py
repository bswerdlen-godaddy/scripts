#!/usr/bin/env python3
"""Read-only Jenkins build status via the JSON API.

Credentials come only from the environment, so a wrapper can inject them at
run time. The script never prints, logs, or accepts them as arguments.

  JENKINS_URL        base URL, e.g. https://jenkins.example.com
  JENKINS_USER       user name
  JENKINS_API_TOKEN  API token

Only HTTP GET is issued. Nothing here can start, stop, change, or delete.

Usage:
  jenkins_status.py status JOB [--build N|last|lastSuccessful|lastFailed]
  jenkins_status.py running            # builds executing right now
  jenkins_status.py queue              # builds waiting in the queue
  jenkins_status.py stages JOB [--build N]   # pipeline stage view (wfapi)

JOB is a folder path such as `Virgo/audit-preflight` (no `/job/` segments).
Add --json for raw-ish JSON; the default is a short human summary.
Exit codes: 0 ok, 2 usage/config, 3 not found, 4 auth/permission, 5 other HTTP/network,
and for `status` only with --exit-code: 10 building, 11 failed/unstable/aborted.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime

BUILD_REFS = {"last": "lastBuild", "lastbuild": "lastBuild",
              "lastsuccessful": "lastSuccessfulBuild",
              "lastfailed": "lastFailedBuild",
              "laststable": "lastStableBuild"}

BUILD_TREE = ("number,displayName,description,result,building,timestamp,duration,"
              "estimatedDuration,url,queueId,inProgress,"
              "actions[parameters[name,value],causes[shortDescription]],"
              "executor[progress]")


class JenkinsError(Exception):
    def __init__(self, msg: str, code: int = 5):
        super().__init__(msg)
        self.code = code


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow redirects, so the Authorization header cannot leak."""

    def redirect_request(self, *a, **k):
        return None


def _config() -> tuple[str, str]:
    url = os.environ.get("JENKINS_URL", "").rstrip("/")
    user = os.environ.get("JENKINS_USER", "")
    token = os.environ.get("JENKINS_API_TOKEN", "")
    missing = [n for n, v in (("JENKINS_URL", url), ("JENKINS_USER", user),
                              ("JENKINS_API_TOKEN", token)) if not v]
    if missing:
        raise JenkinsError("missing environment: " + ", ".join(missing), 2)
    if not url.startswith(("http://", "https://")):
        raise JenkinsError("JENKINS_URL must start with http:// or https://", 2)
    auth = base64.b64encode(f"{user}:{token}".encode()).decode()
    return url, auth


def job_path(job: str) -> str:
    parts = [p for p in job.strip("/").split("/") if p]
    if not parts:
        raise JenkinsError("empty job name", 2)
    if any(p in (".", "..") for p in parts):
        raise JenkinsError("invalid job name", 2)
    return "".join("/job/" + urllib.parse.quote(p, safe="") for p in parts)


def get_json(path: str, tree: str | None = None) -> dict:
    base, auth = _config()
    url = base + path
    if tree:
        url += "?" + urllib.parse.urlencode({"tree": tree})
    req = urllib.request.Request(url, method="GET", headers={
        "Authorization": "Basic " + auth, "Accept": "application/json"})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise JenkinsError(f"not found: {path}", 3)
        if e.code in (401, 403):
            raise JenkinsError(f"HTTP {e.code}: authentication or permission denied", 4)
        if 300 <= e.code < 400:
            raise JenkinsError(f"HTTP {e.code}: redirect not followed (check JENKINS_URL)", 5)
        raise JenkinsError(f"HTTP {e.code} for {path}", 5)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        # Reason only; the request (and its headers) are never echoed.
        raise JenkinsError(f"request failed: {type(e).__name__}", 5)


def _ts(ms: int | None) -> str:
    if not ms:
        return "-"
    return datetime.fromtimestamp(ms / 1000, tz=UTC).strftime("%Y-%m-%d %H:%M:%SZ")


def _dur(ms: int | None) -> str:
    if ms is None:
        return "-"
    s = int(ms / 1000)
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return (f"{h}h" if h else "") + (f"{m}m" if h or m else "") + f"{s}s"


def _state(b: dict) -> str:
    if b.get("building"):
        return "RUNNING"
    return b.get("result") or "UNKNOWN"


def _params(b: dict) -> dict:
    out = {}
    for a in b.get("actions", []):
        for p in a.get("parameters", []) or []:
            n = p.get("name", "")
            # Parameter values can be secrets. Mask anything that looks sensitive.
            sens = any(w in n.lower() for w in ("pass", "secret", "token", "key", "cred"))
            out[n] = "***" if sens or "value" not in p else p["value"]
    return out


def build_ref(spec: str) -> str:
    if spec.isdigit():
        return spec
    ref = BUILD_REFS.get(spec.lower())
    if not ref:
        raise JenkinsError("--build must be a number, last, lastSuccessful, lastFailed, or lastStable", 2)
    return ref


def cmd_status(a: argparse.Namespace) -> int:
    jp = job_path(a.job)
    job = get_json(jp + "/api/json", "name,fullName,url,color,inQueue,buildable,"
                   "queueItem[why,inQueueSince],lastBuild[number],lastCompletedBuild[number]")
    try:
        b = get_json(f"{jp}/{build_ref(a.build)}/api/json", BUILD_TREE)
    except JenkinsError as e:
        if e.code != 3:
            raise
        b = None  # job exists but has no such build yet
    out = {
        "job": job.get("fullName") or a.job,
        "url": job.get("url"),
        "in_queue": bool(job.get("inQueue")),
        "queue_reason": (job.get("queueItem") or {}).get("why"),
        "build": None,
    }
    if b:
        out["build"] = {
            "number": b.get("number"),
            "state": _state(b),
            "building": bool(b.get("building")),
            "started": _ts(b.get("timestamp")),
            "duration": _dur(b.get("duration")) if not b.get("building") else None,
            "elapsed_estimate": _dur(b.get("estimatedDuration")),
            "progress_pct": (b.get("executor") or {}).get("progress"),
            "url": b.get("url"),
            "causes": [c.get("shortDescription") for x in b.get("actions", [])
                       for c in (x.get("causes") or [])],
            "parameters": _params(b),
            "description": b.get("description"),
        }
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"{out['job']}" + ("  [queued: %s]" % (out["queue_reason"] or "waiting") if out["in_queue"] else ""))
        if not b:
            print("  no matching build")
        else:
            x = out["build"]
            print(f"  #{x['number']}  {x['state']}  started {x['started']}"
                  + (f"  progress {x['progress_pct']}%" if x["building"] and x["progress_pct"] is not None
                     else f"  took {x['duration']}" if x["duration"] else ""))
            for c in x["causes"]:
                print(f"  cause: {c}")
            for k, v in x["parameters"].items():
                print(f"  param: {k}={v}")
            print(f"  {x['url']}")
    if a.exit_code and b:
        if b.get("building"):
            return 10
        if (b.get("result") or "") not in ("SUCCESS",):
            return 11
    return 0


def cmd_running(a: argparse.Namespace) -> int:
    d = get_json("/computer/api/json",
                 "computer[displayName,executors[currentExecutable[url,displayName,fullDisplayName,timestamp]],"
                 "oneOffExecutors[currentExecutable[url,fullDisplayName,timestamp]]]")
    rows = []
    for c in d.get("computer", []):
        for e in (c.get("executors") or []) + (c.get("oneOffExecutors") or []):
            x = e.get("currentExecutable")
            if x:
                rows.append({"node": c.get("displayName"), "build": x.get("fullDisplayName") or x.get("displayName"),
                             "started": _ts(x.get("timestamp")), "url": x.get("url")})
    if a.json:
        print(json.dumps(rows, indent=2))
    elif not rows:
        print("no builds running")
    else:
        for r in rows:
            print(f"{r['build']}  on {r['node']}  since {r['started']}\n  {r['url']}")
    return 0


def cmd_queue(a: argparse.Namespace) -> int:
    d = get_json("/queue/api/json", "items[id,why,inQueueSince,task[name,url],stuck,blocked]")
    rows = [{"id": i.get("id"), "job": (i.get("task") or {}).get("name"),
             "since": _ts(i.get("inQueueSince")), "why": i.get("why"),
             "stuck": i.get("stuck"), "blocked": i.get("blocked")} for i in d.get("items", [])]
    if a.json:
        print(json.dumps(rows, indent=2))
    elif not rows:
        print("queue is empty")
    else:
        for r in rows:
            print(f"#{r['id']} {r['job']}  since {r['since']}  {r['why'] or ''}")
    return 0


def cmd_stages(a: argparse.Namespace) -> int:
    jp = job_path(a.job)
    d = get_json(f"{jp}/{build_ref(a.build)}/wfapi/describe")
    stages = [{"name": s.get("name"), "status": s.get("status"), "duration": _dur(s.get("durationMillis"))}
              for s in d.get("stages", [])]
    if a.json:
        print(json.dumps({"status": d.get("status"), "stages": stages}, indent=2))
    else:
        print(f"{a.job}  {d.get('name', '')}  {d.get('status')}")
        for s in stages:
            print(f"  {s['status']:<12} {s['name']}  ({s['duration']})")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Read-only Jenkins build status (GET only).")
    p.add_argument("--json", action="store_true", help="JSON output")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status", help="state of a job's build")
    s.add_argument("job")
    s.add_argument("--build", default="last")
    s.add_argument("--exit-code", action="store_true", help="exit 10 if building, 11 if not SUCCESS")
    s.set_defaults(fn=cmd_status)
    sub.add_parser("running", help="builds executing now").set_defaults(fn=cmd_running)
    sub.add_parser("queue", help="builds waiting").set_defaults(fn=cmd_queue)
    t = sub.add_parser("stages", help="pipeline stages")
    t.add_argument("job")
    t.add_argument("--build", default="last")
    t.set_defaults(fn=cmd_stages)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except JenkinsError as e:
        print(f"error: {e}", file=sys.stderr)
        return e.code


if __name__ == "__main__":
    sys.exit(main())
