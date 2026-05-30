# Podcast Weekly Digest

Weekly email digest of new podcast episodes (last 7 days) across a curated set
of YouTube podcast channels. For each new episode it pulls the full YouTube
transcript (auto/manual captions via `yt-dlp`), summarizes it, scores it for
relevance, assembles one email sorted by relevance, and sends it via Resend.

Designed to run unattended as a **weekly Claude Code Routine** in the cloud.

## Layout

| Path | Purpose |
|------|---------|
| `digest/config.py` | Show list (verified channel IDs), 7-day window, relevance rubric. |
| `digest/ytcommon.py` | TLS/certifi fix, RSS parsing, caption download (ios client + 429 backoff), VTT→text cleaning. |
| `digest/fetch.py` | Discover → select → download → clean. Writes `state/`. |
| `digest/send.py` | Send the assembled HTML via the Resend API. |
| `digest/ROUTINE.md` | The instruction prompt the weekly Routine follows. |
| `state/` | Ephemeral runtime output (gitignored): `episodes.json`, `coverage.json`, `transcripts/`. |

## Run

```bash
pip install -U yt-dlp                 # ensure current
python digest/fetch.py --test         # TEST MODE: 3 shows, build only
python digest/fetch.py                # full run (all configured shows)
```

Summarization/scoring is done by Claude (the Routine session) reading the
cleaned transcripts one at a time; see `digest/ROUTINE.md`.

## Environment

- `RESEND_API_KEY` — Resend send-only key.
- `MAIL_FROM` / `MAIL_TO` — sender / recipient.
- A JS runtime (`deno`) on PATH for `yt-dlp`.

## Notes

- Captions are listed/downloaded with the **ios** player client; the `mweb`
  client silently drops captions without a PO token and must not be used.
- Publish dates come from each channel/playlist RSS feed, not `--flat-playlist`.
- The Logan Bartlett Show (dormant) and Business Breakdowns (no working
  channel) were excluded during verification — see `verification_report.md`.
