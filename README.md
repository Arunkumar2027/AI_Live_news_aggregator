# The Feed — News Aggregator

RSS-only news aggregator that classifies articles into 8 fixed categories
using Gemini 1.5 Flash's free tier, stores them in SQLite, and serves a
tabbed Flask dashboard. Designed to run entirely on one budget VPS for
**well under ₹1,000/month**.

## Architecture at a glance

```
   ~1,000 RSS/Atom feeds
          │  (feedparser, no scraping, no proxies)
          ▼
   aggregator.py  ──dedup check──▶  SQLite (news.db)
          │  (Gemini 1.5 Flash, throttled <15 req/min, free tier)
          ▼
   news.db  ◀──read only──  app.py (Flask + gunicorn)
                                   │
                                   ▼
                          nginx (reverse proxy + free TLS)
                                   │
                                   ▼
                              your browser
```

Everything — the DB, the aggregator, and the website — runs on **one**
cheap VPS. There is no separate database server, no proxy service, and
no GPU.

## Why this stays under ₹1,000/month

| Item | Cost |
|---|---|
| VPS (Hetzner CX22: 2 vCPU / 4GB RAM, or a $6 DigitalOcean droplet) | ≈ ₹350–500/month |
| SQLite database | ₹0 (flat file on the same disk) |
| Gemini 1.5 Flash API (Google AI Studio free tier, 15 req/min) | ₹0, as long as you stay in free-tier limits |
| RSS feeds | ₹0 (public feeds, no scraping/proxy costs) |
| TLS certificate (Let's Encrypt via certbot) | ₹0 |
| Domain name (optional) | ≈ ₹700–1000/**year** ≈ ₹60–85/month if you want one |
| **Total** | **≈ ₹350–585/month** (no domain), or **≈ ₹410–670/month** with a domain |

That leaves headroom under your ₹1,000 ceiling even with a domain. If
you skip the domain and just use the server's IP address (or a free
subdomain from something like DuckDNS), you're closer to ₹350–500/month.

**Free tier caveat:** Google's published free-tier limits for
Gemini 1.5 Flash can change without notice — check
https://ai.google.dev/pricing before relying on it, and keep an eye on
your Google AI Studio usage dashboard. The dedup check in `database.py`
is your main cost control: once a URL is classified, it's never sent to
Gemini again, no matter how many times aggregator.py runs.

---

## 1. Local setup (do this first)

```bash
# 1. Clone/copy this project, then:
cd news_aggregator
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 2. Get a free Gemini API key
#    -> https://aistudio.google.com/app/apikey
cp .env.example .env
#    edit .env and paste your key into GEMINI_API_KEY=

# 3. Create the database
python database.py
#    -> "Database initialised at: .../news.db"

# 4. Run one aggregation pass (this will take a few minutes the first
#    time since every new article costs ~4.5s of throttling)
python aggregator.py
#    watch aggregator.log or the console for progress

# 5. Start the website
python app.py
#    -> open http://127.0.0.1:5000
```

You should see articles appear under "All" and under their assigned
category tabs. If a tab is empty, that's expected until enough feeds
produce articles in that category.

### Sanity-check the categorizer

Before scaling up to hundreds of feeds, run `aggregator.py` against the
~90 starter feeds in `feeds.py` and spot-check 20–30 articles per
category in the web UI. If you see obvious misclassifications, tighten
the `SYSTEM_INSTRUCTION` in `aggregator.py` (add a clarifying example)
before growing the feed list — it's much cheaper to fix the prompt now
than to reclassify thousands of already-stored articles later.

---

## 2. Growing feeds.py to ~1,000 sources

Do this incrementally:

1. Add 50–100 feeds at a time to the `FEEDS` list in `feeds.py`.
2. Run `python aggregator.py` and check `aggregator.log` for failures —
   `record_feed_result()` also tracks failing feeds in the
   `feed_health` table so you can query it directly:
   ```bash
   sqlite3 news.db "SELECT feed_url, error_count, last_error FROM feed_health WHERE error_count > 3;"
   ```
3. Drop or fix any feed with a persistently high `error_count`.
4. Repeat until you're at your target count.

At ~1,000 feeds with a 30-minute schedule, most runs will find very few
*new* articles per feed (since most entries were already seen), so
typical run time stays reasonable. The first few runs after adding a
big batch of new feeds will be slower because everything in them is new.

---

## 3. Deploying to a budget VPS

These steps assume **Ubuntu 22.04/24.04** on Hetzner or DigitalOcean.
Server names below use `deploy` as the Linux user — change if you like.

### 3.1 Provision the server

- Hetzner: choose the **CX22** plan (cheapest with enough RAM for
  gunicorn + nginx + SQLite comfortably), Ubuntu 24.04 image.
- DigitalOcean: the **$6/month Basic Droplet** (1GB RAM) also works but
  is tighter — add a swap file (step 3.2) to be safe.

### 3.2 Base server setup

```bash
ssh root@your-server-ip

adduser deploy
usermod -aG sudo deploy
su - deploy

# Optional but recommended on 1GB RAM droplets: add 1GB swap
sudo fallocate -l 1G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

sudo apt update && sudo apt install -y python3-venv python3-pip nginx sqlite3 git ufw

# Firewall: only allow SSH + web traffic
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable
```

### 3.3 Upload the project & install dependencies

```bash
# from your local machine
scp -r news_aggregator deploy@your-server-ip:/home/deploy/

# back on the server
cd /home/deploy/news_aggregator
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
nano .env        # paste your real GEMINI_API_KEY

python database.py     # creates news.db
python aggregator.py   # first data pull (run manually once to verify it works)
```

### 3.4 Run the website permanently (systemd + gunicorn)

```bash
sudo cp deploy/news-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now news-web.service
sudo systemctl status news-web.service   # should say "active (running)"
```

### 3.5 Run the aggregator on a schedule (systemd timer)

Using a systemd timer instead of a long-lived background process avoids
two aggregator runs ever overlapping, and gives you `systemctl status` /
`journalctl` visibility for free.

```bash
sudo cp deploy/news-aggregator.service /etc/systemd/system/
sudo cp deploy/news-aggregator.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now news-aggregator.timer

# Check it's scheduled:
systemctl list-timers | grep news-aggregator

# Watch a live run:
journalctl -u news-aggregator.service -f
```

(Equivalent cron alternative, if you prefer: `crontab -e` on the
`deploy` user and add
`*/30 * * * * /home/deploy/news_aggregator/venv/bin/python /home/deploy/news_aggregator/aggregator.py >> /home/deploy/news_aggregator/cron.log 2>&1`
— but the systemd timer above is recommended since it won't stack
overlapping runs.)

### 3.6 Put nginx in front of gunicorn + free HTTPS

```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/news-aggregator
sudo nano /etc/nginx/sites-available/news-aggregator   # set server_name
sudo ln -s /etc/nginx/sites-available/news-aggregator /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

If you have a domain pointed at the server's IP:

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d yourdomain.com
```

Certbot edits the nginx config to serve HTTPS and auto-renews the
certificate for free. If you don't have a domain, the site is still
reachable at `http://your-server-ip/`.

### 3.7 Verify everything

- Visit your domain/IP — the dashboard should load with category tabs.
- `sudo systemctl status news-web.service` — should be active.
- `systemctl list-timers | grep news-aggregator` — shows next scheduled run.
- `tail -f /home/deploy/news_aggregator/aggregator.log` — watch new
  articles being classified in real time during a run.

---

## 4. Ongoing maintenance

- **Back up `news.db` occasionally** (`sqlite3 news.db ".backup backup.db"`)
  — it's your only copy of everything classified so far.
- **Watch `feed_health`** for feeds that silently died (site redesign,
  feed URL moved, etc.) and update `feeds.py` accordingly.
- **Watch your Gemini quota** in Google AI Studio if you scale beyond
  ~1,000 feeds or shorten the polling interval — the free tier limit is
  requests **per minute**, so a burst of many new articles in one run is
  fine, it just takes longer (throttled to ~13 req/min in this code);
  what would cost money is exceeding Google's daily/monthly free-tier
  caps, so check the current limits on their pricing page periodically.
- **Log rotation**: `aggregator.log` and the gunicorn logs will grow
  over time. A simple `logrotate` config (or periodically truncating
  them) keeps disk usage in check on a small VPS.

## 5. File map

```
news_aggregator/
├── config.py              # categories, rate limits, paths
├── database.py            # SQLite schema + dedup/query helpers
├── feeds.py                # list of (source_name, feed_url) — grow to ~1000
├── aggregator.py           # fetch → dedup → Gemini classify → save
├── app.py                  # Flask dashboard (category tabs, pagination)
├── templates/
│   ├── base.html            # layout, nav tabs
│   └── index.html           # article grid + pagination
├── requirements.txt
├── .env.example
└── deploy/
    ├── news-web.service      # systemd: gunicorn web app (always on)
    ├── news-aggregator.service  # systemd: one-shot aggregator run
    ├── news-aggregator.timer   # systemd: triggers the above every 30 min
    └── nginx.conf              # reverse proxy + certbot target
```
