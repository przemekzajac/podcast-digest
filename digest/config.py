"""Configuration for the weekly podcast digest.

Channel IDs were resolved & verified during the verification run (see
verification_report.md). The two parent-channel shows (AI + a16z, Odd Lots)
are sourced from a dedicated playlist when one is known; otherwise they fall
back to title-filtering the parent channel's feed.
"""

# Episode selection window: include episodes published in the last N days.
WINDOW_DAYS = 7

# Minimum episode duration (seconds). YouTube channel feeds interleave short
# teaser clips / Shorts (≤ ~80s) with real episodes; these carry no digest
# signal and only clutter the email. Anything below this is treated as a Short
# and skipped. 180s sits in the natural gap between clip and episode lengths.
MIN_DURATION_SECONDS = 180

# Recipient / sender come from the environment (Resend secrets already
# provisioned in the Routine environment).
MAIL_TO_ENV = "MAIL_TO"
MAIL_FROM_ENV = "MAIL_FROM"
RESEND_KEY_ENV = "RESEND_API_KEY"

# Shows to process. `source` is "channel" or "playlist".
#   - channel:  rss via ?channel_id=<id>
#   - playlist: rss via ?playlist_id=<id>
# `title_filter` (regex, optional) is applied to entry titles AFTER the date
# window; used for parent-channel shows. `lang` is the summary language.
SHOWS = [
    # --- English, dedicated channels ---
    {"name": "Invest Like the Best", "lang": "en", "source": "channel",
     "id": "UCpQBb0fToph3jrDulwz1iUQ", "handle": "@ILTB_Podcast"},
    {"name": "Lenny's Podcast", "lang": "en", "source": "channel",
     "id": "UC6t1O76G0jYXOAoYCm153dA", "handle": "@LennysPodcast"},
    {"name": "How I AI", "lang": "en", "source": "channel",
     "id": "UCRYY7IEbkHLH_ScJCu9eWDQ", "handle": "@HowIAIpodcast"},
    {"name": "Bankless", "lang": "en", "source": "channel",
     "id": "UCAl9Ld79qaZxp9JzEOwd3aA", "handle": "@Bankless"},
    {"name": "Unchained", "lang": "en", "source": "channel",
     "id": "UCWiiMnsnw5Isc2PP1to9nNw", "handle": "@UnchainedCrypto"},
    {"name": "The Generalist", "lang": "en", "source": "channel",
     "id": "UC5xRQOIT8cfumDr2HaKNd4g", "handle": "@TheGeneralistPodcast"},
    {"name": "The Fintech Blueprint", "lang": "en", "source": "channel",
     "id": "UCo7Bfu8RpE3jL7lmzTW9Jzg", "handle": "@fintechlex"},
    {"name": "The Defiant", "lang": "en", "source": "channel",
     "id": "UCL0J4MLEdLP0-UyLu0hCktg", "handle": "@TheDefiant"},
    {"name": "Empire", "lang": "en", "source": "channel",
     "id": "UCEOv-8wHvYC6mzsY2Gm5WcQ", "handle": "@empirepod"},

    # --- English, parent-channel shows (playlist preferred) ---
    # playlist_id to be resolved during full build; until then, fall back to
    # title-filtering the parent channel feed (best-effort, flagged).
    {"name": "AI + a16z", "lang": "en", "source": "channel",
     "id": "UC9cn0TuPq4dnbTY-CBsm8XA", "handle": "@a16z",
     "title_filter": r"(?i)\bAI\b", "best_effort": True,
     "playlist_id": None},
    {"name": "Odd Lots", "lang": "en", "source": "channel",
     "id": "UChF5O40UBqAc82I7-i5ig6A", "handle": "@BloombergPodcasts",
     "title_filter": r"(?i)odd ?lots", "best_effort": True,
     "playlist_id": None},

    # --- Polish, dedicated channels ---
    {"name": "Technofobia", "lang": "pl", "source": "channel",
     "id": "UChz0e8dpqkKP8ypmLWVcSIw", "handle": "@TechnofobiaYT"},
    {"name": "Technologicznie", "lang": "pl", "source": "channel",
     "id": "UCXB2UK5wN3dwYD9hurc2JLg", "handle": "@technologiczniepodcast"},
]

# Shows used in TEST MODE (first run): build a partial digest, send nothing.
TEST_SHOWS = ["Invest Like the Best", "Lenny's Podcast", "Bankless"]

# Relevance rubric (0-10). Kept in English regardless of summary language.
RUBRIC = """\
Score 0-10 by the DENSITY OF ACTIONABLE SIGNAL for these interests:
- HIGHEST: Robinhood / Coinbase / brokers' business models, revenue streams,
  competitors; equity & real-world-asset tokenization.
- HIGH: explicit bull/bear views on specifically NAMED public companies;
  concrete AI applications for work/life; specific Claude Code / Claude Cowork
  / AI-agent usage examples; product-management tactics & hacks.
- MEDIUM: emerging startups, new technologies, fintech, crypto market structure.
- LOW: generic macro, get-to-know-you interviews with no takeaway, rehashed news.
Output an integer 0-10 plus a one-line justification.
"""
