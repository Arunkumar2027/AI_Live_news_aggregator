"""
aggregator.py
--------------
The worker script. On each run it:

  1. Loops over every feed in feeds.py
  2. Parses it with feedparser (pure RSS/Atom parsing — no scraping, no
     proxies, so we never get IP-blocked)
  3. For every entry, checks database.url_exists() — if we've already
     seen this URL we NEVER call Gemini on it again (saves quota + money)
  4. For new entries, calls Gemini 1.5 Flash to classify into exactly one
     of the 8 fixed categories, throttled to stay under the free tier's
     15 requests/minute
  5. Saves the result to SQLite

Run this on a schedule (systemd timer or cron — see deploy/ folder),
e.g. every 30 minutes. It is safe to run concurrently with app.py since
SQLite is in WAL mode, and safe to re-run any time since duplicates are
skipped.
"""

import logging
import time
from datetime import datetime

import feedparser
import google.generativeai as genai

import database
from config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    SECONDS_BETWEEN_REQUESTS,
    CATEGORIES,
    FALLBACK_CATEGORY,
    FEED_TIMEOUT_SECONDS,
    MAX_ARTICLES_PER_FEED_PER_RUN,
    LOG_FILE,
)
from feeds import FEEDS

# ---------------------------------------------------------------------------
# Logging — so a cron/systemd run leaves a trail you can debug later.
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler(LOG_FILE), logging.StreamHandler()],
)
log = logging.getLogger("aggregator")

# ---------------------------------------------------------------------------
# Gemini setup
# ---------------------------------------------------------------------------
if not GEMINI_API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY is not set. Create a .env file (see .env.example) "
        "with your free Google AI Studio key."
    )

genai.configure(api_key=GEMINI_API_KEY)

_CATEGORY_LIST_TEXT = "\n".join(f"- {c}" for c in CATEGORIES)

SYSTEM_INSTRUCTION = f"""You are a strict news-classification engine.
You will be given a news article's title and short summary.
You must respond with EXACTLY ONE of the following category labels,
copied verbatim (same spelling and capitalisation), and NOTHING else —
no punctuation, no explanation, no quotes:

{_CATEGORY_LIST_TEXT}

Guidance:
- "International Border" = cross-border disputes, military/diplomatic
  tension between nations, territorial issues.
- "Judgements and govt policies" = court rulings, legislation, government
  policy announcements/regulations (not political campaigning).
- "Political news" = elections, party politics, government formation,
  political statements/campaigns.
- "Economics" = markets, trade, inflation, business, finance.
- "Environmental" = climate, pollution, conservation, natural disasters.
- "Social Issues" = human rights, inequality, education, health, gender,
  caste, labour, and similar societal topics.
- "Sports" = any sport, tournament, athlete news.
- "Culture" = arts, entertainment, cinema, music, heritage, lifestyle.

If an article could fit more than one, pick the single MOST DOMINANT theme.
Respond with only the category label."""

_model = genai.GenerativeModel(
    model_name=GEMINI_MODEL,
    system_instruction=SYSTEM_INSTRUCTION,
)


def classify_article(title: str, summary: str) -> str:
    """
    Calls Gemini 1.5 Flash to classify one article.
    Returns one of config.CATEGORIES (falls back to FALLBACK_CATEGORY
    if Gemini's reply can't be matched, which should be rare given the
    strict system instruction above).
    """
    prompt = f"Title: {title}\nSummary: {summary[:500]}"

    for attempt in range(2):  # try once, retry once on transient errors
        try:
            response = _model.generate_content(prompt)
            raw = (response.text or "").strip()

            # Exact match first (expected case).
            for cat in CATEGORIES:
                if raw == cat:
                    return cat

            # Loose match fallback (in case Gemini adds stray punctuation/casing).
            raw_lower = raw.lower().strip(" .\"'\n")
            for cat in CATEGORIES:
                if raw_lower == cat.lower():
                    return cat

            log.warning("Unmatched Gemini category %r for %r — using fallback", raw, title)
            return FALLBACK_CATEGORY

        except Exception as e:
            log.warning("Gemini call failed (attempt %d) for %r: %s", attempt + 1, title, e)
            time.sleep(3)  # brief backoff before retry

    log.error("Gemini classification failed twice for %r — using fallback", title)
    return FALLBACK_CATEGORY


def process_feed(source_name: str, feed_url: str) -> int:
    """Fetch one feed, classify + store new entries. Returns count of new articles saved."""
    saved = 0
    try:
        parsed = feedparser.parse(feed_url, request_headers={"User-Agent": "NewsAggregatorBot/1.0"})
    except Exception as e:
        log.error("Failed to fetch feed %s (%s): %s", source_name, feed_url, e)
        database.record_feed_result(feed_url, success=False, error_message=str(e))
        return 0

    if parsed.bozo and not parsed.entries:
        # bozo=True just means "not perfectly well-formed XML" — many valid
        # feeds set this. Only treat it as a real failure if there are also
        # no usable entries.
        msg = str(parsed.get("bozo_exception", "unknown parse error"))
        log.error("Feed unusable %s (%s): %s", source_name, feed_url, msg)
        database.record_feed_result(feed_url, success=False, error_message=msg)
        return 0

    database.record_feed_result(feed_url, success=True)

    entries = parsed.entries[:MAX_ARTICLES_PER_FEED_PER_RUN]
    for entry in entries:
        url = entry.get("link", "").strip()
        title = entry.get("title", "").strip()
        if not url or not title:
            continue  # skip malformed entries

        if database.url_exists(url):
            continue  # already classified before — never re-spend a Gemini call on it

        summary = entry.get("summary", "") or entry.get("description", "")
        published = entry.get("published", "") or entry.get("updated", "")

        category = classify_article(title, summary)
        database.insert_article(
            url=url,
            title=title,
            source=source_name,
            category=category,
            summary=summary,
            published_at=published,
        )
        saved += 1
        log.info("Saved [%s] %s -> %s", source_name, title[:70], category)

        # Throttle: this is the ONLY place we call Gemini, so sleeping here
        # after every call keeps us under the 15 requests/minute free tier.
        time.sleep(SECONDS_BETWEEN_REQUESTS)

    return saved


def run_once():
    """One full pass over every feed in feeds.py."""
    database.init_db()
    start = datetime.now()
    log.info("=== Aggregator run started: %d feeds ===", len(FEEDS))

    total_new = 0
    for source_name, feed_url in FEEDS:
        try:
            new_count = process_feed(source_name, feed_url)
            total_new += new_count
        except Exception as e:
            # Never let one bad feed kill the whole run.
            log.exception("Unexpected error processing %s: %s", source_name, e)
            database.record_feed_result(feed_url, success=False, error_message=str(e))

    elapsed = (datetime.now() - start).total_seconds()
    log.info("=== Run finished: %d new articles saved in %.1fs ===", total_new, elapsed)


if __name__ == "__main__":
    run_once()
