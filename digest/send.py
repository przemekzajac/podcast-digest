"""Send the assembled digest via the Resend API.

Reads sender/recipient from env (MAIL_FROM / MAIL_TO) and the API key from
RESEND_API_KEY. Usage:
    python send.py --subject "..." --html digest.html
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request

import config


def send(subject: str, html: str, text: str | None = None,
         to: str | None = None, frm: str | None = None) -> dict:
    key = os.environ[config.RESEND_KEY_ENV]
    to = to or os.environ[config.MAIL_TO_ENV]
    frm = frm or os.environ[config.MAIL_FROM_ENV]
    payload = {
        "from": frm,
        "to": [to],
        "subject": subject,
        "html": html,
    }
    if text:
        payload["text"] = text
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json",
                 # Some egress proxies reject the default "Python-urllib/x.y"
                 # agent with a 403; send a normal UA so the request tunnels.
                 "User-Agent": "podcast-digest/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--subject", required=True)
    ap.add_argument("--html", required=True, help="path to HTML body file")
    ap.add_argument("--text", help="path to plain-text alternative")
    args = ap.parse_args()
    with open(args.html, encoding="utf-8") as fh:
        html = fh.read()
    text = None
    if args.text:
        with open(args.text, encoding="utf-8") as fh:
            text = fh.read()
    result = send(args.subject, html, text)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result.get("id") else 1)
