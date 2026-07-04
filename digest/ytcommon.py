"""Shared helpers: TLS fix, RSS parsing, caption download (ios client +
backoff), and VTT-to-text cleaning.

Lessons baked in from the verification run:
- yt-dlp ships its own certifi bundle; behind a TLS-inspecting proxy we must
  point it at the system CA bundle or every request fails with SSL errors.
- The `ios` player client lists & downloads captions even when the default /
  web / mweb clients are bot-blocked. `mweb` silently DROPS captions without a
  PO token -> never use it for caption decisions.
- A JS runtime (deno) must be on PATH or extraction is degraded.
- Cloud IPs get intermittent HTTP 429 / "Sign in to confirm you're not a bot";
  retry with growing backoff before concluding captions are unavailable.
- Accurate publish dates come from the channel/playlist RSS feed, NOT from
  --flat-playlist (which returns NA for dates).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

SYSTEM_CA = "/etc/ssl/certs/ca-certificates.crt"
DENO_BIN_DIR = os.path.expanduser("~/.deno/bin")

_NS = {
    "a": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}


def ensure_environment() -> None:
    """Make yt-dlp work behind a TLS-inspecting proxy and with a JS runtime.

    Copies the system CA bundle over yt-dlp's certifi store if (and only if)
    the system bundle contains a cert the certifi store is missing. Adds deno
    to PATH if present. Both are no-ops when not needed.
    """
    # Put deno on PATH if it was installed to the default location.
    if os.path.isdir(DENO_BIN_DIR) and DENO_BIN_DIR not in os.environ.get("PATH", ""):
        os.environ["PATH"] = DENO_BIN_DIR + os.pathsep + os.environ["PATH"]

    if not os.path.exists(SYSTEM_CA):
        return
    try:
        import certifi
    except Exception:
        return
    cert_path = certifi.where()
    try:
        with open(cert_path, "rb") as fh:
            current = fh.read()
        # Heuristic: proxy CAs live in the system bundle but not in certifi.
        if b"TLS Inspection CA" in current or b"Egress Gateway CA" in current:
            return  # already trusted
        with open(SYSTEM_CA, "rb") as fh:
            system = fh.read()
        if b"TLS Inspection CA" in system or b"Egress Gateway CA" in system:
            shutil.copyfile(SYSTEM_CA, cert_path)
    except Exception:
        # Best-effort; if it fails the caller will see SSL errors and can act.
        pass


def fetch_feed(source: str, ident: str) -> list[dict]:
    """Return feed entries [{id,title,published(YYYY-MM-DD),ts(YYYYMMDD)}].

    `source` is "channel" or "playlist".
    """
    key = "playlist_id" if source == "playlist" else "channel_id"
    url = f"https://www.youtube.com/feeds/videos.xml?{key}={ident}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        raw = resp.read()
    root = ET.fromstring(raw)
    entries = []
    for e in root.findall("a:entry", _NS):
        vid = e.find("yt:videoId", _NS)
        title = e.find("a:title", _NS)
        pub = e.find("a:published", _NS)
        if vid is None or pub is None:
            continue
        day = pub.text[:10]
        entries.append({
            "id": vid.text,
            "title": (title.text if title is not None else "").strip(),
            "published": day,
            "ts": day.replace("-", ""),
        })
    entries.sort(key=lambda x: x["ts"], reverse=True)
    return entries


# --- caption download ----------------------------------------------------

_BLOCK_RE = re.compile(r"Sign in to confirm|HTTP Error 429|Too Many Requests")
_LIVE_RE = re.compile(r"live event will begin|This live event|premieres in|is live now")
_NONE_RE = re.compile(r"has no subtitles|has no automatic captions")

# Caption strategy (relearned after YouTube tightened PO-token requirements):
# - Do NOT force `ios`/`web` player clients: their caption formats now require
#   a GVS/Subtitles PO token and are skipped, and the `vtt` tracks come back as
#   m3u8 fragments that 403 after the first fragment. Letting yt-dlp pick its
#   default client set (android_vr / tv) makes it solve the JS challenge via the
#   deno + yt-dlp-ejs runtime and hand back a single, complete caption file.
# - Use the `json3` sub-format: one request, no fragmentation, no per-fragment
#   PO token. `vtt` for the same track is served over m3u8 and fails.
# - Do NOT combine `--print` with the caption download: `--print` implies
#   `--simulate`, so subtitles are silently never written. Metadata (duration)
#   is derived from the json3 timings instead; the title comes from the RSS feed.
# A short client-rotation fallback stays for the case where the default client
# is bot-blocked; `mweb` is excluded (drops captions without a PO token).
CLIENTS = [None, "tv", "web_embedded"]


def download_captions(video_id: str, out_dir: str, langs="en,en-orig,pl",
                      rounds=3, base_delay=20) -> dict:
    """Download auto+manual captions as json3, rotating player clients.

    For each round we try the default client first, then a couple of fallbacks,
    until one writes a caption file. If every attempt is bot-blocked we back off
    (growing) and start another round. Returns
    {"status": "ok"|"live"|"blocked"|"error", "duration", "title", "files"}.
    """
    os.makedirs(out_dir, exist_ok=True)
    url = f"https://www.youtube.com/watch?v={video_id}"
    last = ""
    for r in range(rounds):
        all_blocked = True
        for client in CLIENTS:
            cmd = ["yt-dlp"]
            if client:
                cmd += ["--extractor-args", f"youtube:player_client={client}"]
            cmd += [
                "--write-auto-subs", "--write-subs",
                "--sub-langs", langs,
                "--sub-format", "json3",
                "--skip-download",
                "-o", os.path.join(out_dir, "%(id)s.%(ext)s"),
                url,
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            out = proc.stdout + "\n" + proc.stderr
            last = out
            if _LIVE_RE.search(out):
                return {"status": "live", "duration": None, "title": None, "files": {}}
            files = _collect_subs(out_dir, video_id)
            if files:
                duration = _duration_from_json3(files)
                return {"status": "ok", "duration": duration, "title": None, "files": files}
            if _BLOCK_RE.search(out):
                time.sleep(3)
                continue  # try next client
            # Gate passed but no captions written. If yt-dlp explicitly says
            # there are none, trust it (genuine no-captions).
            if _NONE_RE.search(out):
                return {"status": "ok", "duration": None, "title": None, "files": {}}
            all_blocked = False  # some other transient issue; try next client
            time.sleep(3)
        if all_blocked and r < rounds - 1:
            time.sleep(base_delay * (2 ** r))
    status = "blocked" if _BLOCK_RE.search(last) else "error"
    return {"status": status, "duration": None, "title": None, "files": {}}


def _collect_subs(out_dir: str, video_id: str) -> dict:
    """Map lang -> path for every json3 caption file yt-dlp wrote for a video."""
    files = {}
    suffix = ".json3"
    for fn in os.listdir(out_dir):
        if fn.startswith(video_id + ".") and fn.endswith(suffix):
            # <id>.<lang>.json3
            lang = fn[len(video_id) + 1:-len(suffix)]
            files[lang] = os.path.join(out_dir, fn)
    return files


def _duration_from_json3(files: dict) -> int | None:
    """Approximate the video duration (seconds) from a json3 caption's timings."""
    for path in files.values():
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            continue
        end = 0
        for ev in data.get("events", []):
            if ev.get("segs"):
                end = max(end, ev.get("tStartMs", 0) + ev.get("dDurationMs", 0))
        if end:
            return round(end / 1000)
    return None


