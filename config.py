"""
config.py
---------
Central configuration for the news aggregator.
All tunable constants live here so aggregator.py and app.py stay clean.
"""

import os
from dotenv import load_dotenv

# Load variables from a local .env file (GEMINI_API_KEY, etc.)
load_dotenv()

# ---------------------------------------------------------------------------
# Gemini / Google AI Studio
# ---------------------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-1.5-flash"  # free-tier model

# Google AI Studio's free tier for gemini-1.5-flash allows 15 requests/minute.
# We stay comfortably under that by sleeping between calls.
MAX_REQUESTS_PER_MINUTE = 15
SECONDS_BETWEEN_REQUESTS = 60 / MAX_REQUESTS_PER_MINUTE + 0.5  # ~4.5s, safety margin

# ---------------------------------------------------------------------------
# Categories — the ONLY 8 buckets an article may be assigned to.
# The exact strings below are what get stored in the DB and used as URL
# slugs (lower-cased, spaces -> hyphens) on the frontend.
# ---------------------------------------------------------------------------
CATEGORIES = [
    "Social Issues",
    "Environmental",
    "Political news",
    "International Border",
    "Economics",
    "Judgements and govt policies",
    "Sports",
    "Culture",
]

# Fallback bucket used only if Gemini's answer can't be matched to one of the
# 8 categories above (should be rare — we also retry once before falling back).
FALLBACK_CATEGORY = "Culture"

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DB_PATH = os.getenv("DB_PATH", os.path.join(os.path.dirname(__file__), "news.db"))

# ---------------------------------------------------------------------------
# Aggregator behaviour
# ---------------------------------------------------------------------------
FEED_TIMEOUT_SECONDS = 15          # per-feed network timeout
MAX_ARTICLES_PER_FEED_PER_RUN = 25  # cap so one huge feed can't eat the whole run
LOG_FILE = os.path.join(os.path.dirname(__file__), "aggregator.log")

# ---------------------------------------------------------------------------
# Frontend
# ---------------------------------------------------------------------------
ARTICLES_PER_PAGE = 24
