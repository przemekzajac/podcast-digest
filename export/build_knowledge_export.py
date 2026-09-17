"""Build export/podcast-digest-knowledge-export.pdf: one PDF with everything the
digest system knows (prompt, config, rubric, gotchas, verification, source).

Usage:
    pip install markdown pygments
    python export/build_knowledge_export.py            # writes export.html next to it
    chromium --headless --no-sandbox --no-pdf-header-footer \
        --print-to-pdf=export/podcast-digest-knowledge-export.pdf export/export.html
"""
import datetime as dt, html, os, subprocess, sys, re
import markdown
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "digest"))
import config

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.dirname(os.path.abspath(__file__))
def rd(p): return open(os.path.join(REPO, p), encoding="utf-8").read()

commit = subprocess.check_output(["git", "-C", REPO, "rev-parse", "--short", "HEAD"], text=True).strip()
gitlog = subprocess.check_output(["git", "-C", REPO, "log", "--date=short", "--pretty=format:%h  %ad  %s"], text=True)
today = dt.date.today().isoformat()

def strip_frontmatter(s):
    return re.sub(r"\A---\n.*?\n---\n", "", s, flags=re.S)

def fix_indent(s):
    """Repo markdown nests lists with 3-space indents; python-markdown needs 4."""
    out = []
    for line in s.splitlines():
        m = re.match(r"^( +)(.*)$", line)
        if m and not line.startswith("    "):
            n = len(m.group(1))
            line = " " * (4 * ((n + 2) // 3)) + m.group(2)
        out.append(line)
    return "\n".join(out) + "\n"

def shows_table():
    rows = ["| # | Show | Lang | Source | YouTube handle | Channel ID | Title filter | Best-effort |",
            "|---|------|------|--------|----------------|------------|--------------|-------------|"]
    for i, s in enumerate(config.SHOWS, 1):
        rows.append(f"| {i} | {s['name']} | {s['lang'].upper()} | {s['source']} | `{s.get('handle','')}` | `{s['id']}` | "
                    f"{('`'+s['title_filter']+'`') if s.get('title_filter') else '—'} | {'yes' if s.get('best_effort') else 'no'} |")
    return "\n".join(rows)

md = f"""
# Podcast Weekly Digest — Knowledge Export

**Purpose of this document.** A complete, self-contained export of everything the
`podcast-digest` system knows: what it does, the exact operating procedure the AI
agent follows each week, the show list and relevance rubric, the hard-won
operational lessons about YouTube captions, the channel verification report, and
the full source code. It is written so that another assistant (e.g. a Grok bot)
can reproduce the workflow from this document alone.

| | |
|---|---|
| Source repository | `przemekzajac/podcast-digest` |
| Exported from commit | `{commit}` |
| Export date | {today} |
| Owner | Przemek Zając |

## Contents

1. What the system does
2. Operating procedure (the agent prompt)
3. Configuration: shows, window, thresholds
4. Relevance rubric (scoring)
5. Output format of the digest email
6. Operational lessons and gotchas
7. Environment and secrets
8. Channel verification report
9. Appendix A — full source code
10. Appendix B — git history

---

# 1. What the system does

{strip_frontmatter(rd("README.md")).replace("# Podcast Weekly Digest", "").strip()}

> **Note on the README above.** Its "Layout" and "Notes" lines still describe the
> older caption strategy (the `ios` player client and VTT cleaning). That was
> superseded in commit `86411d1`: captions are now fetched as **json3 via yt-dlp's
> default client** and the `ios` client must **not** be forced. Where the README
> and section 6 disagree, section 6 and the code in Appendix A are authoritative.

## Pipeline at a glance

1. **Discover** — for every configured show, read the YouTube RSS feed
   (`https://www.youtube.com/feeds/videos.xml?channel_id=…` or `?playlist_id=…`)
   to get video IDs, titles and accurate publish dates.
2. **Select** — keep only videos published in the last {config.WINDOW_DAYS} days; for
   parent-channel shows (AI + a16z, Odd Lots) additionally filter titles by regex.
   If a show's newest in-window item is a live/upcoming stream, skip the whole show.
3. **Download captions** — with `yt-dlp` in `json3` format, languages
   `en,en-orig,pl`, default player client, with client-rotation and 429 backoff.
   Videos shorter than {config.MIN_DURATION_SECONDS}s (Shorts / teasers) are dropped.
4. **Clean** — convert the caption track to de-duplicated plain prose and store it
   as `state/transcripts/<video_id>.txt`.
5. **Summarize & score** — the AI agent reads each transcript in full and writes a
   summary plus actionable insights, then assigns a 0–10 relevance score
   comparatively across the whole batch.
6. **Assemble & send** — one HTML email sorted by relevance, sent via the Resend
   API. Working files are deleted only after a successful send.

---

# 2. Operating procedure (the agent prompt)

These are the two instruction files the AI agent follows. They are the core
"knowledge" to port to another bot. Both are reproduced verbatim.

## 2.1 Skill definition — `.claude/skills/podcast-digest/SKILL.md`

> **Skill name:** `podcast-digest`
>
> **Trigger description:** Build and send Przemek's weekly podcast digest. Use when
> running the scheduled podcast digest Routine, or when asked to "run the podcast
> digest", build the weekly digest of new podcast episodes, or send the digest
> email. Pulls last-7-day YouTube episodes, summarizes + scores them, emails one
> digest sorted by relevance via Resend.

{fix_indent(strip_frontmatter(rd(".claude/skills/podcast-digest/SKILL.md"))).replace("# Podcast Weekly Digest", "### Podcast Weekly Digest (skill body)").replace("## Steps", "#### Steps")}

## 2.2 Routine instructions — `digest/ROUTINE.md`

{fix_indent(rd("digest/ROUTINE.md")).replace("# Weekly Podcast Digest — Routine Instructions", "### Weekly Podcast Digest — Routine Instructions").replace("## Steps", "#### Steps")}

---

# 3. Configuration: shows, window, thresholds

Source: `digest/config.py` (full file in Appendix A).

| Setting | Value | Meaning |
|---|---|---|
| `WINDOW_DAYS` | {config.WINDOW_DAYS} | Include episodes published in the last N days (RSS dates). |
| `MIN_DURATION_SECONDS` | {config.MIN_DURATION_SECONDS} | Anything shorter is treated as a Short / teaser clip and dropped. 180s sits in the natural gap between clip and episode lengths. |
| `TEST_SHOWS` | {", ".join(config.TEST_SHOWS)} | Shows used by `fetch.py --test` (manual debugging; build only, no send). |
| Caption languages | `en,en-orig,pl` | Requested from yt-dlp; transcript preference order en → en-orig → pl → anything. |
| `DIGEST_PACE` (env) | 15 s | Pause between caption downloads of the same show. |

## 3.1 Show list ({len(config.SHOWS)} shows)

{shows_table()}

Notes on the list:

- **Source** is `channel` (RSS by channel ID) or `playlist` (RSS by playlist ID). A
  `playlist_id`, when set, takes precedence over the channel feed. Currently both
  parent-channel shows have `playlist_id = None`.
- **AI + a16z** and **Odd Lots** have no dedicated channel. Episodes are picked
  out of the parent channel's feed (`@a16z`, `@BloombergPodcasts`) by title regex.
  They are marked *best-effort* and flagged as such in the coverage table.
- **Language** is the language in which the summary is written (EN or PL).
  Interest tags and the rubric stay in English.
- **Excluded shows:** The Logan Bartlett Show (`@TheLoganBartlettShow`, channel
  `UCugS0jD5IAdoqzjaNYzns7w`, dormant since 2025-09) and Business Breakdowns
  (`@joincolossus`, `UCfnHKTFEryHWyqr4Xjsjb3w`, no working dedicated channel) were
  dropped during verification. The a16z Crypto Show (`@a16zcrypto`) was verified
  but is not in the current config.

---

# 4. Relevance rubric (scoring)

Used verbatim by the agent in the score-normalization pass. Scores are assigned
**comparatively across the whole weekly batch** so they don't cluster; ties break
by recency.

```
{config.RUBRIC.rstrip()}
```

## 4.1 Summary and insight instructions (per episode)

- Work **from the full transcript only**, never from the video description.
- Write in the show's own language (EN or PL); keep interest tags in English.
- Produce a **3–5 sentence summary** of what the episode is actually about.
- Produce **Actionable insights** as bullets, most actionable first. Interest
  areas: AI/agent usage and Claude Code / Cowork examples; bull/bear calls on
  **named** public companies; product-management hacks; startups and new tech;
  Robinhood / Coinbase / brokers; equity and asset tokenization.
- If there is nothing actionable, write exactly "No standout actionable insights".
  Do not pad.
- Append each finished block to `podcast_digest_working.md` immediately so a
  crash can be resumed.

---

# 5. Output format of the digest email

**Subject line:** `Przemek Zając's Podcast Weekly Digest — {{date range}}`

**Section 1 — This week's signal.** The 3–5 highest-scoring episodes as
one-liners with their scores.

**Section 2 — Body.** Every episode across all shows, **sorted by score
descending** (not grouped by show). Each episode starts with this header line,
followed by the summary and the actionable-insights bullets:

```
**{{title}}** — *{{show}}* · {{duration}} · {{date}} · Relevance: {{n}}/10
```

**Section 3 — Footer coverage table.** One row per show with four columns:
number of new episodes · number summarized · number of Shorts dropped · skipped
reason, where the reason is one of "no new episode", "live stream, skipped", "captions unavailable". The two
best-effort title/playlist shows are marked.

**Delivery rules.**

- The digest is sent **every run**, even when little was found.
- Cleanup happens **only after a successful send**: delete
  `podcast_digest_working.md`, `state/transcripts/*`, and any `*.vtt` / `*.json3`.

---

# 6. Operational lessons and gotchas

These were learned the hard way across several runs and are encoded in the code
comments. Anyone re-implementing the pipeline should keep all of them.

## 6.1 YouTube captions with yt-dlp

- **Use yt-dlp's default player client** (it picks android_vr / tv and solves the
  JS challenge through `deno` + `yt-dlp-ejs`). Do **not** force `ios` or `web`:
  their caption formats now require a GVS/Subtitles PO token and get skipped.
- **Never use the `mweb` client** for caption decisions: it silently drops
  captions when no PO token is present, so it looks like "no captions".
- **Request the `json3` sub-format**, not `vtt`. `vtt` is served as m3u8
  fragments that 403 after the first fragment; `json3` is one complete request.
- **Never combine `--print` with the caption download.** `--print` implies
  `--simulate`, so subtitles are silently never written. Duration is derived from
  the json3 timings instead, and the title comes from the RSS feed.
- **Client rotation fallback:** `[default, tv, web_embedded]`, 3 rounds, with
  backoff of 20 s × 2^round between rounds when every client was bot-blocked.
- **Bot-blocking signatures** to detect: "Sign in to confirm", "HTTP Error 429",
  "Too Many Requests". Cloud IPs hit these intermittently; retry before
  concluding captions are unavailable.
- **Live/upcoming signatures:** "live event will begin", "This live event",
  "premieres in", "is live now" → status `live`.
- **Genuine no-captions signatures:** "has no subtitles", "has no automatic
  captions" → trust it, status `ok` with no files.
- **A JS runtime (`deno`) must be on PATH** or extraction is degraded. Install
  with `curl -fsSL https://deno.land/install.sh | sh`; the code adds
  `~/.deno/bin` to PATH automatically.
- Install with `pip install -U yt-dlp yt-dlp-ejs` at the start of every run;
  YouTube changes often and stale versions fail.

## 6.2 Dates and discovery

- **Accurate publish dates come from the RSS feed**, not from
  `yt-dlp --flat-playlist` (which returns NA for dates).
- Feed URL pattern: `https://www.youtube.com/feeds/videos.xml?channel_id=<id>`
  or `?playlist_id=<id>`. Parse Atom entries: `yt:videoId`, `title`, `published`.
- Channel feeds interleave Shorts / teaser clips (≤ ~80 s) with real episodes;
  drop anything under 180 s.

## 6.3 Selection rules

- Process each show newest-first. If the **newest in-window item is a live or
  upcoming stream, skip the entire show** and flag "live stream, skipped" (do
  not fall back to an older episode). A non-newest live item is just skipped.
- Shows with no in-window episode are recorded as "no new episode".
- Blocked or errored caption downloads are kept in `episodes.json` with a
  `status` of `blocked` / `error` and no transcript, so the coverage table can
  report "captions unavailable".

## 6.4 Transcript cleaning

- json3 auto-captions emit one event per caption line with word-level `segs`.
  Join the segs per event, collapse whitespace, drop empty events.
- Auto-captions roll up: an event often repeats the tail of the previous one.
  Two passes: drop exact immediate duplicates, then merge lines fully contained
  in their neighbour (keep the longer).
- The VTT cleaner (kept for compatibility) strips the WEBVTT header, `Kind:` /
  `Language:` / `NOTE` lines, timestamp lines, cue numbers and inline `<…>` tags.

## 6.5 Networking / environment

- **TLS behind an inspecting proxy:** yt-dlp ships its own certifi bundle; if
  the system CA bundle (`/etc/ssl/certs/ca-certificates.crt`) contains a
  "TLS Inspection CA" or "Egress Gateway CA" cert that certifi lacks, copy the
  system bundle over certifi's store, otherwise every request fails with SSL
  errors.
- **Resend behind an egress proxy:** some proxies 403 the default
  `Python-urllib/x.y` User-Agent. Send a normal UA (`podcast-digest/1.0`).
- Pace requests: 15 s between videos within a show (`DIGEST_PACE`), 3 s between
  client attempts.

## 6.6 Crash resilience

- Summaries are appended to `podcast_digest_working.md` one at a time so a
  crashed run can resume without re-reading transcripts.
- Transcripts stay on disk until the email is confirmed sent.
- `state/` (episodes.json, coverage.json, transcripts/) is ephemeral and
  git-ignored.

---

# 7. Environment and secrets

| Variable | Purpose |
|---|---|
| `RESEND_API_KEY` | Resend send-only API key. |
| `MAIL_FROM` | Sender address for the digest. |
| `MAIL_TO` | Recipient address for the digest. |
| `DIGEST_PACE` | Optional. Seconds to wait between videos (default 15). |

Runtime requirements: Python 3.10+, `yt-dlp`, `yt-dlp-ejs`, `certifi`, `deno` on
PATH. Send endpoint: `POST https://api.resend.com/emails` with
`Authorization: Bearer <key>` and JSON body `{{from, to:[…], subject, html, text?}}`.

Manual commands:

```bash
pip install -U yt-dlp yt-dlp-ejs
python digest/fetch.py --test            # 3 test shows, build only
python digest/fetch.py                   # all shows
python digest/fetch.py --shows "Bankless" "Empire" --window 14
python digest/send.py --subject "…" --html body.html [--text body.txt]
python digest/ytcommon.py state/transcripts/<id>.json3   # clean a caption file
```

Schedule: the Routine runs **weekly**, unattended, in a cloud Claude Code
environment where the three secrets above are provisioned.

---

# 8. Channel verification report

Reproduced verbatim from `verification_report.md` (run date 2026-05-30). It
documents how each channel handle was resolved and which ones had to be
corrected.

{rd("verification_report.md").replace("# Podcast YouTube Verification Report", "### Podcast YouTube Verification Report")}

---

# 9. Appendix A — full source code

"""

for path, lang in [("digest/config.py", "python"), ("digest/ytcommon.py", "python"),
                   ("digest/fetch.py", "python"), ("digest/send.py", "python"),
                   (".gitignore", "text")]:
    md += f"\n## `{path}`\n\n```{lang}\n{rd(path).rstrip()}\n```\n"

md += f"""
---

# 10. Appendix B — git history

```
{gitlog}
```
"""

body = markdown.markdown(md, extensions=["tables", "fenced_code", "codehilite", "toc"],
                         extension_configs={"codehilite": {"noclasses": False, "guess_lang": False}})

from pygments.formatters import HtmlFormatter
pyg_css = HtmlFormatter(style="friendly").get_style_defs(".codehilite")

css = """
@page { size: A4; margin: 18mm 16mm 20mm 16mm;
  @bottom-center { content: "Podcast Weekly Digest — Knowledge Export · page " counter(page) " of " counter(pages);
                   font-family: "DejaVu Sans", sans-serif; font-size: 8.5pt; color: #666; } }
html { font-size: 10.5pt; }
body { font-family: "DejaVu Sans", "Liberation Sans", sans-serif; color: #1a1a1a; line-height: 1.45; margin: 0; }
h1 { font-size: 20pt; margin: 0 0 8pt; padding-bottom: 4pt; border-bottom: 2px solid #2b4c7e; color: #2b4c7e; page-break-after: avoid; }
h1:not(:first-of-type) { page-break-before: always; }
h2 { font-size: 14.5pt; margin: 18pt 0 6pt; color: #2b4c7e; page-break-after: avoid; }
h3 { font-size: 12pt; margin: 14pt 0 4pt; page-break-after: avoid; }
h4 { font-size: 11pt; margin: 12pt 0 4pt; page-break-after: avoid; }
p, li { orphans: 3; widows: 3; }
ul { padding-left: 1.4em; } ol { padding-left: 2em; }
li { margin: 2pt 0; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.8pt; background: #f2f4f7; padding: 0 2px; border-radius: 2px; }
pre { font-family: "DejaVu Sans Mono", monospace; font-size: 8.2pt; line-height: 1.32; background: #f7f8fa; border: 1px solid #dde1e7;
      padding: 7pt 9pt; white-space: pre-wrap; word-wrap: break-word; overflow-wrap: anywhere; border-radius: 3px; }
pre code { background: none; padding: 0; font-size: inherit; }
.codehilite { background: #f7f8fa; }
.codehilite pre { margin: 0; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9pt; page-break-inside: auto; }
th, td { border: 1px solid #c9ced6; padding: 3pt 5pt; text-align: left; vertical-align: top; }
th { background: #e8edf5; font-weight: bold; }
tr { page-break-inside: avoid; }
blockquote { margin: 6pt 0; padding: 4pt 10pt; border-left: 3px solid #2b4c7e; background: #f4f7fb; }
hr { border: 0; border-top: 1px solid #ccc; margin: 14pt 0; }
"""
doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Podcast Weekly Digest — Knowledge Export</title>
<style>{css}\n{pyg_css}</style></head><body>{body}</body></html>"""
with open(os.path.join(OUT, "export.html"), "w", encoding="utf-8") as fh:
    fh.write(doc)
print("html written", len(doc))
