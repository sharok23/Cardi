# Cardamom auction bot

Daily small cardamom e-auction results (Puttady / Bodinayakanur) from the
Spices Board of India, sent to Telegram, plus a dashboard. Free to run.

## What it does

- **New results:** about 10 minutes after the Spices Board posts an auction, you get a
  Telegram message: most lots, highest price, best average, the market total and sold %,
  and each auction compared with yesterday and with the auctioneer's own last auction.
- **Price alert:** a separate 🚨 message when an auction's average price is above or
  below the prices you set.
- **Commands:** send these to the bot (it replies within about 10 minutes):
  `/today` `/week` `/month` `/year` `/from 01-11-2026 30-11-2026` `/report` `/report 365` `/help`
  (they also appear as buttons under the message box).
- **Tables:** numbers are shown in aligned rows and columns, readable on a phone.
- **English / മലയാളം:** tap the *മലയാളം* button (or send `/malayalam`) to get every message
  in Malayalam; tap *English* (or `/english`) to switch back. Auctioneer names stay in English.
- **Dashboard:** charts and tables for any dates and any auctioneer, with all data since 2014.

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
```

## Notes

- GitHub's timer can start a run a few minutes late.
- Rows the Spices Board posts with a missing price are skipped until they fix them.
- If the Spices Board changes its website, `auction.py` → `fetch()` needs a small fix.
