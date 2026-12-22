---
name: uptime-monitor
description: Check whether the user's websites, apps and APIs are up, how fast they answer, and whether their SSL certificates are about to expire, and alert the user the moment one goes down or recovers, before a customer has to report it. Use for "is my site down", "check my app", "monitor my API", "uptime", "health check", "alert me if the site breaks", "add/remove a URL to monitoring", or a recurring monitoring loop.
---

# Uptime monitor

Find problems with the user's sites before their customers do. A Python script
(standard library only) checks every URL in `monitors.json`, compares the result
with the last run in `state.json`, and reports only what changed:
**DOWN**, **RECOVERED**, or (with `alert_level: "every"`) **WARNING**.

Paths below are relative to this skill's folder (the folder holding this file).

## 1. Set up the list of sites (first run only)

If `monitors.json` does not exist:
1. Ask the user which URLs to watch, unless they already said. For each one, ask
   whether a word must appear on the page (e.g. `"ok"` on a health endpoint);
   that is optional.
2. Copy `monitors.example.json` to `monitors.json` and replace the sites.

Fields per site (any of them can also go in `defaults`):

| Field | Default | Meaning |
|---|---|---|
| `name` | the URL | Label in alerts |
| `url` | required | Address to check |
| `expect_status` | `[200, 299]` | Range of HTTP codes that count as up |
| `expect_text` | none | Text that must be in the response body |
| `slow_ms` | `3000` | Slower than this is a warning |
| `timeout_seconds` | `10` | Longer than this counts as down |
| `ssl_warn_days` | `14` | Warn when the certificate expires sooner |
| `method` | `GET` | HTTP method |

Top level `alert_level`: `"serious"` (default) alerts only on down and recovered;
`"every"` also alerts on slow responses and expiring certificates.

To add or remove a site later, edit `monitors.json` and show the user the new list.

## 2. Run a check

```bash
python3 scripts/check.py            # changes only (prints a summary if nothing changed)
python3 scripts/check.py --all      # every site, every time
python3 scripts/check.py --json     # structured output
```

Exit code: `0` all up, `1` something is down, `2` warnings only, `3` bad config.

## 3. Report to the user

- **Something is DOWN:** lead with it. Name the site, the URL, the reason the
  script gave (HTTP code, timeout, DNS failure, missing text) and since when
  (`down_since` in `--json`). Then help diagnose it:
  - `unreachable: ... Name or service not known` → DNS: domain expired or record removed.
  - `Connection refused` / timeout → server or process stopped, firewall, or host outage.
  - HTTP 5xx → the app is crashing: check its logs or the last deploy.
  - HTTP 4xx on a page that used to work → a route was removed, or auth changed.
  - expected text missing → the page loads but shows an error or a blank page.
  If the user's code is available in this session, offer to look for the cause.
- **RECOVERED:** say so, and how long it was down if known.
- **All up:** one line, e.g. "All 3 sites are up (slowest: API, 840 ms)."
- **Warnings:** mention slow responses and certificates expiring within the limit.

Never claim a site is down for the world from one failure alone if this machine's
network may be the cause: if *every* site fails with the same network error,
say that this machine's connection may be the problem, and retry once.

## 4. Alerts and recurring monitoring

When the user wants to be alerted automatically:
- **Inside an open session:** use the `/loop` skill, e.g.
  `/loop 5m run the uptime-monitor skill and alert me on any change`.
  On each run, report only alerts; stay quiet when nothing changed.
- **Phone notification:** if a push-notification tool is available
  (e.g. `PushNotification`), send one for every DOWN and RECOVERED alert, with
  the site name and reason in one short line.
- **Scheduled checks without an open session:** offer a scheduled task (hourly at
  most frequent) that runs this skill and notifies the user on changes.
- **Email / Slack / webhook:** only if the user has a connector or tool for it;
  never invent credentials. Otherwise tell them what they would need to add.

`state.json` keeps the last result and the last 50 checks per site, so you can
answer "how has the site been doing?" with uptime % and average response time.
Delete it to reset history.
