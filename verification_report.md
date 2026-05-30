# Podcast YouTube Verification Report

**Run date:** 2026-05-30 · **"This week" window:** uploads on/after 2026-05-23 (last 7 days)

**Method:** Channels resolved with `yt-dlp --flat-playlist` (channel_id); accurate upload dates pulled from each channel's YouTube RSS feed; caption availability checked with `yt-dlp --list-subs` using the `ios` player client. Per request, **The Logan Bartlett Show (#7)** and **Business Breakdowns (#11)** were excluded from the caption check (neither has a video in the last 7 days).

## Verification table

| # | Show | Channel resolved? | Latest video title | Upload date | In last 7d? | Captions (auto/manual/none) |
|---|------|-------------------|--------------------|-------------|-------------|------------------------------|
| 1 | Invest Like the Best | Yes (`@ILTB_Podcast`) | Legendary Investor Dan Loeb on AI, Credit, & Third Point’s $25B Strategy | 2026-05-28 | ✅ Yes | auto (auto:en) |
| 2 | Lenny's Podcast | Yes (`@LennysPodcast`) | AI makes great PMs more powerful | 2026-05-29 | ✅ Yes | auto (auto:en) |
| 3 | How I AI | Yes (corrected) (`@HowIAIpodcast`) | Claude Opus 4.8: not ambitious enough? | 2026-05-30 | ✅ Yes | auto (auto:en) |
| 4 | Bankless | Yes (`@Bankless`) | Will Bitcoin Touch $55.000 by Year-End? | 2026-05-29 | ✅ Yes | auto (auto:en) |
| 5 | Unchained | Yes (corrected) (`@UnchainedCrypto`) | How 'Decentralization Theater' in DeFi Is Making Your Funds Less Safe | 2026-05-29 | ✅ Yes | auto (auto:en) |
| 6 | The Generalist | Yes (corrected) (`@TheGeneralistPodcast`) | What makes China's manufacturing unbeatable | 2026-05-29 | ✅ Yes | auto (auto:en) |
| 7 | The Logan Bartlett Show | Yes (`@TheLoganBartlettShow`) | Bret Taylor: A New Class of Software Winners | 2025-09-12 | ❌ No | not checked |
| 8 | AI + a16z | Yes (`@a16z`) | The New Rule for Picking AI Winners \| The a16z Show | 2026-05-29 | ✅ Yes | auto (auto:en) |
| 9 | a16z Crypto Show | Yes (`@a16zcrypto`) | What Happens When Your AI Agent Gets a Wallet? | 2026-05-29 | ✅ Yes | auto (auto:en) |
| 10 | The Fintech Blueprint | Yes (corrected) (`@fintechlex`) | How Marqeta Built the $400B Modern Card Issuing Platform, with CEO Mike Milotich | 2026-05-25 | ✅ Yes | auto (auto:en) |
| 11 | Business Breakdowns | Yes (corrected) (`@joincolossus`) | How Kaz Nejatian Is Rebuilding Opendoor | 2026-05-08 | ❌ No | not checked |
| 12 | The Defiant | Yes (`@TheDefiant`) | Did Stablecoins Break ETH’s Value Thesis? | 2026-05-27 | ✅ Yes | auto (auto:en) |
| 13 | Empire | Yes (corrected) (`@empirepod`) | Why’s Everyone So Bearish, Robinhood's AI Agent and SoFi's Stablecoin Launch | 2026-05-29 | ✅ Yes | auto (auto:en) |
| 14 | Odd Lots | Network channel (`@BloombergPodcasts`) | How the Invention of Rope Gave Us Modern Civilization \| Odd Lots | 2026-05-30 | ✅ Yes | both (auto:en; manual:en) |
| 15 | Technofobia | Yes (corrected) (`@TechnofobiaYT`) | Ai zmieni tworzenie kodu na zawsze (gość: Przemysław Ładyński) \| TECHNOFOBIA | 2026-05-25 | ✅ Yes | auto (auto:pl) |
| 16 | Technologicznie | Yes (`@technologiczniepodcast`) | IN BRIEF: Anthropic z 1 BLN USD wyprzedza OpenAI | 2026-05-29 | ✅ Yes | auto (auto:pl) |

