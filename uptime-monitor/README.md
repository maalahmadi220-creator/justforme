# Uptime monitor

Checks the sites in `uptime-monitor/monitors.json` every 5 minutes, around the clock, using GitHub Actions.

- **A site goes down:** a GitHub issue named `DOWN: <site>` is opened. GitHub notifies
  you by email and in the GitHub mobile app (turn on notifications for this repository:
  **Watch → All activity**, or at least **Issues**).
- **It comes back:** the issue is closed with a `RECOVERED` comment.
- **Still down:** nothing new is sent, so you are not spammed.

## Change the sites

Edit `uptime-monitor/monitors.json` (the push triggers an immediate check). Fields: `name`, `url`,
optional `expect_text` (a word that must be on the page), `expect_status`, `slow_ms`,
`timeout_seconds`, `ssl_warn_days`. Set `"alert_level": "every"` to also be alerted
for slow responses and SSL certificates expiring within `ssl_warn_days`.

## Run a check now

**Actions → Uptime monitor → Run workflow.**

## Notes

- GitHub can delay scheduled runs by a few minutes when it is busy.
- Private repositories get 2,000 free Actions minutes a month; every-5-minutes uses
  about 8,600. In a private repository change the cron in
  `.github/workflows/uptime.yml` to `*/30 * * * *` to stay free. Public repositories
  have no minute limit, but `monitors.json` is visible to everyone.
- In a public repository GitHub pauses scheduled workflows after 60 days with no
  commits; any commit re-enables them.
- The same checker is a Claude skill in `.claude/skills/uptime-monitor`: in Claude Code,
  ask "check my sites" for an on-demand report.
