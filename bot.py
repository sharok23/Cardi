"""Cardamom auction bot (small cardamom e-auctions, Puttady / Bodinayakanur).

What it does:
  - replies to Telegram commands and buttons straight away (while it is listening),
  - sends new auction results at 2 PM and 7 PM India time (+ a price alert if set),
  - writes docs/data.json for the dashboard.

Environment:
  TELEGRAM_BOT_TOKEN   token from @BotFather
  TELEGRAM_CHAT_ID     your chat id (python3 bot.py chat-id)
  ALERT_ABOVE          optional, alert when an auction's avg price is >= this (₹/kg)
  ALERT_BELOW          optional, alert when an auction's avg price is <= this (₹/kg)

Use:
  python3 bot.py listen 340         listen for 340 minutes (what GitHub runs)
  python3 bot.py                    one quick pass: waiting commands + due results
  python3 bot.py preview            print the latest day's message, send nothing
  python3 bot.py preview /month     print what a command would reply
  python3 bot.py preview ml /week   the same, in Malayalam
  python3 bot.py chat-id            show your chat id
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import auction as A

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state.json")
DATA = os.path.join(HERE, "docs", "data.json")

IST = timezone(timedelta(hours=5, minutes=30))
SEND_HOURS = (14, 19)          # 2 PM and 7 PM India time
CHECK_EVERY = 10 * 60          # read the Spices Board page every 10 minutes
SAVE_EVERY = 30 * 60           # save state to GitHub every 30 minutes (if changed)
CODE_FILES = ["bot.py", "auction.py", ".github"]

LANG_WORDS = {
    "/english": "en", "/en": "en", "english": "en",
    "/malayalam": "ml", "/ml": "ml", "malayalam": "ml", "മലയാളം": "ml",
}
AUC_WORDS = {"/auctioneers", "/auctioneer", "/a", "auctioneers", "⭐ auctioneers", "⭐ ലേലക്കാർ", "ലേലക്കാർ"}


MENU_WORDS = {"☰ menu", "☰ മെനു", "menu", "/menu", "/start"}
NEXT_WORDS = {"/next", "/schedule", "/dates"}
SCHEDULE_EVERY = 10 * 60       # read the auction schedule at most every 10 minutes
_schedule = {"at": 0, "data": None}


def schedule(rows):
    """Upcoming auctions from the Spices Board schedule (kept 10 minutes); None if not reachable."""
    if time.time() - _schedule["at"] >= SCHEDULE_EVERY or _schedule["data"] is None:
        try:
            _schedule["data"] = A.fetch_schedule(A.auctioneer_names(rows, days=3650), datetime.now(IST).date())
            _schedule["at"] = time.time()
        except Exception as e:
            print("Auction schedule not reachable:", e)
    return _schedule["data"]


def now_ist():
    return datetime.now(IST).replace(tzinfo=None)


def keyboard(lang):
    """The one button under the message box."""
    return json.dumps({
        "keyboard": [["☰ മെനു" if lang == "ml" else "☰ Menu"]],
        "resize_keyboard": True,
        "is_persistent": True,
    })


def menu_buttons(lang):
    m = lambda k, cmd: (A.t(lang, k), "m:" + cmd)
    return [
        [m("m_today", "/today"), m("m_latest", "/latest")],
        [m("m_next", "/next")],
        [m("m_week", "/week"), m("m_month", "/month"), m("m_year", "/year")],
        [m("m_auc", "/auctioneers"), m("m_report", "/report")],
        [("English", "m:/english"), ("മലയാളം", "m:/malayalam"), m("m_help", "/help")],
    ]


# ---------- Telegram ----------

def telegram(method, timeout=30, **params):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = urllib.parse.urlencode(params).encode()
    for attempt in range(3):  # retry when the connection drops
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:  # Telegram explains errors in the body
            return json.load(e)
        except OSError:
            if attempt == 2:
                raise
            time.sleep(3)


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


def send(text, chat_id, lang="en", buttons=None):
    """buttons: inline buttons under the last part, as [[(label, data), ...], ...]."""
    parts = split_message(text)
    for i, p in enumerate(parts):
        markup = keyboard(lang)
        if buttons and i == len(parts) - 1:
            markup = inline(buttons)
        res = telegram("sendMessage", chat_id=chat_id, text=p, parse_mode="HTML", reply_markup=markup)
        if not res.get("ok"):
            raise RuntimeError(f"Telegram error: {res}")


# ---------- commands and buttons ----------

def parse_date(s):
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def stars(state):
    return state.setdefault("shortlist", list(A.DEFAULT_SHORTLIST))


def code(name):
    return hashlib.md5(name.encode()).hexdigest()[:10]


def picker(rows, state):
    """Inline buttons: shortlist first, then everyone else, two per row."""
    names = A.auctioneer_names(rows)
    fav = list(stars(state))
    rest = [n for n in names if n not in fav]
    btns = [("⭐ " + A.short(n), "a:" + code(n)) for n in fav] + [(A.short(n), "a:" + code(n)) for n in rest]
    return [btns[i:i + 2] for i in range(0, len(btns), 2)]


def detail_buttons(name, n, state, lang, open_=False):
    """Under an auctioneer: one ⚙️ Options button, or the options themselves."""
    c = code(name)
    if not open_:
        return [[(A.t(lang, "btn_options"), f"o:{c}:{n}")]]
    fav = name in stars(state)
    return [
        [(A.t(lang, "btn_last").format(n=x), f"a:{c}:{x}") for x in (10, 25, 50) if x != n],
        [(A.t(lang, "btn_remove" if fav else "btn_add"), f"s:{c}:{n}")],
        [(A.t(lang, "btn_back"), "list"), (A.t(lang, "btn_close"), f"c:{c}:{n}")],
    ]


def key_of(text):
    return text.strip().lower().split("@")[0]


def answer(rows, text, state):
    """Reply to a typed command: (text, inline buttons or None)."""
    lang = state.get("lang", "en")
    words = text.strip().split()
    if not words:
        return A.t(lang, "help"), None
    cmd = words[0].lower().split("@")[0]
    latest = max(r["date"] for r in rows)
    today = datetime.now(IST).date()
    if cmd == "/today":
        return A.today_message(rows, str(today), lang, stars(state)), None
    if cmd == "/latest":
        everyone = (len(words) > 1 and words[1].lower() == "all") or not stars(state)
        names = A.auctioneer_names(rows) if everyone else stars(state)
        other = ("latest_btn_mine", "/latest") if everyone else ("latest_btn_all", "/latest all")
        buttons = [[(A.t(lang, other[0]), "m:" + other[1])]] if stars(state) else None
        return A.latest_message(rows, names, lang, stars(state), everyone), buttons
    if cmd in NEXT_WORDS:
        return A.next_message(schedule(rows), now_ist(), lang, stars(state)), None
    if cmd == "/day":
        return A.day_message(rows, latest, lang, stars(state)), None
    if key_of(text) in MENU_WORDS:
        return A.t(lang, "menu"), menu_buttons(lang)
    periods = {"/week": 7, "/month": 30, "/year": 365}
    if cmd in periods:
        n = periods[cmd]
        return A.period_message(rows, str(today - timedelta(days=n - 1)), str(today), cmd[1:], lang), None
    if cmd == "/from":
        d1 = parse_date(words[1]) if len(words) > 1 else None
        d2 = parse_date(words[2]) if len(words) > 2 else today
        if not d1 or not d2:
            return A.t(lang, "bad_dates"), None
        if d1 > d2:
            d1, d2 = d2, d1
        return A.period_message(rows, str(d1), str(d2), "custom", lang), None
    if cmd == "/report":
        n = int(words[1]) if len(words) > 1 and words[1].isdigit() else 90
        return A.report_card_message(rows, max(1, min(n, 5000)), lang), None
    if text.strip().lower() in AUC_WORDS or cmd in AUC_WORDS:
        query = " ".join(words[1:]) if cmd.startswith("/") else ""
        if query:
            name = A.find_auctioneer(rows, query)
            if not name:
                return A.t(lang, "auc_search_none").format(q=A.esc(query)), picker(rows, state)
            return (A.auctioneer_message(rows, name, 10, lang, stars(state), schedule(rows), now_ist()),
                    detail_buttons(name, 10, state, lang))
        return A.t(lang, "pick"), picker(rows, state)
    return A.t(lang, "help"), None


def on_button(rows, data, state):
    """Reply to a tapped inline button.

    Returns (text, buttons, notice, mode): mode "new" sends a new message,
    "edit" replaces the tapped message, "buttons" changes only its buttons.
    """
    lang = state.get("lang", "en")
    kind, c, size = (data.split(":") + ["", ""])[:3]
    name = next((n for n in A.auctioneer_names(rows, days=36500) if code(n) == c), None)
    if kind not in ("a", "s", "o", "c") or not name:
        return A.t(lang, "pick"), picker(rows, state), "", "new"
    n = int(size) if size.isdigit() else 10
    if kind in ("o", "c"):  # open / hide the options
        return None, detail_buttons(name, n, state, lang, open_=kind == "o"), "", "buttons"
    notice = ""
    if kind == "s":  # add to / remove from shortlist
        fav = stars(state)
        if name in fav:
            fav.remove(name)
            notice = A.t(lang, "removed")
        else:
            fav.append(name)
            notice = A.t(lang, "added")
    mode = "new" if kind == "a" and not size else "edit"  # from the list: new message
    text = A.auctioneer_message(rows, name, n, lang, stars(state), schedule(rows), now_ist())
    return text, detail_buttons(name, n, state, lang), notice, mode


def inline(buttons):
    return json.dumps({"inline_keyboard": [[{"text": l, "callback_data": d} for l, d in row] for row in buttons]})


def handle_update(u, rows, state, my_chat):
    """One Telegram update: a message or a tapped button."""
    lang = state.get("lang", "en")
    if "callback_query" in u:
        q = u["callback_query"]
        if str((q.get("message") or {}).get("chat", {}).get("id")) != my_chat:
            return
        data = q.get("data", "")
        if data.startswith("m:"):  # a ☰ Menu choice: same as typing the command
            telegram("answerCallbackQuery", callback_query_id=q["id"])
            on_text(data[2:], rows, state, my_chat)
            return
        text, buttons, notice, mode = on_button(rows, data, state)
        telegram("answerCallbackQuery", callback_query_id=q["id"], text=notice)
        where = {"chat_id": my_chat, "message_id": q["message"]["message_id"]}
        if mode == "buttons":
            telegram("editMessageReplyMarkup", reply_markup=inline(buttons), **where)
        elif mode == "edit" and len(text) < 4000:
            res = telegram("editMessageText", text=text, parse_mode="HTML", reply_markup=inline(buttons), **where)
            if not res.get("ok") and "not modified" not in str(res):
                send(text, my_chat, lang, buttons)
        else:
            send(text, my_chat, lang, buttons)
        print("Button:", q.get("data"))
        return
    msg = u.get("message") or {}
    if str(msg.get("chat", {}).get("id")) != my_chat:
        print("Ignored a message from another chat (check TELEGRAM_CHAT_ID)")
        return
    on_text(msg.get("text", "").strip(), rows, state, my_chat)


def on_text(text, rows, state, my_chat):
    key = key_of(text)
    if key in LANG_WORDS:
        state["lang"] = lang = LANG_WORDS[key]
        send(A.t(lang, "lang_set"), my_chat, lang)  # also relabels the ☰ Menu button
        send(A.t(lang, "menu"), my_chat, lang, menu_buttons(lang))
        print("Language:", lang)
    elif text.startswith("/") or key in ("hi", "hello", "help") or key in AUC_WORDS or key in MENU_WORDS:
        reply, buttons = answer(rows, text, state)
        send(reply, my_chat, state.get("lang", "en"), buttons)
        print("Answered:", text)
    else:
        print("Ignored text that is not a command")


def handle_updates(rows, state, wait=0):
    """Read new messages; with wait > 0 Telegram holds the request open until one arrives."""
    my_chat = str(os.environ["TELEGRAM_CHAT_ID"])
    res = telegram_get_updates(state.get("offset", 0), wait)
    if not res.get("ok"):
        raise RuntimeError(f"Telegram error: {res}")
    for u in res.get("result", []):
        state["offset"] = u["update_id"] + 1
        try:
            handle_update(u, rows, state, my_chat)
        except Exception as e:  # one bad message must not stop the bot
            print("Could not answer:", e)


def telegram_get_updates(offset, wait):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    url = f"https://api.telegram.org/bot{token}/getUpdates"
    data = urllib.parse.urlencode({"offset": offset, "timeout": wait}).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=wait + 20) as r:
        return json.load(r)


# ---------- results at 2 PM and 7 PM ----------

def current_slot(now):
    """The 2 PM / 7 PM send time we are in, e.g. '2026-12-08 14'; None before 2 PM."""
    for h in sorted(SEND_HOURS, reverse=True):
        if now.hour >= h:
            return f"{now.date()} {h}"
    return None


def send_results(rows, state, now=None):
    """Send results posted since the last send, at most once per 2 PM / 7 PM slot.

    Nothing is sent before 2 PM. Between 2 PM and 7 PM one message goes (as soon
    as results are posted); after 7 PM one more. Anything posted later waits for
    the next day's 2 PM.
    """
    now = now or datetime.now(IST)
    sent = set(state["sent_ids"])
    new_days = sorted({r["date"] for r in rows if r["id"] not in sent})
    slot = current_slot(now)
    done = state.setdefault("slots_done", [])
    if not new_days or not slot or slot in done:
        return
    my_chat = str(os.environ["TELEGRAM_CHAT_ID"])
    lang = state.get("lang", "en")
    note = A.t(lang, "update_2pm" if slot.endswith(" 14") else "update_7pm")
    for day in new_days:
        send(A.day_message(rows, day, lang, stars(state), note), my_chat, lang)
        alert = A.alert_message(rows, day, num_env("ALERT_ABOVE"), num_env("ALERT_BELOW"), lang)
        if alert:
            send(alert, my_chat, lang)
        sent.update(r["id"] for r in rows if r["date"] == day)
        print("Sent", day, "for slot", slot)
    state["sent_ids"] = sorted(sent, key=int)
    state["slots_done"] = (done + [slot])[-10:]


# ---------- state, dashboard, saving to GitHub ----------

def load_state(rows):
    if os.path.exists(STATE):
        with open(STATE) as f:
            return json.load(f)
    # first run ever: count everything so far as already sent
    return {"sent_ids": [r["id"] for r in rows], "offset": 0}


def save_state(state):
    with open(STATE, "w") as f:
        json.dump(state, f, ensure_ascii=False)


def write_dashboard(rows):
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    new = json.dumps(A.dashboard_json(rows), separators=(",", ":"))
    old = open(DATA).read() if os.path.exists(DATA) else ""
    if new != old:
        with open(DATA, "w") as f:
            f.write(new)


def git(*args):
    return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True)


def push_state():
    """On GitHub: commit state.json and docs/data.json if they changed."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    git("add", "state.json", "docs/data.json")
    if git("diff", "--cached", "--quiet").returncode == 0:
        return
    git("commit", "-q", "-m", "Update auction state")
    for _ in range(3):
        if git("pull", "-q", "--rebase").returncode == 0 and git("push", "-q").returncode == 0:
            print("Saved state to GitHub")
            return
        time.sleep(5)
    print("Could not save state to GitHub this time")


