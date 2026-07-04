# Weekly Podcast Digest — Routine Instructions

This file is the prompt the **weekly Claude Code Routine** follows. The Routine
runs in the cloud environment where `RESEND_API_KEY`, `MAIL_FROM`, and
`MAIL_TO` are provisioned.

## Steps

1. **Setup**
   - `pip install -U yt-dlp`
   - Ensure a JS runtime: install deno if missing (`curl -fsSL https://deno.land/install.sh | sh`).
   - The TLS/certifi fix is applied automatically by `ytcommon.ensure_environment()`.

2. **Fetch & transcribe** (deterministic)
   - Run `python digest/fetch.py` — processes all configured shows.
   - This selects episodes published in the last 7 days, downloads `en,en-orig,pl`
     captions in the **json3** format via yt-dlp's **default** player client
     (which solves the JS challenge with deno + yt-dlp-ejs; with 429 backoff and
     a tv/web_embedded fallback), cleans them to plain text, and writes
     `state/episodes.json`, `state/coverage.json`, and `state/transcripts/<id>.txt`.
   - Caption gotchas baked in (YouTube tightened PO-token rules): do not force
     `ios`/`web` clients or the `vtt` format (formats get skipped / m3u8 403s),
     and never pass `--print` alongside the caption download (it implies
     `--simulate` and silently writes nothing). Duration comes from the json3
     timings.
   - Skip rules: a show whose newest in-window item is a live/upcoming stream is
     skipped entirely and flagged; videos shorter than `MIN_DURATION_SECONDS`
     (Shorts / teaser clips) are dropped. Shows with no in-window episode are noted.

3. **Summarize & score** (Claude, one transcript at a time)
   - For each episode in `state/episodes.json` with a transcript, read the
     transcript file and produce, **from the full transcript only** (never the
     description):
       - a 3–5 sentence summary of what the episode is actually about, in the
         show's own language (EN or PL; keep interest tags in English);
       - an "Actionable insights" bullet list, most-actionable first (AI/agent
         usage, Claude Code/Cowork examples, bull/bear calls on named
         companies, PM hacks, startups & new tech, Robinhood / tokenization).
         If none: "No standout actionable insights" — do not pad.
   - Append each block to `podcast_digest_working.md` immediately
     (crash-resilience). Do NOT delete transcripts yet.

4. **Score-normalization pass** (calibration)
   - After all summaries exist, re-read the summaries only and assign the
     0–10 relevance score per `config.RUBRIC`, applied **comparatively across
     the whole batch** so scores don't cluster. Ties break by recency.

5. **Assemble & send**
   - Build an HTML email:
       - **This week's signal:** the 3–5 highest-scoring episodes as one-liners
         with scores.
       - **Body:** every episode across all shows **sorted by score (desc)**,
         not grouped by show. Header line per episode:
         `**{title}** — *{show}* · {duration} · {date} · Relevance: {n}/10`.
       - **Footer coverage table:** one row per show — # new · # summarized ·
         # shorts dropped · skipped reason ("no new episode" / "live stream,
         skipped" / "captions unavailable"); mark the two best-effort
         title/playlist shows.
   - Send via `python digest/send.py --subject "Przemek Zając's Podcast Weekly
     Digest — {date range}" --html body.html`.

6. **Cleanup (only after a successful send)**
   - Delete `podcast_digest_working.md`, `state/transcripts/*`, and any
     `*.vtt` / `*.json3`.

The run sends the digest every time. `digest/fetch.py --test` (3 shows, build
only) remains available for manual debugging but is not used by the Routine.
