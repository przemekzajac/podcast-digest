---
name: podcast-digest
description: Build and send Przemek's weekly podcast digest. Use when running the scheduled podcast digest Routine, or when asked to "run the podcast digest", build the weekly digest of new podcast episodes, or send the digest email. Pulls last-7-day YouTube episodes, summarizes + scores them, emails one digest sorted by relevance via Resend.
---

# Podcast Weekly Digest

Produce a single email digest of podcast episodes published in the **last 7
days** across the channels in `digest/config.py`, sorted by relevance, and send
it via Resend. Runs unattended in a weekly Routine.

## Calibration gate (controls TEST vs FULL)

- If the file **`digest/CALIBRATED` is ABSENT → run in TEST MODE**: process only
  the 3 calibration shows, build the digest, and **print it in the session for
  review — DO NOT send any email**. End by stating the relevance scores and
  asking whether they feel too generous/harsh.
- If **`digest/CALIBRATED` exists → run the FULL pipeline** for all shows and
  **send** the email.
- Never create `digest/CALIBRATED` yourself — a human commits it once the rubric
  is approved. This keeps early scheduled runs safe (review-only) until then.

## Steps

1. **Setup**
   - `pip install -U yt-dlp yt-dlp-ejs`
   - Install deno if missing: `curl -fsSL https://deno.land/install.sh | sh`
     (the certifi/TLS fix runs automatically in `ytcommon.ensure_environment`).

2. **Fetch & transcribe** (deterministic helper)
   - TEST: `python digest/fetch.py --test`
   - FULL: `python digest/fetch.py`
   - Writes `state/episodes.json`, `state/coverage.json`, and
     `state/transcripts/<id>.txt`. Caption download rotates player clients
     (ios → web_embedded → tv → …; never mweb) with 429 backoff. Shows whose
     newest in-window item is a live/upcoming stream are skipped and flagged.

3. **Summarize & score** — for each episode in `state/episodes.json` that has a
   transcript, read the transcript file and produce, **from the full transcript
   only** (never the description), in the show's own language (EN/PL; keep
   interest tags in English):
   - a 3–5 sentence summary of what the episode is actually about;
   - **Actionable insights** — bullets, most actionable first (AI/agent &
     Claude Code/Cowork usage, bull/bear calls on NAMED public companies, PM
     hacks, startups & new tech, Robinhood / Coinbase / brokers, equity &
     asset tokenization). If none: "No standout actionable insights" — no padding.
   - Append each block to `podcast_digest_working.md` immediately (resumable).

4. **Score-normalization pass** — re-read the summaries and assign the 0–10
   score from `config.RUBRIC` **comparatively across the whole batch** (so scores
   don't cluster). Ties break by recency. Sort all episodes by score, desc.

5. **Assemble** an HTML email:
   - **This week's signal:** the 3–5 highest-scoring episodes as one-liners + scores.
   - **Body:** every episode across all shows, **sorted by relevance** (not
     grouped by show). Header per episode:
     `**{title}** — *{show}* · {duration} · {date} · Relevance: {n}/10`.
   - **Footer coverage table:** per show — # new · # summarized · skipped reason
     ("no new episode" / "live stream, skipped" / "captions unavailable");
     mark the two best-effort title/playlist shows.

6. **Deliver**
   - TEST MODE: print the assembled digest in the session. **Do not send.**
   - FULL MODE: `python digest/send.py --subject "Przemek Zając's Podcast Weekly
     Digest — {date range}" --html body.html` (uses MAIL_FROM/MAIL_TO env).

7. **Cleanup (FULL, only after a successful send):** delete
   `podcast_digest_working.md`, `state/transcripts/*`, and any `*.vtt`.

See `digest/ROUTINE.md` for the longer rationale.