def code_changed():
    """True when new bot code was pushed: stop, so the next run starts with it."""
    if not os.environ.get("GITHUB_ACTIONS") or git("fetch", "-q", "origin", "main").returncode:
        return False
    return git("diff", "--quiet", "HEAD", "origin/main", "--", *CODE_FILES).returncode == 1


def start_next_run():
    """On GitHub: queue the next run now, so the bot does not wait for the timer
    (GitHub often skips scheduled runs). It starts as soon as this one ends."""
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not (os.environ.get("GITHUB_ACTIONS") and token and repo):
        return
    url = f"https://api.github.com/repos/{repo}/actions/workflows/auction.yml/dispatches"
    req = urllib.request.Request(url, data=json.dumps({"ref": "main"}).encode(), method="POST", headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    })
    try:
        urllib.request.urlopen(req, timeout=30).close()
        print("Queued the next run")
    except Exception as e:
        print("Could not queue the next run (the timer will start one):", e)


def fetch_or_keep(rows):
    try:
        return A.fetch()
    except Exception as e:
        if rows is None:
            raise
        print("Spices Board page not reachable, using the last data:", e)
        return rows


# ---------- main ----------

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


def preview(rows, args):
    state = {"lang": "en", "shortlist": list(A.DEFAULT_SHORTLIST)}
    if "ml" in args:
        args.remove("ml")
        state["lang"] = "ml"
    if args:
        text, buttons = answer(rows, " ".join(args), state)
        print(text)
        if buttons:
            print("\n[buttons] " + " | ".join(l for row in buttons for l, _ in row))
        return
    latest = max(r["date"] for r in rows)
    print(A.day_message(rows, latest, state["lang"], state["shortlist"], A.t(state["lang"], "update_2pm")))


