"""Discover -> select -> download -> clean.

Writes:
  state/episodes.json   : selected episodes + metadata + transcript paths
  state/coverage.json   : per-show coverage (counts, skip reasons)
  state/transcripts/<id>.txt : cleaned transcript text (deleted after the
                               digest is sent; kept until then for resumable
                               re-runs).

Selection rules (from the spec):
  - Include episodes published in the last WINDOW_DAYS days (RSS dates).
  - If a show's newest in-window item is an upcoming/live stream, SKIP the
    whole show and flag it (do not fall back to an older episode).
  - Parent-channel shows are title-filtered (best-effort) when no dedicated
    playlist id is configured.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time

import config
import ytcommon

STATE = os.path.join(os.path.dirname(__file__), "..", "state")
TRANSCRIPTS = os.path.join(STATE, "transcripts")
PACE_SECONDS = int(os.environ.get("DIGEST_PACE", "15"))


def select_shows(only: list[str] | None) -> list[dict]:
    shows = config.SHOWS
    if only:
        wanted = set(only)
        shows = [s for s in shows if s["name"] in wanted]
    return shows


def window_cutoff(days: int) -> str:
    cut = dt.date.today() - dt.timedelta(days=days)
    return cut.strftime("%Y%m%d")


def run(only=None, window=None):
    ytcommon.ensure_environment()
    os.makedirs(TRANSCRIPTS, exist_ok=True)
    days = window or config.WINDOW_DAYS
    cutoff = window_cutoff(days)

    episodes = []
    coverage = []

    for show in select_shows(only):
        name = show["name"]
        source = "playlist" if show.get("playlist_id") else show["source"]
        ident = show.get("playlist_id") or show["id"]
        cov = {"show": name, "handle": show.get("handle"),
               "new": 0, "summarized": 0, "shorts": 0, "skipped": None,
               "best_effort": show.get("best_effort", False)}
        try:
            entries = ytcommon.fetch_feed(source, ident)
        except Exception as exc:  # network / parse
            cov["skipped"] = f"feed error: {exc}"
            coverage.append(cov)
            print(f"[{name}] FEED ERROR: {exc}", file=sys.stderr)
            continue

        # date window + optional title filter
        in_window = [e for e in entries if e["ts"] >= cutoff]
        tf = show.get("title_filter")
        if tf:
            rx = re.compile(tf)
            in_window = [e for e in in_window if rx.search(e["title"])]

        cov["new"] = len(in_window)
        if not in_window:
            cov["skipped"] = "no new episode"
            coverage.append(cov)
            print(f"[{name}] no new episode in last {days}d")
            continue

        # Process newest-first. Live-newest => skip whole show.
        first = True
        show_episodes = []
        skip_show = False
        for e in in_window:
            if not first:
                time.sleep(PACE_SECONDS)  # be gentle between videos
            res = ytcommon.download_captions(e["id"], TRANSCRIPTS)
            if first and res["status"] == "live":
                cov["skipped"] = "live stream, skipped"
                skip_show = True
                print(f"[{name}] newest is live -> skipping show")
                break
            first = False
            if res["status"] in ("blocked", "error"):
                print(f"[{name}] {e['id']} caption {res['status']}")
                show_episodes.append({**e, "show": name, "lang": show["lang"],
                                      "status": res["status"], "transcript": None,
                                      "duration": res.get("duration")})
                continue
            if res["status"] == "live":
                continue  # a non-newest live item; just skip it
            dur = res.get("duration")
            if dur is not None and dur < config.MIN_DURATION_SECONDS:
                cov["shorts"] += 1
                for f in res["files"].values():  # drop the caption files
                    try:
                        os.remove(f)
                    except OSError:
                        pass
                print(f"[{name}] {e['id']} short ({dur}s) -> skipped")
                continue
            lang, sub = ytcommon.pick_transcript(res["files"])
            transcript_path = None
            if sub:
                text = ytcommon.caption_to_text(sub)
                transcript_path = os.path.join(TRANSCRIPTS, f"{e['id']}.txt")
                with open(transcript_path, "w", encoding="utf-8") as fh:
                    fh.write(text)
                for f in res["files"].values():  # drop raw vtt, keep .txt
                    try:
                        os.remove(f)
                    except OSError:
                        pass
            show_episodes.append({
                **e, "show": name, "lang": show["lang"],
                "duration": res.get("duration"),
                "caption_lang": lang,
                "status": "ok" if transcript_path else "captions unavailable",
                "transcript": transcript_path,
            })

        if not skip_show:
            episodes.extend(show_episodes)
            cov["summarized"] = sum(1 for s in show_episodes if s["transcript"])
        coverage.append(cov)

    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "episodes.json"), "w") as fh:
        json.dump(episodes, fh, indent=2, ensure_ascii=False)
    with open(os.path.join(STATE, "coverage.json"), "w") as fh:
        json.dump(coverage, fh, indent=2, ensure_ascii=False)

    ok = sum(1 for e in episodes if e["transcript"])
    print(f"\nDONE: {ok} transcripts ready / {len(episodes)} episodes / "
          f"{len(coverage)} shows. State in {STATE}/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true",
                    help="process only TEST_SHOWS")
    ap.add_argument("--shows", nargs="*", help="explicit show names")
    ap.add_argument("--window", type=int, help="override window days")
    args = ap.parse_args()
    only = config.TEST_SHOWS if args.test else args.shows
    run(only=only, window=args.window)