## ⚠ Needs attention

**A) Handle corrections — please confirm I matched the right channel:**

| Show | Original handle (from your list) | Resolved to | channel_id | Why |
|------|----------------------------------|-------------|------------|-----|
| How I AI | `@HowIAI` | `@HowIAIpodcast` | `UCRYY7IEbkHLH_ScJCu9eWDQ` | `@HowIAI` did not resolve |
| Unchained | `@UnchainedPodcast` | `@UnchainedCrypto` | `UCWiiMnsnw5Isc2PP1to9nNw` | `@UnchainedPodcast` did not resolve (you flagged @Unchained_pod — that also fails) |
| The Generalist | `@thegeneralist` | `@TheGeneralistPodcast` | `UC5xRQOIT8cfumDr2HaKNd4g` | `@thegeneralist` is an unrelated Vikings/jewelry channel ("The GeneraList") |
| The Fintech Blueprint | `@TheFintechBlueprint` | `@fintechlex` | `UCo7Bfu8RpE3jL7lmzTW9Jzg` | `@TheFintechBlueprint` did not resolve; @fintechlex = host Lex Sokolin |
| Empire | `@TheEmpirePodcast` | `@empirepod` | `UCEOv-8wHvYC6mzsY2Gm5WcQ` | `@TheEmpirePodcast` did not resolve; @empirepod = the Blockworks crypto show (a different @TheEmpirePod is a history podcast) |
| Technofobia | `@technofobia` | `@TechnofobiaYT` | `UChz0e8dpqkKP8ypmLWVcSIw` | `@technofobia` did not resolve; @TechnofobiaYT = "TECHNOFOBIA - Artur Kurasiński" |

**B) Network / filtered channels — confirm the filtering approach:**

- **AI + a16z (#8):** No standalone channel. Episodes appear on the main **@a16z** channel mixed with other content; I filtered the feed by title containing "AI". Latest match: *The New Rule for Picking AI Winners | The a16z Show* (2026-05-29). The a16z firm runs a dedicated *"AI + a16z"* podcast feed elsewhere — confirm whether you want the main-channel AI videos or a separate source.
- **Odd Lots (#14):** No dedicated Odd Lots YouTube channel found. Episodes are posted on **@BloombergPodcasts** (channel_id `UChF5O40UBqAc82I7-i5ig6A`) alongside other Bloomberg shows; filtered by title containing "Odd Lots". Latest match: *How the Invention of Rope Gave Us Modern Civilization | Odd Lots* (2026-05-30).

**C) No video in the last 7 days (excluded from caption check at your request):**

| Show | Channel used | Latest upload | Note |
|------|--------------|---------------|------|
| The Logan Bartlett Show (#7) | `@TheLoganBartlettShow` (`UCugS0jD5IAdoqzjaNYzns7w`) | 2025-09-12 — *Bret Taylor: A New Class of Software Winners* | Channel is correct (content matches) but appears dormant since Sep 2025; no other active channel found. |
| Business Breakdowns (#11) | `@joincolossus` (`UCfnHKTFEryHWyqr4Xjsjb3w`) | 2026-05-08 — *How Kaz Nejatian Is Rebuilding Opendoor* | Your `@Business_Breakdowns` handle is an abandoned 2023 shorts channel. The active Colossus channel posts Business Breakdowns episodes but the latest predates the 7-day window. |

**D) Other notes:**
- **The Defiant (#12):** the newest RSS item (*🟢 LIVE Is it Over for DeFi??*, 2026-05-27) is a scheduled/upcoming livestream with no captions yet; the table uses the latest *published* episode (*Did Stablecoins Break ETH's Value Thesis?*, 2026-05-27).
- **Captions:** every show with a recent video has auto-generated captions. English shows have `en` auto-captions; Polish shows (Technofobia, Technologicznie) have `pl` auto-captions. Only **Odd Lots** also has a manual (human) English subtitle track. No show was missing captions.

> Verification only — no digest was built, per the task.