def listen(minutes):
    stop_at = time.time() + minutes * 60
    rows = fetch_or_keep(None)
    state = load_state(rows)
    last_check = last_save = time.time()
    print(f"Listening for {minutes:.0f} minutes")
    try:
        while time.time() < stop_at:
            if time.time() - last_check >= CHECK_EVERY:
                rows = fetch_or_keep(rows)
                last_check = time.time()
                if code_changed():
                    print("New bot code on GitHub: stopping so the next run uses it")
                    break
            send_results(rows, state)
            try:
                handle_updates(rows, state, wait=int(min(50, max(1, stop_at - time.time()))))
            except Exception as e:  # network hiccup: wait a little and carry on
                print("Telegram not reachable:", e)
                time.sleep(15)
            save_state(state)
            if time.time() - last_save >= SAVE_EVERY:
                write_dashboard(rows)
                push_state()
                last_save = time.time()
    finally:
        save_state(state)
        write_dashboard(rows)
        push_state()
        start_next_run()


def main():
    args = sys.argv[1:]
    if args[:1] == ["chat-id"]:
        return show_chat_id()
    if args[:1] == ["listen"]:
        return listen(float(args[1]) if len(args) > 1 else 340)

    rows = A.fetch()
    if args[:1] == ["preview"]:
        return preview(rows, args[1:])

    state = load_state(rows)
    try:
        handle_updates(rows, state)
        send_results(rows, state)
    finally:
        save_state(state)
        write_dashboard(rows)


if __name__ == "__main__":
    main()
