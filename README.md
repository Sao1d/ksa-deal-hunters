# KSA Deal Hunters 🇸🇦
High-frequency automated deal-hunting system targeting refurbished deals in Saudi Arabia (SAR currency). Scans Amazon.sa, Noon.com, and Jarir Bookstore KSA for massive discounts (>50%) and broadcasts verified deals via Telegram.

## Features

- **4-Module Sub-Agent Architecture**:
  1. `amazon_noon_scout.py` - Amazon.sa Renewed & Noon KSA Renewed
  2. `minutes_scout.py` - Noon Minutes Express Flash Deals
  3. `jarir_scout.py` - Jarir Bookstore Refurbished / Open Box
  4. `telegram_bot.py` - strict >50% filter + deduplication + Telegram broadcast

- **Strict Filter Rules**:
  - Only deals with >50% discount are posted
  - Automatic deduplication via `data/posted_deals.json`
  - Quality checks for fake inflated prices and cheap accessories

- **cloud-ready**: GitHub Actions runs every 10 minutes, automatically commits state updates

## Project Structure

```
ksa-deal-hunters/
├── scouts/
│   ├── amazon_noon_scout.py   # Amazon.sa + Noon Renewed
│   ├── minutes_scout.py       # Noon Minutes
│   └── jarir_scout.py         # Jarir Bookstore
├── broadcaster/
│   └── telegram_bot.py        # Aggregation + Telegram HTML formatter
├── data/
│   └── posted_deals.json      # Persistent state (committed to repo)
├── .github/
│   └── workflows/
│       └── deal_hunter.yml    # GitHub Actions config
├── main.py                    # Orchestrates all scouts
├── requirements.txt
├── .env.example
└── README.md
```

## Quick Start (Local)

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Telegram Bot

1. Create a Telegram Bot via [@BotFather](https://t.me/BotFather)
2. Create a Channel (@YourChannel) and make it public (for @username URL)
3. Get your `BOT_TOKEN` and `CHANNEL_ID`:
   ```bash
   # BOT_TOKEN: /newbot -> copy token
   # CHANNEL_ID: send /start to your channel, check: https://api.telegram.org/bot<TOKEN>/getUpdates
   ```

### 3. Setup Environment

```bash
# Copy example env file
cp .env.example .env

# Edit .env with your credentials
nano .env  # or notepad .env
```

### 4. Run Test

```bash
# Test connection and post ONE sample deal (bypasses 50% filter)
python main.py --test true --bypass-filter true

# Run live scouting with strict filter
python main.py
```

## Deployment to GitHub

### 1. Initialize Git

```bash
cd ksa-deal-hunters
git init
git add .
git commit -m "initial: KSA deal hunter setup"
```

### 2. Push to GitHub

**Option A: Use `gh` CLI (recommended)**
```bash
# Create repo on GitHub first, then:
gh repo create ksa-deal-hunters --public --source=. --push
```

**Option B: Via gh repo create web**
```
Visit https://github.com/new and create "ksa-deal-hunters" (public recommended)
```

### 3. Configure GitHub Secrets

Navigate to your repo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

Add two secrets:
- **TELEGRAM_BOT_TOKEN**: Your bot token from BotFather
- **TELEGRAM_CHANNEL_ID**: Your channel ID (e.g., `-1001234567890` or `@username`)

### 4. Enable GitHub Actions

Push changes to trigger the workflow:
```bash
git push origin master
```

Visit **Actions** tab to monitor runs.

### 5. Verify Schedule

- Workflow should trigger every 10 minutes (`cron: '*/10 * * * *'`)
- Check Actions logs for successful posts
- Verify `data/posted_deals.json` updates

## Important Notes

- **Public Repo Required**: GitHub Actions provides FREE minutes for public repos
- **Anti-Scraping**: Sites may block if too aggressive. The `--test` mode provides mock fallbacks.
- **Rate Limits**: Telegram has default flood limits (30 messages/min for Testing bots).
- **State Persistence**: `data/posted_deals.json` contains a history - if you want fresh listings, clear it by deleting the file.

## Troubleshooting

**Flow error in GitHub Actions**: Check log, ensure secrets are set correctly.

**No deals posted**: Sites may have blocked scraping. Use `--test true` mode to verify Telegram connection works, or adjust user-agent/headers.

**Daily execution quota exceeded**: Switch repo to Public or use Actions paid minutes.

## License

MIT License - feel free to use for your own projects.
