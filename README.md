# Cardamom auction bot

Daily small cardamom e-auction results (Puttady / Bodinayakanur) from the
Spices Board of India, sent to Telegram, plus a dashboard. Free to run.

## What it does

- **Results at 2 PM and 7 PM (India time):** a Telegram message with the market total,
  the top auctions and a table of every auction, compared with the day before and with
  each auctioneer's own last auction. Nothing is sent before 2 PM; one message between
  2 PM and 7 PM, one after 7 PM.
- **Price alert:** a separate 🚨 message when an auction's average price is above or
  below the prices you set.
- **Instant replies:** the bot stays connected and answers at once. Tap **☰ Menu** for
  every option, or type: `/today` (today's auctions only) `/latest` (last auction day in full)
  `/week` `/month` `/year` `/from 01-11-2026 30-11-2026` `/report` `/report 365` `/help`
- **🗓 Next auctions:** `/next` (or ☰ Menu → 🗓 Next auctions) shows the next auction of
  every auctioneer from the Spices Board schedule (published 2–3 days ahead): date, session
  time (morning 9:30 AM – 1:30 PM, afternoon 1:30 PM – 5:30 PM IST) and how soon. Each
  auctioneer's page also shows its next auction.
- **⭐ Auctioneers:** tap a name to see its last 10 / 25 / 50 auctions in a table
  (lots, sold %, average and highest price) and how it compares with the market.
  Your ⭐ shortlist (starts with MAS, KCPMC and Spice More, Kumily) is shown first and
  starred in the daily message; add or remove names with the button under each auctioneer.
  Or type `/auctioneer mas`, `/auctioneer kcpmc` …
- **English / മലയാളം:** tap *മലയാളം* (or `/malayalam`); *English* (or `/english`) switches back.
- **Dashboard:** charts and tables for any dates and any auctioneer, with all data since 2014.

## How it runs

A GitHub Actions run listens to Telegram for about 5 h 40 min, then the next run takes
over (a timer every 30 minutes keeps one waiting; the extra waiting runs show as
*cancelled* in the Actions tab — that is normal). State (what was sent, your language,
your shortlist) is saved in `state.json`.

## Setup (one time, about 15 minutes)

1. **Make the bot.** In Telegram, open **@BotFather**, send `/newbot` and follow the steps.
   Copy the token it gives you.
2. **Find your chat id.** Open your new bot and send it `hi`. Then, on your Mac:
   ```
   cd ~/cardamom-auction-bot
   TELEGRAM_BOT_TOKEN=<your token> python3 bot.py chat-id
   ```
3. **Put it on GitHub.** Create a **public** repository on your personal GitHub account
   (public = free unlimited runs and a free dashboard page; your token stays secret).
   Push this folder to it.
4. **Add the secrets.** Repository → Settings → Secrets and variables → Actions:
   - *Secrets* tab: `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`
   - *Variables* tab (optional): `ALERT_ABOVE` (e.g. `3000`) and/or `ALERT_BELOW` (e.g. `2500`)
5. **Turn on the dashboard.** Settings → Pages → Source: *Deploy from a branch*,
   Branch: `main`, folder `/docs`. The page will be at `https://<your-username>.github.io/<repo-name>/`.
6. **Start it.** Actions tab → *Cardamom auction bot* → *Run workflow*. You get the latest
   auction day at once; after that it runs every 10 minutes by itself.

## Try it on your Mac

```
python3 bot.py preview            # the daily message, nothing sent
python3 bot.py preview /month     # what a command replies
python3 bot.py preview /report 90
python3 bot.py preview ml /week   # in Malayalam
python3 bot.py preview /auctioneer mas
```

## Notes

- GitHub's timer can start a run late; replies can pause for a few minutes while one run hands over to the next.
- Rows the Spices Board posts with a missing price are skipped until they fix them.
- If the Spices Board changes its website, `auction.py` → `fetch()` needs a small fix.
