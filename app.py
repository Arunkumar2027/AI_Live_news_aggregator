"""
app.py
------
Lightweight Flask frontend. Read-only against SQLite (the aggregator is
the only writer), so this can be scaled to multiple gunicorn workers
safely without any locking concerns.

Routes:
  GET /                      -> all articles, newest first
  GET /category/<slug>       -> articles filtered to one of the 8 categories
  GET /healthz                -> simple health check for uptime monitors
"""

from flask import Flask, render_template, abort, request

import database
from config import CATEGORIES, ARTICLES_PER_PAGE

app = Flask(__name__)


def slugify(category: str) -> str:
    return category.lower().replace(" ", "-")


def unslugify(slug: str) -> str | None:
    for c in CATEGORIES:
        if slugify(c) == slug:
            return c
    return None


# Make category helpers available inside Jinja templates.
app.jinja_env.globals.update(slugify=slugify)


@app.route("/")
def home():
    return show_articles(category=None)


@app.route("/category/<slug>")
def category_view(slug):
    category = unslugify(slug)
    if category is None:
        abort(404)
    return show_articles(category=category)


def show_articles(category: str | None):
    page = max(1, request.args.get("page", 1, type=int))
    articles = database.get_articles(category=category, page=page, per_page=ARTICLES_PER_PAGE)
    total = database.count_articles(category=category)
    total_pages = max(1, (total + ARTICLES_PER_PAGE - 1) // ARTICLES_PER_PAGE)
    counts = database.get_category_counts()

    return render_template(
        "index.html",
        articles=articles,
        categories=CATEGORIES,
        counts=counts,
        active_category=category,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@app.route("/healthz")
def healthz():
    return {"status": "ok"}, 200


if __name__ == "__main__":
    database.init_db()
    # Debug server for local dev only — use gunicorn in production (see deploy/).
    app.run(host="0.0.0.0", port=5000, debug=True)
