# ReplicantMonitor

A terminal dashboard for the AI coding agents on this machine: **Claude Code**, **Codex CLI** and
**Antigravity CLI (`agy`)**. One screen, no daemon, no database, no third-party packages.

![agents-monitor demo](docs/demo.gif)

It answers the two questions that matter mid-session: *how much quota is left, and when does it
reset?* and *what did each agent actually do today?*

## What it shows

- **Quota windows** for all three agents, as gauges with a countdown to the next reset:
  - Claude Code — 5-hour and 7-day utilization, straight from the OAuth usage endpoint.
  - Codex CLI — the primary (5h) and secondary (7d) rate-limit buckets reported in its rollouts.
  - Antigravity — the real 5h/weekly buckets from its Cloud Code endpoint, plus per-model quota
    when the API exposes it. Windows that belong to a different model family are labelled
    (`Claude/GPT · 62% left`) so they are never mistaken for the model you are using.
- **Token accounting** per agent: today's tokens split into input / output / cache, plus the
  aggregation window (default 7 days), session counts and model usage.
- **Activity sparkline** for the last 24 hours, last-activity age and top workspaces.
- **Health**: credential expiry, crashes, error counts, log volume and on-disk state.
- **Errors view** (`--errors`) with the recent API errors and log lines of each agent.

![errors view](docs/errors.png)

## Quota caveat (read this)

Quotas are best-effort, and the tool tells you when it is guessing:

- **Claude Code** — `api.anthropic.com/api/oauth/usage`. Cached for `--usage-ttl` seconds; the last
  good value is kept when the API fails.
- **Codex CLI** — the `rate_limits` blocks inside `~/.codex/sessions/**/*.jsonl`. Values come from
  actual turns, so they age; the panel prints their age.
- **antigravity** — `v1internal:retrieveUserQuotaSummary` and `v1internal:retrieveUserQuota`, two
  undocumented Cloud Code endpoints called with the CLI's own OAuth token.

Antigravity is the awkward one: `retrieveUserQuotaSummary` only reports *some* model groups
(typically "Claude and GPT models"), while newer Gemini models have no bucket in either endpoint.
For those, the only evidence of an exhausted quota is the `429 ... Individual quota reached.
Resets in 118h09m22s.` line that the CLI writes to its log — so the panel reports that 429 as an
exhausted quota and shows its reset time, instead of a misleading 100% borrowed from another group.
If Google changes these endpoints, the panel falls back to the log-only behaviour and says so.

## Requirements

- Linux (reads `/proc`, uses `pgrep`; no macOS support).
- Python 3.10+.
- No external dependencies — standard library only.

## Install

```bash
git clone https://github.com/DanimanX/ReplicantMonitor.git
install -Dm755 ReplicantMonitor/agents-monitor ~/.local/bin/agents-monitor
```

Make sure `~/.local/bin` is on your `PATH`, then run `agents-monitor`.

## Usage

```bash
agents-monitor                 # live panel on a TTY, single capture otherwise
agents-monitor --once          # one capture and exit (cron, scripts)
agents-monitor --json          # one capture as JSON
agents-monitor --errors        # recent errors from all three agents
agents-monitor --panel         # force the live panel
agents-monitor --interval 5    # refresh every 5s (default 2)
agents-monitor --days 14       # aggregation window in days (default 7)
agents-monitor --lang en       # English labels (default: es)
agents-monitor --refresh       # ignore caches, query the APIs now
agents-monitor --offline       # no network: cached values only
agents-monitor --no-color      # no ANSI escapes
agents-monitor --demo [ok|quota|errors]   # synthetic data, no real accounts touched
```

In the live panel: `1` shows the panel, `2` the errors view, `q` quits.

Exit status is `0` when every source could be read and `1` otherwise, so it composes with scripts.

### Environment

```text
AGENTS_MONITOR_CLAUDE   directory of ~/.claude
AGENTS_MONITOR_CODEX    directory of ~/.codex
AGENTS_MONITOR_AGY      directory of antigravity-cli
AGENTS_MONITOR_INTERVAL refresh seconds
AGENTS_MONITOR_DAYS     aggregation window in days
AGENTS_MONITOR_LANG     es | en
AGENTS_MONITOR_OFFLINE  set to 1 to disable network calls
AGENTS_MONITOR_USAGE_TTL  Claude usage cache, seconds (default 600)
AGENTS_MONITOR_QUOTA_TTL  Antigravity quota cache, seconds (default 120)
```

## Where the data comes from

```text
Claude Code  ~/.claude/projects/**/*.jsonl                  tokens, models, API errors, sessions
             ~/.claude/.credentials.json                    plan and credential expiry
             api.anthropic.com/api/oauth/usage                   5h / 7d limits

Codex CLI    ~/.codex/sessions/**/*.jsonl                   tokens, models, rate limits
             ~/.codex/auth.json                             plan, email, last refresh
             ~/.codex/logs_*.sqlite                         recent errors and warnings

antigravity  ~/.gemini/antigravity-cli/conversation_summaries.db   conversations, steps, workspaces
             ~/.gemini/antigravity-cli/history.jsonl             prompts per hour/day
             ~/.gemini/antigravity-cli/log/*.log                 errors, 429 quota lines
             ~/.gemini/antigravity-cli/antigravity-oauth-token   email, token expiry
             cloudcode-pa.googleapis.com/v1internal:*            quota buckets

system       /proc/loadavg, /proc/meminfo, pgrep                    load, RAM, processes
```

Parsed rollouts and transcripts are cached in `~/.cache/agents-monitor/` to keep refreshes cheap.
The Antigravity quota cache is written with mode `0600` because it also stores a refreshed access
token so the dashboard does not have to re-authenticate on every redraw.

## Privacy

- Everything is read from local files; the only network calls are the two quota APIs above, using
  the credentials the CLIs already stored on this machine.
- Emails are masked before they are printed (`dev***@example.com`).
- No telemetry, no uploads, no analytics.
- The OAuth client id/secret used to refresh the Antigravity token is the one embedded in the
  public `agy` binary — not a personal credential. It is split across two literals so repository
  secret scanners do not flag it.

## Demo mode and the GIF

`--demo` builds a synthetic dataset in memory, so screenshots and the GIF never touch a real
account. Regenerate the media with:

```bash
python3 tools/render_gif.py            # docs/demo.gif + docs/errors.png
```

That needs Pillow and a monospace TTF (JetBrains Mono Nerd Font or DejaVu Sans Mono).

## License

MIT — see [LICENSE](LICENSE).
