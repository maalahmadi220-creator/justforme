#!/usr/bin/env python3
"""Uptime monitor: checks each site in monitors.json and reports what changed.

Usage:
  check.py [--config monitors.json] [--state state.json] [--all] [--json]

Exit codes: 0 = all up, 1 = at least one site down, 2 = only warnings
(slow, SSL expiring soon), 3 = bad config.

Uses only the Python standard library.
"""
import argparse
import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)

DEFAULTS = {
    "timeout_seconds": 10,
    "slow_ms": 3000,
    "expect_status": [200, 299],  # inclusive range
    "expect_text": None,
    "ssl_warn_days": 14,
    "method": "GET",
}


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ssl_days_left(host, port, timeout):
    ctx = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=timeout) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as s:
            cert = s.getpeercert()
    expires = datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z")
    return (expires.replace(tzinfo=timezone.utc) - datetime.now(timezone.utc)).days


def check(site, defaults):
    cfg = {**DEFAULTS, **defaults, **site}
    url = cfg["url"]
    result = {"name": cfg.get("name", url), "url": url, "checked_at": now_iso(),
              "status": "up", "problems": [], "warnings": []}
    lo, hi = cfg["expect_status"] if isinstance(cfg["expect_status"], list) else (cfg["expect_status"],) * 2
    req = urllib.request.Request(url, method=cfg["method"],
                                 headers={"User-Agent": "uptime-monitor/1.0"})
    start = time.monotonic()
    body = b""
    code = None
    try:
        with urllib.request.urlopen(req, timeout=cfg["timeout_seconds"]) as r:
            code = r.status
            if cfg["expect_text"]:
                body = r.read(2_000_000)
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:  # DNS, refused, timeout, TLS...
        reason = getattr(e, "reason", e)
        result["problems"].append(f"unreachable: {type(reason).__name__}: {reason}")
    ms = int((time.monotonic() - start) * 1000)
    result["http_status"] = code
    result["response_ms"] = ms

    if code is not None and not (lo <= code <= hi):
        result["problems"].append(f"HTTP {code} (expected {lo}-{hi})")
    if code is not None and cfg["expect_text"] and cfg["expect_text"].encode() not in body:
        result["problems"].append(f"expected text not found: {cfg['expect_text']!r}")
    if not result["problems"] and ms > cfg["slow_ms"]:
        result["warnings"].append(f"slow: {ms} ms (limit {cfg['slow_ms']} ms)")

    p = urlparse(url)
    if p.scheme == "https" and not result["problems"]:
        try:
            days = ssl_days_left(p.hostname, p.port or 443, cfg["timeout_seconds"])
            result["ssl_days_left"] = days
            if days < cfg["ssl_warn_days"]:
                result["warnings"].append(f"SSL certificate expires in {days} days")
        except Exception as e:
            result["warnings"].append(f"could not read SSL certificate: {e}")

    if result["problems"]:
        result["status"] = "down"
    elif result["warnings"]:
        result["status"] = "warning"
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(SKILL_DIR, "monitors.json"))
    ap.add_argument("--state", default=os.path.join(SKILL_DIR, "state.json"))
    ap.add_argument("--all", action="store_true", help="print every site, not only changes")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    a = ap.parse_args()

    try:
        with open(a.config) as f:
            config = json.load(f)
        sites = config["sites"]
        assert sites, "no sites listed"
    except Exception as e:
        print(f"Config error in {a.config}: {e}", file=sys.stderr)
        return 3
    defaults = config.get("defaults", {})
    alert_level = config.get("alert_level", "serious")  # serious | every

    state = {}
    if os.path.exists(a.state):
        try:
            with open(a.state) as f:
                state = json.load(f)
        except Exception:
            state = {}

    results, alerts = [], []
    for site in sites:
        r = check(site, defaults)
        prev = state.get(r["url"], {})
        prev_status = prev.get("status")
        if r["status"] == "down":
            r["down_since"] = prev.get("down_since") if prev_status == "down" else r["checked_at"]
        if prev_status != r["status"]:
            if r["status"] == "down":
                alerts.append(("DOWN", r))
            elif prev_status == "down":
                alerts.append(("RECOVERED", r))
            elif r["status"] == "warning" and alert_level == "every":
                alerts.append(("WARNING", r))
        history = prev.get("history", [])[-49:] + [
            {"t": r["checked_at"], "s": r["status"], "ms": r["response_ms"]}]
        state[r["url"]] = {**r, "history": history}
        results.append(r)

    with open(a.state, "w") as f:
        json.dump(state, f, indent=2)

    if a.json:
        print(json.dumps({"results": results,
                          "alerts": [{"kind": k, **r} for k, r in alerts]}, indent=2))
    else:
        for kind, r in alerts:
            detail = "; ".join(r["problems"] or r["warnings"]) or f"HTTP {r['http_status']}, {r['response_ms']} ms"
            print(f"[{kind}] {r['name']} ({r['url']}): {detail}")
        if a.all or not alerts:
            for r in results:
                icon = {"up": "OK  ", "warning": "WARN", "down": "DOWN"}[r["status"]]
                extra = "; ".join(r["problems"] + r["warnings"])
                print(f"{icon} {r['name']}: HTTP {r['http_status']}, {r['response_ms']} ms"
                      + (f" - {extra}" if extra else ""))

    if any(r["status"] == "down" for r in results):
        return 1
    if any(r["status"] == "warning" for r in results):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
