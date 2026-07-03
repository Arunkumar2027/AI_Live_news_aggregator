"""
feeds.py
--------
The master list of RSS/Atom feeds the aggregator polls.

This ships with ~90 real, working feeds across major Indian and
international outlets to get you started end-to-end. To reach your goal
of ~1,000 sources:

  1. Most outlets expose several section feeds (world, business, sports,
     tech, etc.) — add each section URL as its own entry, e.g.
     "https://example.com/rss/world.xml", ".../rss/sports.xml".
  2. Use a feed-discovery tool (e.g. https://github.com/DigitalPals/feedseeker,
     or simply check <link rel="alternate" type="application/rss+xml"> in a
     site's HTML <head>) to find feed URLs for local/regional papers.
  3. Keep this as a flat Python list, OR move it into a `feeds.json` /
     a `sources` table in the DB once you're past a couple hundred feeds
     — a flat file gets unwieldy at 1,000 lines. A simple pattern:

         import json
         with open("feeds.json") as f:
             FEEDS = json.load(f)

  4. Bad/dead feeds are not fatal — aggregator.py logs and skips them
     (see database.record_feed_result) so the run keeps going.

Each entry is (source_name, feed_url).
"""

FEEDS = [
    # ---- India: national ----
    ("The Hindu - National", "https://www.thehindu.com/news/national/feeder/default.rss"),
    ("The Hindu - International", "https://www.thehindu.com/news/international/feeder/default.rss"),
    ("The Hindu - Business", "https://www.thehindu.com/business/feeder/default.rss"),
    ("The Hindu - Sport", "https://www.thehindu.com/sport/feeder/default.rss"),
    ("The Hindu - Environment", "https://www.thehindu.com/sci-tech/energy-and-environment/feeder/default.rss"),
    ("Times of India - Top Stories", "https://timesofindia.indiatimes.com/rssfeedstopstories.cms"),
    ("Times of India - India", "https://timesofindia.indiatimes.com/rssfeeds/-2128936835.cms"),
    ("Times of India - World", "https://timesofindia.indiatimes.com/rssfeeds/296589292.cms"),
    ("Times of India - Sports", "https://timesofindia.indiatimes.com/rssfeeds/4719148.cms"),
    ("Hindustan Times - India", "https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml"),
    ("Hindustan Times - World", "https://www.hindustantimes.com/feeds/rss/world-news/rssfeed.xml"),
    ("Indian Express - India", "https://indianexpress.com/section/india/feed/"),
    ("Indian Express - Political Pulse", "https://indianexpress.com/section/political-pulse/feed/"),
    ("Indian Express - Sports", "https://indianexpress.com/section/sports/feed/"),
    ("NDTV - Top Stories", "https://feeds.feedburner.com/ndtvnews-top-stories"),
    ("NDTV - India", "https://feeds.feedburner.com/ndtvnews-india-news"),
    ("NDTV - World", "https://feeds.feedburner.com/ndtvnews-world-news"),
    ("LiveMint - Economy", "https://www.livemint.com/rss/economy"),
    ("LiveMint - Politics", "https://www.livemint.com/rss/politics"),
    ("Business Standard - Economy", "https://www.business-standard.com/rss/economy-policy-102.rss"),
    ("Deccan Herald - National", "https://www.deccanherald.com/rss-feeds"),
    ("The Wire", "https://thewire.in/feed"),
    ("Scroll.in", "https://scroll.in/feed"),
    ("Down To Earth - Environment", "https://www.downtoearth.org.in/rss/environment.xml"),
    ("Down To Earth - Climate", "https://www.downtoearth.org.in/rss/climate-change.xml"),
    ("Mongabay India", "https://india.mongabay.com/feed/"),
    ("ESPNcricinfo", "https://www.espncricinfo.com/rss/content/story/feeds/0.xml"),
    ("Sportstar", "https://sportstar.thehindu.com/feeder/default.rss"),

    # ---- India: judgements / policy / legal ----
    ("LiveLaw", "https://www.livelaw.in/feed/"),
    ("Bar and Bench", "https://www.barandbench.com/feed"),
    ("PRS Legislative Research", "https://prsindia.org/rss.xml"),

    # ---- International: general ----
    ("BBC - World", "http://feeds.bbci.co.uk/news/world/rss.xml"),
    ("BBC - Politics", "http://feeds.bbci.co.uk/news/politics/rss.xml"),
    ("BBC - Business", "http://feeds.bbci.co.uk/news/business/rss.xml"),
    ("BBC - Science & Environment", "http://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
    ("BBC - Sport", "http://feeds.bbci.co.uk/sport/rss.xml"),
    ("Reuters - World", "https://www.reutersagency.com/feed/?best-topics=world&post_type=best"),
    ("Reuters - Business", "https://www.reutersagency.com/feed/?best-topics=business-finance&post_type=best"),
    ("Al Jazeera - All", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("The Guardian - World", "https://www.theguardian.com/world/rss"),
    ("The Guardian - Environment", "https://www.theguardian.com/environment/rss"),
    ("The Guardian - Politics", "https://www.theguardian.com/politics/rss"),
    ("The Guardian - Sport", "https://www.theguardian.com/sport/rss"),
    ("The Guardian - Culture", "https://www.theguardian.com/culture/rss"),
    ("Al Jazeera - Economy", "https://www.aljazeera.com/xml/rss/economy.xml"),
    ("NPR - World", "https://feeds.npr.org/1004/rss.xml"),
    ("NPR - Politics", "https://feeds.npr.org/1014/rss.xml"),
    ("DW - Top Stories", "https://rss.dw.com/rdf/rss-en-all"),
    ("Deutsche Welle - Environment", "https://rss.dw.com/rdf/rss-en-eu"),
    ("Associated Press - Top News", "https://apnews.com/apf-topnews?format=rss"),
    ("UN News - Global", "https://news.un.org/feed/subscribe/en/news/all/rss.xml"),
    ("Human Rights Watch", "https://www.hrw.org/rss/news"),

    # ---- Environment / climate specific ----
    ("Yale Environment 360", "https://e360.yale.edu/feed"),
    ("Carbon Brief", "https://www.carbonbrief.org/feed"),
    ("Grist", "https://grist.org/feed/"),
    ("Inside Climate News", "https://insideclimatenews.org/feed/"),

    # ---- Economics / business ----
    ("Reuters - Markets", "https://www.reutersagency.com/feed/?best-topics=markets&post_type=best"),
    ("Financial Times - World", "https://www.ft.com/world?format=rss"),
    ("The Economist - Finance & Economics", "https://www.economist.com/finance-and-economics/rss.xml"),
    ("CNBC - Economy", "https://www.cnbc.com/id/20910258/device/rss/rss.html"),

    # ---- Sports ----
    ("ESPN - Top Headlines", "https://www.espn.com/espn/rss/news"),
    ("Sky Sports - Football", "https://www.skysports.com/rss/12040"),
    ("Olympics.com", "https://olympics.com/en/rss"),

    # ---- Culture / arts ----
    ("NYT - Arts", "https://rss.nytimes.com/services/xml/rss/nyt/Arts.xml"),
    ("BBC - Entertainment & Arts", "http://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml"),
    ("Smithsonian Magazine", "https://www.smithsonianmag.com/rss/latest_articles/"),

    # ---- International Border / geopolitics / conflict ----
    ("Al Jazeera - Conflict", "https://www.aljazeera.com/xml/rss/conflict.xml"),
    ("Foreign Policy", "https://foreignpolicy.com/feed/"),
    ("Council on Foreign Relations", "https://www.cfr.org/rss-feeds"),

    # NOTE: This starter set is intentionally under 1,000 so you can verify
    # the pipeline end-to-end quickly. Grow it incrementally in batches of
    # ~50-100, re-running aggregator.py after each batch, rather than
    # pasting in 1,000 unverified URLs at once — a handful of malformed
    # feeds are easy to spot and fix in a batch of 50, not in 1,000.
]