def pick_transcript(files: dict) -> tuple[str | None, str | None]:
    """Choose the best caption track. Prefer manual over auto, en then pl.

    yt-dlp names manual tracks "<lang>" and auto tracks "<lang>" too, but auto
    English often appears as "en" / "en-orig". We prefer en, then en-orig,
    then pl, then anything.
    """
    if not files:
        return None, None
    for lang in ("en", "en-orig", "pl"):
        if lang in files:
            return lang, files[lang]
    lang = sorted(files)[0]
    return lang, files[lang]


# --- VTT cleaning ---------------------------------------------------------

_TS_RE = re.compile(r"^\d\d:\d\d:\d\d\.\d\d\d\s+-->")
_TAG_RE = re.compile(r"<[^>]+>")
_CUE_NUM_RE = re.compile(r"^\d+$")


def vtt_to_text(path: str) -> str:
    """Convert a YouTube VTT (incl. rolling auto-captions) to clean prose.

    Strips the header, timestamp/cue lines, inline <...> timing tags, and
    collapses the heavy line-level duplication that auto-captions produce.
    """
    with open(path, encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    lines_out: list[str] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if line in ("WEBVTT",) or line.startswith(("Kind:", "Language:", "NOTE")):
            continue
        if _TS_RE.match(line) or "-->" in line:
            continue
        if _CUE_NUM_RE.match(line):
            continue
        line = _TAG_RE.sub("", line).strip()
        line = re.sub(r"\s+", " ", line)
        if not line:
            continue
        # Drop immediate duplicates (rolling captions repeat the previous line).
        if lines_out and lines_out[-1] == line:
            continue
        lines_out.append(line)
    # Second pass: remove lines fully contained in the previous (roll-up).
    deduped: list[str] = []
    for line in lines_out:
        if deduped and (line in deduped[-1] or deduped[-1] in line):
            # keep the longer of the two
            if len(line) > len(deduped[-1]):
                deduped[-1] = line
            continue
        deduped.append(line)
    return "\n".join(deduped)


def json3_to_text(path: str) -> str:
    """Convert a YouTube json3 caption track to clean prose.

    json3 auto-captions emit one event per caption line, each with word-level
    `segs`. We join the segs per event, drop empty/whitespace events, and
    collapse the roll-up duplication auto-captions produce (an event often
    repeats the tail of the previous one).
    """
    with open(path, encoding="utf-8", errors="replace") as fh:
        data = json.load(fh)
    lines: list[str] = []
    for ev in data.get("events", []):
        segs = ev.get("segs") or []
        text = "".join(s.get("utf8", "") for s in segs)
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        if lines and lines[-1] == text:
            continue
        lines.append(text)
    # Second pass: merge lines fully contained in their neighbour (roll-up).
    deduped: list[str] = []
    for line in lines:
        if deduped and (line in deduped[-1] or deduped[-1] in line):
            if len(line) > len(deduped[-1]):
                deduped[-1] = line
            continue
        deduped.append(line)
    return "\n".join(deduped)


def caption_to_text(path: str) -> str:
    """Dispatch to the right cleaner based on the caption file extension."""
    if path.endswith(".json3"):
        return json3_to_text(path)
    return vtt_to_text(path)


if __name__ == "__main__":
    ensure_environment()
    if len(sys.argv) > 1:
        print(caption_to_text(sys.argv[1]))
