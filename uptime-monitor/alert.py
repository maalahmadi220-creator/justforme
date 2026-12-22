#!/usr/bin/env python3
"""Run the uptime check and turn the results into GitHub issues.

- Site down and no open alert issue  -> open one (GitHub notifies you).
- Site down and issue already open   -> do nothing (no spam).
- Site up and an alert issue is open -> comment "recovered" and close it.
- Warnings (slow, SSL expiring) only open issues when alert_level is "every".

Open issues are the state, so nothing has to be stored between runs.
Needs the gh CLI and GH_TOKEN (both present on GitHub Actions runners).
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHECK = os.path.join(ROOT, ".claude/skills/uptime-monitor/scripts/check.py")
CONFIG = os.path.join(HERE, "monitors.json")
LABEL = "uptime-alert"
MARK = "<!-- uptime-url: {} -->"


def gh(*args, input=None):
    r = subprocess.run(["gh", *args], capture_output=True, text=True, input=input)
    if r.returncode != 0:
        sys.exit(f"gh {' '.join(args)} failed: {r.stderr}")
    return r.stdout


def main():
    with open(CONFIG) as f:
        config = json.load(f)
    alert_level = config.get("alert_level", "serious")
    if not config.get("sites"):
        print("No sites in uptime-monitor/monitors.json yet: nothing to check.")
        return
    run = subprocess.run([sys.executable, CHECK, "--config", CONFIG,
                          "--state", "/tmp/uptime-state.json", "--json"],
                         capture_output=True, text=True)
    if run.returncode == 3:
        sys.exit(run.stderr)
    results = json.loads(run.stdout)["results"]

    subprocess.run(["gh", "label", "create", LABEL, "--color", "D93F0B",
                    "--description", "Opened by the uptime monitor"],
                   capture_output=True)
    issues = json.loads(gh("issue", "list", "--label", LABEL, "--state", "open",
                           "--limit", "200", "--json", "number,body"))
    open_by_url = {}
    for i in issues:
        for r in results:
            if MARK.format(r["url"]) in (i["body"] or ""):
                open_by_url[r["url"]] = i["number"]

    for r in results:
        alerting = r["status"] == "down" or (r["status"] == "warning" and alert_level == "every")
        number = open_by_url.get(r["url"])
        reasons = r["problems"] or r["warnings"]
        print(f"{r['status'].upper():8} {r['name']}: HTTP {r['http_status']}, "
              f"{r['response_ms']} ms {'; '.join(reasons)}")
        if alerting and number is None:
            kind = "DOWN" if r["status"] == "down" else "WARNING"
            body = (f"**{r['name']}** ({r['url']}) is **{kind}** as of {r['checked_at']}.\n\n"
                    + "".join(f"- {p}\n" for p in reasons)
                    + f"\nHTTP status: {r['http_status']}, response time: {r['response_ms']} ms\n\n"
                    "This issue closes by itself when the site recovers.\n\n"
                    + MARK.format(r["url"]))
            gh("issue", "create", "--title", f"{kind}: {r['name']}", "--label", LABEL,
               "--body-file", "-", input=body)
        elif not alerting and number is not None:
            gh("issue", "close", str(number), "--comment",
               f"RECOVERED at {r['checked_at']}: HTTP {r['http_status']}, "
               f"{r['response_ms']} ms.")


if __name__ == "__main__":
    main()
