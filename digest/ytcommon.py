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

# The "working" player client rotates under throttling: ios is best when the
# IP is healthy (full lang set, no n-sig challenge), but gets bot-blocked when
# hot; web_embedded / tv often pass the gate in that state. We try several and
# accept the first that actually yields a VTT. `mweb` is excluded on purpose:
# it silently drops captions without a PO token (false negatives).
CLIENTS = ["ios", "web_embedded", "tv", "tv_embedded", "web"]


def download_captions(video_id: str, out_dir: str, langs="en,en-orig,pl",
                      rounds=3, base_delay=20) -> dict:
    """Download auto+manual captions, rotating player clients.

    For each round we try every client until one writes a VTT. If every client
    is bot-blocked we back off (growing) and start another round. Returns
    {"status": "ok"|"live"|"blocked"|"error", "duration", "title", "files"}.
    """
    os.makedirs(out_dir, exist_ok=True)
    url = f"https://www.youtube.com/watch?v={video_id}"
    last = ""
    for r in range(rounds):
        all_blocked = True
        for client in CLIENTS:
            cmd = [
                "yt-dlp",
                "--extractor-args", f"youtube:player_client={client}",
                "--write-auto-subs", "--write-subs",
                "--sub-langs", langs,
                "--sub-format", "vtt",
                "--skip-download",
                "--print", "%(duration)s\t%(title)s",
                "-o", os.path.join(out_dir, "%(id)s.%(ext)s"),
                url,
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            out = proc.stdout + "\n" + proc.stderr
            last = out
            if _LIVE_RE.search(out):
                return {"status": "live", "duration": None, "title": None, "files": {}}
            files = _collect_vtts(out_dir, video_id)
            if files:
                duration, title = _parse_print(proc.stdout)
                return {"status": "ok", "duration": duration, "title": title, "files": files}
            if _BLOCK_RE.search(out):
                time.sleep(3)
                continue  # try next client
            # Gate passed but no captions written. If yt-dlp explicitly says
            # there are none, trust it (genuine no-captions).
            if _NONE_RE.search(out):
                all_blocked = False
                duration, title = _parse_print(proc.stdout)
                return {"status": "ok", "duration": duration, "title": title, "files": {}}
            all_blocked = False  # some other transient issue; try next client
            time.sleep(3)
        if all_blocked and r < rounds - 1:
            time.sleep(base_delay * (2 ** r))
    status = "blocked" if _BLOCK_RE.search(last) else "error"
    return {"status": status, "duration": None, "title": None, "files": {}}


def _parse_print(stdout: str):
    for line in stdout.splitlines():
        if "\t" in line:
            dur, _, title = line.partition("\t")
            try:
                return int(float(dur)), title.strip()
            except ValueError:
                return None, title.strip()
    return None, None


def _collect_vtts(out_dir: str, video_id: str) -> dict:
    files = {}
    for fn in os.listdir(out_dir):
        if fn.startswith(video_id + ".") and fn.endswith(".vtt"):
            # <id>.<lang>.vtt
            lang = fn[len(video_id) + 1:-4]
            files[lang] = os.path.join(out_dir, fn)
    return files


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


if __name__ == "__main__":
    ensure_environment()
    if len(sys.argv) > 1:
        print(vtt_to_text(sys.argv[1]))
