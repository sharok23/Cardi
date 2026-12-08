"""Cardamom auction bot (small cardamom e-auctions, Puttady / Bodinayakanur).

Each run:
  1. reads the Spices Board auction data,
  2. sends any newly posted auction day to Telegram (+ a price alert if set),
  3. answers Telegram commands sent since the last run,
  4. writes docs/data.json for the dashboard.

Environment:
  TELEGRAM_BOT_TOKEN   token from @BotFather
  TELEGRAM_CHAT_ID     your chat id (python3 bot.py chat-id)
  ALERT_ABOVE          optional, alert when an auction's avg price is >= this (₹/kg)
  ALERT_BELOW          optional, alert when an auction's avg price is <= this (₹/kg)

Local use:
  python3 bot.py preview            print the latest day's message, send nothing
  python3 bot.py preview /month     print what a command would reply
  python3 bot.py preview ml /week   the same, in Malayalam
  python3 bot.py chat-id            show your chat id
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

import auction as A

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state.json")
DATA = os.path.join(HERE, "docs", "data.json")

# Buttons shown under the message box in Telegram
KEYBOARD = json.dumps({
    "keyboard": [["/today", "/week", "/month"], ["/year", "/report", "/help"], ["English", "മലയാളം"]],
    "resize_keyboard": True,
    "is_persistent": True,
})

LANG_WORDS = {
    "/english": "en", "/en": "en", "english": "en",
    "/malayalam": "ml", "/ml": "ml", "malayalam": "ml", "മലയാളം": "ml",
}


# ---------- Telegram ----------

def telegram(method, **params):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = urllib.parse.urlencode(params).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=30) as r:
        return json.load(r)


def split_message(text, limit=4000):
    """Split into Telegram-sized parts (4096 max), never inside a <pre> table."""
    parts, cur, in_pre = [], "", False
    for line in text.split("\n"):
        if not in_pre and cur and len(cur) + len(line) + 1 > limit:
            parts.append(cur)
            cur = ""
        cur += line + "\n"
        in_pre = (in_pre or "<pre>" in line) and "</pre>" not in line
    parts.append(cur)
    return parts


def send(text, chat_id=None):
    chat_id = chat_id or os.environ["TELEGRAM_CHAT_ID"]
    for p in split_message(text):
        res = telegram("sendMessage", chat_id=chat_id, text=p, parse_mode="HTML", reply_markup=KEYBOARD)
        if not res.get("ok"):
            raise RuntimeError(f"Telegram error: {res}")


# ---------- commands ----------

def parse_date(s):
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def answer(rows, text, lang="en"):
    words = text.strip().split()
    if not words:
        return A.t(lang, "help")
    cmd = words[0].lower().split("@")[0]
    latest = max(r["date"] for r in rows)
    today = date.today()
    if cmd in ("/today", "/latest"):
        return A.day_message(rows, latest, lang)
    periods = {"/week": 7, "/month": 30, "/year": 365}
    if cmd in periods:
        n = periods[cmd]
        return A.period_message(rows, str(today - timedelta(days=n - 1)), str(today), cmd[1:], lang)
    if cmd == "/from":
        d1 = parse_date(words[1]) if len(words) > 1 else None
        d2 = parse_date(words[2]) if len(words) > 2 else today
        if not d1 or not d2:
            return A.t(lang, "bad_dates")
        if d1 > d2:
            d1, d2 = d2, d1
        return A.period_message(rows, str(d1), str(d2), "custom", lang)
    if cmd == "/report":
        n = int(words[1]) if len(words) > 1 and words[1].isdigit() else 90
        return A.report_card_message(rows, max(1, min(n, 5000)), lang)
    return A.t(lang, "help")


def handle_commands(rows, state):
    my_chat = str(os.environ["TELEGRAM_CHAT_ID"])
    res = telegram("getUpdates", offset=state.get("offset", 0), timeout=0)
    for u in res.get("result", []):
        state["offset"] = u["update_id"] + 1
        msg = u.get("message") or {}
        if str(msg.get("chat", {}).get("id")) != my_chat:
            continue  # only answer you (or your group)
        text = msg.get("text", "").strip()
        key = text.lower().split("@")[0]
        if key in LANG_WORDS:
            state["lang"] = LANG_WORDS[key]
            lang = state["lang"]
            send(A.t(lang, "lang_set") + "\n\n" + A.t(lang, "help"), my_chat)
            print("Language:", lang)
        elif text.startswith("/") or key in ("hi", "hello", "help"):
            send(answer(rows, text, state.get("lang", "en")), my_chat)
            print("Answered:", text)


# ---------- main ----------

def load_state():
    if os.path.exists(STATE):
        with open(STATE) as f:
            return json.load(f)
    return None


def save_state(state):
    with open(STATE, "w") as f:
        json.dump(state, f)


def write_dashboard(rows):
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    new = json.dumps(A.dashboard_json(rows), separators=(",", ":"))
    old = open(DATA).read() if os.path.exists(DATA) else ""
    if new != old:
        with open(DATA, "w") as f:
            f.write(new)


def show_chat_id():
    updates = telegram("getUpdates").get("result", [])
    ids = {(u["message"]["chat"]["id"], u["message"]["chat"].get("title") or "you") for u in updates if "message" in u}
    if not ids:
        print("No messages yet. Open your bot in Telegram, send it 'hi', then run this again.")
    for i, who in ids:
        print(f"TELEGRAM_CHAT_ID for {who}: {i}")


def num_env(name):
    v = os.environ.get(name, "").strip()
    return float(v) if v else None


def main():
    args = sys.argv[1:]
    if args[:1] == ["chat-id"]:
        return show_chat_id()

    rows = A.fetch()

    if args[:1] == ["preview"]:
        lang = "en"
        if "ml" in args[1:]:
            args.remove("ml")
            lang = "ml"
        if len(args) > 1:
            print(answer(rows, " ".join(args[1:]), lang))
        else:
            latest = max(r["date"] for r in rows)
            print(A.day_message(rows, latest, lang))
            alert = A.alert_message(rows, latest, num_env("ALERT_ABOVE"), num_env("ALERT_BELOW"), lang)
            if alert:
                print("\n" + alert)
        return

    state = load_state()
    if state is None:  # first run: send only the latest day, mark the rest as seen
        latest = max(r["date"] for r in rows)
        state = {"sent_ids": [r["id"] for r in rows if r["date"] != latest], "offset": 0}
    sent = set(state["sent_ids"])

    try:
        # answer commands first, so a language change applies to new results too
        handle_commands(rows, state)
        lang = state.get("lang", "en")
        for day in sorted({r["date"] for r in rows if r["id"] not in sent}):
            send(A.day_message(rows, day, lang))
            alert = A.alert_message(rows, day, num_env("ALERT_ABOVE"), num_env("ALERT_BELOW"), lang)
            if alert:
                send(alert)
            sent.update(r["id"] for r in rows if r["date"] == day)
            print("Sent", day)
    finally:
        state["sent_ids"] = sorted(sent, key=int)
        save_state(state)
        write_dashboard(rows)

if __name__ == "__main__":
    main()
