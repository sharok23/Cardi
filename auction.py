"""Read the Spices Board small cardamom e-auction data and work out summaries."""
import json
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta

PAGE = "https://www.indianspices.com/marketing/price/domestic/daily-price-small.html"
SCHEDULE = "https://www.indianspices.com/auction_schedule/auction_list.php"
UA = {"User-Agent": "Mozilla/5.0 (cardamom-auction-bot)"}
NUM_FIELDS = ["no_of_lots", "total_qty_arrived", "qty_sold", "maxprice", "avgprice", "minprice"]


def _num(x):
    # The site has stray tabs inside numbers, e.g. "4111\t.00"
    s = re.sub(r"[^0-9.]", "", str(x or ""))
    try:
        return float(s)
    except ValueError:
        return 0.0


def short_name(name):
    n = re.sub(r"\s+", " ", name).strip()
    n = re.sub(r"(?i)\b(private limited|pvt\.? ltd\.?|limited|ltd\.?|coltd|company)\b", "", n)
    n = re.sub(r"\s*,\s*", ", ", n).strip(" ,")
    n = re.sub(r"\s+", " ", n)
    n = n.title().replace("&", " & ").replace("Mktg.India", "Mktg India").replace("Dist.", "Dist. ")
    n = re.sub(r"\s+", " ", n)
    for word, fix in {"And": "and", "Of": "of", "The ": "The ", "Co-Operative": "Co-op"}.items():
        n = re.sub(rf"(?<!^){re.escape(word)}\b", fix, n)
    return re.sub(r"\bRns\b", "RNS", n)


# Short names for buttons (Telegram cuts long button text on phones)
SHORT = {
    "Mas Enterprises, Vandanmettu": "MAS, Vandanmettu",
    "The Kerala Cardamom Processing and Marketing, Thekkady": "KCPMC, Thekkady",
    "The Cardamom Planters Marketing Co-op Society": "CPMC Society",
    "Spice More Trading, Kumily": "Spice More, Kumily",
    "Sugandhagiri Spices Promoters & Traders": "Sugandhagiri",
    "Speciality Indian Food Parks Exports": "Speciality Food Parks",
    "Idukki Mahila Cardamom Producer": "Idukki Mahila",
    "Idukki Dist. Traditional Cardamom Producer": "Idukki Traditional",
    "Green House Cardamom Mktg India": "Green House",
    "South Indian Green Cardamom, Kochi": "South Indian Green, Kochi",
    "South Indian Cardamom Online Auction": "South Indian Online",
    "Header Systems (India), Nedumkandam": "Header, Nedumkandam",
    "Cardamom Planters' Association, Santhanpara": "CPA, Santhanpara",
    "Cardamom Growersforever": "Growersforever",
    "Climate Natural Spices": "Climate Natural",
}

# Starting shortlist (auctioneers near Kumily); change it from the bot with the ⭐ buttons
DEFAULT_SHORTLIST = [
    "Mas Enterprises, Vandanmettu",
    "The Kerala Cardamom Processing and Marketing, Thekkady",
    "Spice More Trading, Kumily",
]


def short(name):
    return SHORT.get(name) or (name if len(name) <= 28 else name[:27] + "…")


def fetch():
    req = urllib.request.Request(PAGE, headers=UA)
    for attempt in range(3):  # the Spices Board site sometimes times out: try again
        try:
            html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(20)
    m = re.search(r"auction_array1\s*=\s*(\[.*?\]);", html, re.S)
    if not m:
        raise RuntimeError("Auction data not found: the Spices Board page layout may have changed")
    rows = []
    for r in json.loads(m.group(1)):
        row = {"id": r["id"], "date": r["auction_date"], "name": short_name(r["auctioneer"])}
        row.update({f: _num(r.get(f)) for f in NUM_FIELDS})
        # Skip rows the Spices Board posted with a missing price (they reappear once fixed)
        if row["avgprice"] <= 0 or row["maxprice"] <= 0:
            continue
        # A few rows have sold > arrived (typing mistakes): cap sold at arrived
        if row["total_qty_arrived"] and row["qty_sold"] > row["total_qty_arrived"]:
            row["qty_sold"] = row["total_qty_arrived"]
        rows.append(row)
    rows.sort(key=lambda r: (r["date"], int(r["id"])))
    return rows


# ---------- language ----------
# Auctioneer names stay in English (they are proper names); everything else is translated.

T = {
    "en": {
        "day_title": "🟢 <b>Cardamom auction – {d}</b>",
        "market": "📊 <b>Market</b>",
        "lots": "Lots", "arrived": "Arrived kg", "sold_kg": "Sold kg", "sold_pct": "Sold %",
        "avg": "Avg/kg", "max": "Max/kg", "min": "Min/kg",
        "vs_day": "vs {d}", "vs_last": "vs its last",
        "top": "🏆 <b>Top of the day</b>",
        "most_lots": "📦 Most lots", "highest": "🔝 Highest price", "best_avg": "⭐ Best avg",
        "all": "📋 <b>Auctions, best avg first</b>",
        "c_avg": "💰 Avg <b>₹{avg}</b>/kg", "c_vs_last": "↕️ {arrow} vs its last auction",
        "c_maxmin": "🔺 Max ₹{max}  ·  🔻 Min ₹{min}",
        "c_lots": "📦 {lots} lots  ·  {pct}% sold",
        "c_kg": "⚖️ {sold} of {arrived} kg sold",
        "m_line1": "📦 {lots} lots  ·  {pct}% sold",
        "m_line2": "⚖️ {sold} of {arrived} kg sold",
        "m_line3": "💰 Avg <b>₹{avg}</b>/kg",
        "m_vs": "↕️ {arrow} vs {d}",
        "lowest_price": "🔻 Lowest price",
        "alert_title": "🚨 <b>Price alert – {d}</b>",
        "above": "above", "below": "below",
        "period_none": "No auctions in this period.",
        "auctions": "Auctions", "days": "Days", "mkt_avg": "Avg/kg",
        "vs_before": "vs {n} days before",
        "highlights": "🏆 <b>Highlights</b>",
        "best_single": "⭐ Best single avg", "lowest": "🔻 Lowest avg",
        "ranking": "📋 <b>Auctioneers by avg price</b>",
        "rank_head": ("#", "Avg", "Max", "Lots", "Sold%", "Auctions"),
        "report_title": "🏅 <b>Auctioneer report card – last {n} days</b>",
        "price_tbl": "💰 <b>Prices</b>",
        "price_head": ("#", "Avg", "Max", "Top-days"),
        "vol_tbl": "📦 <b>Volume</b>",
        "vol_head": ("#", "Auc", "Lots/auc", "Sold%"),
        "legend_rank": "Prices in ₹/kg · best avg first · Max = highest price in the period · Auctions = how many auctions it held",
        "legend_price": "Prices in ₹/kg · Top-days = days it got the highest price of the day",
        "legend_vol": "Auc = auctions · Lots/auc = lots per auction",
        "names": "<b>Auctioneers</b>",
        "titles": {"week": "Last 7 days", "month": "Last 30 days", "year": "Last 365 days", "custom": "Your period"},
        "months": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
        "bad_dates": "Please write dates like: /from 01-11-2026 30-11-2026",
        "lang_set": "✅ Language: English",
        "today_title": "📅 <b>Today – {d}</b>",
        "today_sub": "📋 <b>Auctioneers today</b> ({n})",
        "no_today": "📭 <b>No auction held today</b> ({d}).\n\nLast auction day: <b>{last}</b> – tap ☰ Menu → 📋 Latest.",
        "menu": "☰ <b>Menu</b> – choose what to see",
        "m_today": "📅 Today", "m_latest": "📋 Latest", "m_week": "7 days", "m_month": "30 days",
        "m_year": "1 year", "m_report": "🏅 Report card", "m_auc": "⭐ Auctioneers", "m_help": "❓ Help",
        "m_next": "🗓 Next auctions",
        "weekdays": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(),
        "months_long": ("January February March April May June July August September "
                        "October November December").split(),
        "long_date": "{wd}, {d} {m} {y}",
        "next_title": "🗓 <b>Next auction of each auctioneer</b>",
        "next_none": "🗓 No upcoming auctions on the Spices Board schedule yet.",
        "next_note": "From the Spices Board schedule, usually published 2–3 days ahead.",
        "next_fail": "🗓 The Spices Board schedule is not reachable just now. Try again in a few minutes.",
        "auc_next": "🗓 <b>Next auction</b>",
        "auc_next_none": "🗓 Next auction: not on the Spices Board schedule yet.",
        "s_morning": "Morning session", "s_afternoon": "Afternoon session",
        "rel_0": "Today", "rel_1": "Tomorrow", "rel_2": "Day after tomorrow", "rel_n": "In {n} days",
        "centre": "Puttady & Bodinayakanur e-auction",
        "update_2pm": "🕑 2 PM update", "update_7pm": "🕖 7 PM update",
        "pick": "⭐ <b>Auctioneers</b>\nTap a name to see its past auctions. ⭐ = your shortlist.",
        "auc_title": "🏷 <b>{name}</b>",
        "auc_sub": "Avg <b>₹{avg}/kg</b> ({chg} vs market) · last {n} auctions",
        "auc_head": ("Date", "Lots", "Sold%", "Avg", "Max", "Min"),
        "auc_none": "No auctions found for this name.",
        "latest_mine": "📋 <b>Latest auction of each auctioneer on your ⭐ shortlist</b>",
        "latest_all": "📋 <b>Latest auction of every auctioneer</b>",
        "latest_btn_all": "Show all auctioneers", "latest_btn_mine": "⭐ Only my shortlist",
        "auc_search_none": "No auctioneer matches “{q}”. Tap ⭐ Auctioneers to pick from the list.",
        "vs_market": "vs market avg",
        "best_max": "Best max/kg",
        "avg_lots": "Lots/auction",
        "btn_last": "Last {n}",
        "btn_add": "⭐ Add to shortlist", "btn_remove": "✖ Remove from shortlist", "btn_back": "« All auctioneers", "btn_options": "⚙️ Options", "btn_close": "▲ Hide options",
        "added": "⭐ Added to your shortlist", "removed": "Removed from your shortlist",
        "auc_legend": "Prices in ₹/kg · newest first",
        "help": (
            "🤖 <b>Cardamom auction bot</b>\n\n"
            "/today – today's auctions\n"
            "/latest – last auction of each ⭐ auctioneer (/latest all – everyone)\n"
            "/next – next auction date of every auctioneer\n"
            "/day – the last auction day in full\n"
            "Results come by themselves at 2 PM and 7 PM. Tap ☰ Menu for everything.\n"
            "/week – last 7 days\n"
            "/month – last 30 days\n"
            "/year – last 365 days\n"
            "/from 01-11-2026 30-11-2026 – any dates\n"
            "/report – auctioneer report card (last 90 days)\n"
            "/report 365 – report card for any number of days\n"
            "/auctioneers – one auctioneer's past auctions, your ⭐ shortlist\n"
            "/auctioneer mas – straight to one auctioneer\n"
            "/malayalam – മലയാളത്തിൽ കാണാൻ\n"
            "/help – this list"
        ),
    },
    "ml": {
        "day_title": "🟢 <b>ഏലം ലേലം – {d}</b>",
        "market": "📊 <b>വിപണി</b>",
        "lots": "ലോട്ട്", "arrived": "എത്തിയ കി.ഗ്രാം", "sold_kg": "വിറ്റ കി.ഗ്രാം", "sold_pct": "വിറ്റ %",
        "avg": "ശരാശരി ₹/കി.ഗ്രാം", "max": "കൂടിയ വില", "min": "കുറഞ്ഞ വില",
        "vs_day": "{d}-നെക്കാൾ", "vs_last": "മുൻ ലേലത്തെക്കാൾ",
        "top": "🏆 <b>ഇന്നത്തെ മുന്നിൽ</b>",
        "most_lots": "📦 കൂടുതൽ ലോട്ട്", "highest": "🔝 കൂടിയ വില", "best_avg": "⭐ മികച്ച ശരാശരി",
        "all": "📋 <b>ലേലങ്ങൾ, ശരാശരി വില പ്രകാരം</b>",
        "c_avg": "💰 ശരാശരി <b>₹{avg}</b>/കി.ഗ്രാം", "c_vs_last": "↕️ മുൻ ലേലത്തെക്കാൾ {arrow}",
        "c_maxmin": "🔺 കൂടിയ ₹{max}  ·  🔻 കുറഞ്ഞ ₹{min}",
        "c_lots": "📦 {lots} ലോട്ട്  ·  {pct}% വിറ്റു",
        "c_kg": "⚖️ {arrived} കി.ഗ്രാമിൽ {sold} വിറ്റു",
        "m_line1": "📦 {lots} ലോട്ട്  ·  {pct}% വിറ്റു",
        "m_line2": "⚖️ {arrived} കി.ഗ്രാമിൽ {sold} വിറ്റു",
        "m_line3": "💰 ശരാശരി <b>₹{avg}</b>/കി.ഗ്രാം",
        "m_vs": "↕️ {d}-നെക്കാൾ {arrow}",
        "lowest_price": "🔻 കുറഞ്ഞ വില",
        "alert_title": "🚨 <b>വില മുന്നറിയിപ്പ് – {d}</b>",
        "above": "ന് മുകളിൽ", "below": "ന് താഴെ",
        "period_none": "ഈ കാലയളവിൽ ലേലമില്ല.",
        "auctions": "ലേലങ്ങൾ", "days": "ദിവസങ്ങൾ", "mkt_avg": "ശരാശരി ₹/കി.ഗ്രാം",
        "vs_before": "മുൻപത്തെ {n} ദിവസത്തെക്കാൾ",
        "highlights": "🏆 <b>പ്രധാനം</b>",
        "best_single": "⭐ മികച്ച ശരാശരി", "lowest": "🔻 കുറഞ്ഞ ശരാശരി",
        "ranking": "📋 <b>ശരാശരി വില പ്രകാരം ലേലക്കാർ</b>",
        "rank_head": ("#", "Avg", "Max", "Lots", "Sold%", "Auctions"),
        "report_title": "🏅 <b>ലേലക്കാരുടെ റിപ്പോർട്ട് – കഴിഞ്ഞ {n} ദിവസം</b>",
        "price_tbl": "💰 <b>വില</b>",
        "price_head": ("#", "Avg", "Max", "Top-days"),
        "vol_tbl": "📦 <b>അളവ്</b>",
        "vol_head": ("#", "Auc", "Lots/auc", "Sold%"),
        "legend_rank": "വില ₹/കി.ഗ്രാം · Avg = ശരാശരി വില · Max = കൂടിയ വില · Lots = ലോട്ടുകൾ · Sold% = വിറ്റ % · Auctions = എത്ര ലേലം നടത്തി",
        "legend_price": "വില ₹/കി.ഗ്രാം · Avg = ശരാശരി · Max = കൂടിയ വില · Top-days = ആ ദിവസത്തെ ഏറ്റവും കൂടിയ വില കിട്ടിയ ദിവസങ്ങൾ",
        "legend_vol": "Auc = ലേലങ്ങൾ · Lots/auc = ഒരു ലേലത്തിലെ ലോട്ട് · Sold% = വിറ്റ %",
        "names": "<b>ലേലക്കാർ</b>",
        "titles": {"week": "കഴിഞ്ഞ 7 ദിവസം", "month": "കഴിഞ്ഞ 30 ദിവസം", "year": "കഴിഞ്ഞ 365 ദിവസം", "custom": "നിങ്ങളുടെ കാലയളവ്"},
        "months": "ജനു ഫെബ്രു മാർച്ച് ഏപ്രി മേയ് ജൂൺ ജൂലൈ ഓഗ സെപ്റ്റ ഒക്ടോ നവം ഡിസം".split(),
        "bad_dates": "തീയതി ഇങ്ങനെ എഴുതുക: /from 01-11-2026 30-11-2026",
        "lang_set": "✅ ഭാഷ: മലയാളം",
        "today_title": "📅 <b>ഇന്ന് – {d}</b>",
        "today_sub": "📋 <b>ഇന്നത്തെ ലേലക്കാർ</b> ({n})",
        "no_today": "📭 <b>ഇന്ന് ലേലം നടന്നിട്ടില്ല</b> ({d}).\n\nഅവസാന ലേല ദിവസം: <b>{last}</b> – ☰ മെനു → 📋 അവസാനത്തേത്.",
        "menu": "☰ <b>മെനു</b> – എന്ത് കാണണം?",
        "m_today": "📅 ഇന്ന്", "m_latest": "📋 അവസാനത്തേത്", "m_week": "7 ദിവസം", "m_month": "30 ദിവസം",
        "m_year": "1 വർഷം", "m_report": "🏅 റിപ്പോർട്ട്", "m_auc": "⭐ ലേലക്കാർ", "m_help": "❓ സഹായം",
        "m_next": "🗓 അടുത്ത ലേലം",
        "weekdays": "തിങ്കൾ ചൊവ്വ ബുധൻ വ്യാഴം വെള്ളി ശനി ഞായർ".split(),
        "months_long": ("ജനുവരി ഫെബ്രുവരി മാർച്ച് ഏപ്രിൽ മേയ് ജൂൺ ജൂലൈ ഓഗസ്റ്റ് സെപ്റ്റംബർ "
                        "ഒക്ടോബർ നവംബർ ഡിസംബർ").split(),
        "long_date": "{d} {m} {y}, {wd}",
        "next_title": "🗓 <b>ഓരോ ലേലക്കാരന്റെയും അടുത്ത ലേലം</b>",
        "next_none": "🗓 സ്പൈസസ് ബോർഡ് പട്ടികയിൽ വരാനിരിക്കുന്ന ലേലങ്ങളൊന്നുമില്ല.",
        "next_note": "സ്പൈസസ് ബോർഡിന്റെ ലേല പട്ടികയിൽ നിന്ന് (സാധാരണ 2–3 ദിവസം മുമ്പേ വരും).",
        "next_fail": "🗓 സ്പൈസസ് ബോർഡ് ലേല പട്ടിക ഇപ്പോൾ കിട്ടുന്നില്ല. കുറച്ചു കഴിഞ്ഞ് വീണ്ടും നോക്കുക.",
        "auc_next": "🗓 <b>അടുത്ത ലേലം</b>",
        "auc_next_none": "🗓 അടുത്ത ലേലം: സ്പൈസസ് ബോർഡ് പട്ടികയിൽ ഇതുവരെ വന്നിട്ടില്ല.",
        "s_morning": "രാവിലത്തെ സെഷൻ", "s_afternoon": "ഉച്ചകഴിഞ്ഞുള്ള സെഷൻ",
        "rel_0": "ഇന്ന്", "rel_1": "നാളെ", "rel_2": "മറ്റന്നാൾ", "rel_n": "{n} ദിവസം കഴിഞ്ഞ്",
        "centre": "പുറ്റടി & ബോഡിനായ്ക്കനൂർ ഇ-ലേലം",
        "update_2pm": "🕑 ഉച്ചയ്ക്ക് 2 മണി", "update_7pm": "🕖 വൈകിട്ട് 7 മണി",
        "pick": "⭐ <b>ലേലക്കാർ</b>\nപഴയ ലേലങ്ങൾ കാണാൻ പേരിൽ തൊടുക. ⭐ = നിങ്ങളുടെ പട്ടിക.",
        "auc_title": "🏷 <b>{name}</b>",
        "auc_sub": "ശരാശരി <b>₹{avg}/കി.ഗ്രാം</b> (വിപണിയെക്കാൾ {chg}) · അവസാന {n} ലേലം",
        "auc_head": ("Date", "Lots", "Sold%", "Avg", "Max", "Min"),
        "auc_none": "ഈ പേരിൽ ലേലമൊന്നുമില്ല.",
        "latest_mine": "📋 <b>നിങ്ങളുടെ ⭐ പട്ടികയിലെ ഓരോ ലേലക്കാരന്റെയും അവസാന ലേലം</b>",
        "latest_all": "📋 <b>എല്ലാ ലേലക്കാരുടെയും അവസാന ലേലം</b>",
        "latest_btn_all": "എല്ലാ ലേലക്കാരും", "latest_btn_mine": "⭐ എന്റെ പട്ടിക മാത്രം",
        "auc_search_none": "“{q}” എന്ന പേരിൽ ലേലക്കാരില്ല. ⭐ ലേലക്കാർ ബട്ടൺ തൊട്ട് പട്ടികയിൽ നിന്ന് തിരഞ്ഞെടുക്കുക.",
        "vs_market": "വിപണി ശരാശരിയെക്കാൾ",
        "best_max": "കൂടിയ വില",
        "avg_lots": "ഒരു ലേലത്തിലെ ലോട്ട്",
        "btn_last": "അവസാന {n}",
        "btn_add": "⭐ പട്ടികയിൽ ചേർക്കുക", "btn_remove": "✖ പട്ടികയിൽ നിന്ന് മാറ്റുക", "btn_back": "« എല്ലാ ലേലക്കാരും", "btn_options": "⚙️ ഓപ്ഷനുകൾ", "btn_close": "▲ മറയ്ക്കുക",
        "added": "⭐ പട്ടികയിൽ ചേർത്തു", "removed": "പട്ടികയിൽ നിന്ന് മാറ്റി",
        "auc_legend": "വില ₹/കി.ഗ്രാം · പുതിയത് ആദ്യം · Date = തീയതി · Lots = ലോട്ട് · Sold% = വിറ്റ % · Avg = ശരാശരി · Max = കൂടിയ വില · Min = കുറഞ്ഞ വില",
        "help": (
            "🤖 <b>ഏലം ലേലം ബോട്ട്</b>\n\n"
            "/today – ഇന്നത്തെ ലേലങ്ങൾ\n"
            "/latest – ⭐ ലേലക്കാരുടെ അവസാന ലേലം (/latest all – എല്ലാവരും)\n"
            "/next – എല്ലാ ലേലക്കാരുടെയും അടുത്ത ലേല തീയതി\n"
            "/day – അവസാന ലേല ദിവസം മുഴുവൻ\n"
            "ഫലം ദിവസവും ഉച്ചയ്ക്ക് 2-നും വൈകിട്ട് 7-നും തനിയെ വരും. എല്ലാം ☰ മെനുവിൽ.\n"
            "/week – കഴിഞ്ഞ 7 ദിവസം\n"
            "/month – കഴിഞ്ഞ 30 ദിവസം\n"
            "/year – കഴിഞ്ഞ 365 ദിവസം\n"
            "/from 01-11-2026 30-11-2026 – ഏത് തീയതിയും\n"
            "/report – ലേലക്കാരുടെ റിപ്പോർട്ട് (90 ദിവസം)\n"
            "/report 365 – എത്ര ദിവസത്തെയും റിപ്പോർട്ട്\n"
            "/auctioneers – ഓരോ ലേലക്കാരന്റെയും പഴയ ലേലങ്ങൾ, ⭐ പട്ടിക\n"
            "/auctioneer mas – ഒരു ലേലക്കാരനെ നേരിട്ട്\n"
            "/english – Show in English\n"
            "/help – ഈ പട്ടിക"
        ),
    },
}


def t(lang, key):
    return T.get(lang, T["en"])[key]


# ---------- helpers ----------

def rs(x):
    return f"₹{x:,.0f}"


def kg(x):
    return f"{x:,.0f} kg"


def n0(x):
    return f"{x:,.0f}"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def nice_date(d, lang="en", year=True):
    x = datetime.strptime(d, "%Y-%m-%d")
    s = f"{x.day:02d} {t(lang, 'months')[x.month - 1]}"
    return f"{s} {x.year}" if year else s


def wavg(rows):
    """Market average price, weighted by kg sold."""
    sold = sum(r["qty_sold"] for r in rows)
    return sum(r["avgprice"] * r["qty_sold"] for r in rows) / sold if sold else 0.0


def sold_pct(rows):
    arrived = sum(r["total_qty_arrived"] for r in rows)
    return 100 * sum(r["qty_sold"] for r in rows) / arrived if arrived else 0.0


def change(diff):
    """Price change for inside a table (plain ASCII so columns stay aligned)."""
    if abs(diff) < 0.5:
        return "0"
    return f"{'+' if diff > 0 else '-'}{abs(diff):,.0f}"


def arrow(diff):
    if abs(diff) < 0.5:
        return "➖ 0"
    return f"{'▲' if diff > 0 else '▼'} {rs(abs(diff))}"


def in_range(rows, start, end):
    return [r for r in rows if start <= r["date"] <= end]


# ---------- tables ----------
# Telegram shows <pre> text in a monospace font, so padded columns line up.
# Malayalam letters are not fixed-width, so labels go at the END of each line
# (after the numbers) in Malayalam; in English they go first.

def kv_table(pairs, lang):
    """Two-column table: label + value, one pair per line."""
    if lang == "en":
        w = max(len(k) for k, _ in pairs)
        lines = [f"{k:<{w}}  {v:>9}" for k, v in pairs]
    else:
        lines = [f"{v:>9}  {k}" for k, v in pairs]
    return "<pre>" + esc("\n".join(lines)) + "</pre>"


def grid(labels, columns, lang):
    """Rows = metrics (labels), columns = auctions (#1, #2, ...)."""
    widths = [max(len(c[0]), *(len(v) for v in c[1:])) for c in columns]
    head = "  ".join(f"{c[0]:>{w}}" for c, w in zip(columns, widths))
    body = ["  ".join(f"{c[i]:>{w}}" for c, w in zip(columns, widths)) for i in range(1, len(columns[0]))]
    if lang == "en":
        lw = max(len(x) for x in labels)
        lines = [" " * lw + "  " + head] + [f"{l:<{lw}}  {b}" for l, b in zip(labels, body)]
    else:
        lines = [head] + [f"{b}  {l}" for l, b in zip(labels, body)]
    return "<pre>" + esc("\n".join(lines)) + "</pre>"


def row_table(head, rows, sep="  "):
    """Ordinary table: header row + data rows, all ASCII."""
    cols = list(zip(head, *rows))
    widths = [max(len(x) for x in c) for c in cols]
    lines = [sep.join(f"{x:>{w}}" for x, w in zip(r, widths)) for r in [head, *rows]]
    return "<pre>" + esc("\n".join(lines)) + "</pre>"


def name_list(names, stars=(), details=None):
    lines = []
    for i, n in enumerate(names, 1):
        extra = f"\n      {details[i - 1]}" if details else ""
        lines.append(f"<b>{i}.</b> {'⭐ ' if n in stars else ''}{esc(n)}{extra}")
    return "\n".join(lines)


# ---------- daily message ----------

def day_message(all_rows, day, lang="en", stars=(), note=""):
    rows = [r for r in all_rows if r["date"] == day]
    earlier = [r for r in all_rows if r["date"] < day]
    prev_day = max((r["date"] for r in earlier), default=None)
    prev_rows = [r for r in earlier if r["date"] == prev_day]

    most = max(rows, key=lambda r: r["no_of_lots"])
    top = max(rows, key=lambda r: r["maxprice"])
    best = max(rows, key=lambda r: r["avgprice"])
    mkt = wavg(rows)

    L = [t(lang, "day_title").format(d=nice_date(day, lang))]
    if note:
        L.append(note)
    L.append("")

    L.append(t(lang, "market"))
    L.append(t(lang, "m_line1").format(lots=n0(sum(r["no_of_lots"] for r in rows)), pct=f"{sold_pct(rows):.0f}"))
    L.append(t(lang, "m_line2").format(sold=n0(sum(r["qty_sold"] for r in rows)),
                                       arrived=n0(sum(r["total_qty_arrived"] for r in rows))))
    avg_line = t(lang, "m_line3").format(avg=n0(mkt))
    if prev_rows:
        avg_line += "\n" + t(lang, "m_vs").format(arrow=arrow(mkt - wavg(prev_rows)),
                                                    d=nice_date(prev_day, lang, year=False))
    L.append(avg_line)
    L.append("")

    L.append(highlights(rows, lang))
    L.append("")

    L.append(t(lang, "all"))
    L.append("")
    L.append(auction_table(all_rows, day, lang, stars))
    return "\n".join(L)


def card(all_rows, r, i, lang="en", stars=(), show_date=False):
    """One auction as a few short lines of normal text (easy to read on a phone)."""
    pct = 100 * r["qty_sold"] / r["total_qty_arrived"] if r["total_qty_arrived"] else 0
    last = [e for e in all_rows if e["name"] == r["name"] and e["date"] < r["date"]]
    avg = t(lang, "c_avg").format(avg=n0(r["avgprice"]))
    if last:
        avg += "\n" + t(lang, "c_vs_last").format(arrow=arrow(r["avgprice"] - last[-1]["avgprice"]))
    L = [f"<b>{i}. {'⭐ ' if r['name'] in stars else ''}{esc(short(r['name']))}</b>"]
    if show_date:
        L.append(f"📅 {nice_date(r['date'], lang)}")
    L += [
        avg,
        t(lang, "c_maxmin").format(max=n0(r["maxprice"]), min=n0(r["minprice"])),
        t(lang, "c_lots").format(lots=n0(r["no_of_lots"]), pct=f"{pct:.0f}"),
        t(lang, "c_kg").format(sold=n0(r["qty_sold"]), arrived=n0(r["total_qty_arrived"])),
    ]
    return "\n".join(L)


def auction_table(all_rows, day, lang="en", stars=()):
    """Every auction of one day, best average first, one card each."""
    rows = sorted((r for r in all_rows if r["date"] == day), key=lambda r: -r["avgprice"])
    return "\n\n".join(card(all_rows, r, i, lang, stars) for i, r in enumerate(rows, 1))


def highlights(rows, lang):
    """Most lots, highest price and lowest price of the day, with the company names."""
    most = max(rows, key=lambda r: r["no_of_lots"])
    top = max(rows, key=lambda r: r["maxprice"])
    low = min(rows, key=lambda r: r["minprice"] or r["avgprice"])
    return "\n".join([
        t(lang, "top"),
        f"{t(lang, 'most_lots')}: <b>{n0(most['no_of_lots'])}</b> – {esc(most['name'])}",
        f"{t(lang, 'highest')}: <b>{rs(top['maxprice'])}</b> – {esc(top['name'])}",
        f"{t(lang, 'lowest_price')}: <b>{rs(low['minprice'] or low['avgprice'])}</b> – {esc(low['name'])}",
    ])


def today_message(all_rows, today, lang="en", stars=()):
    """/today: highlights, a card for each of today's auctioneers, and who had no auction."""
    rows = [r for r in all_rows if r["date"] == today]
    if not rows:
        last = max(r["date"] for r in all_rows)
        return t(lang, "no_today").format(d=nice_date(today, lang), last=nice_date(last, lang))
    L = [t(lang, "today_title").format(d=nice_date(today, lang)), "",
         highlights(rows, lang), "",
         t(lang, "today_sub").format(n=len(rows)), "",
         auction_table(all_rows, today, lang, stars)]
    return "\n".join(L)


def alert_message(all_rows, day, above, below, lang="en"):
    rows = [r for r in all_rows if r["date"] == day]
    hits = []
    for r in rows:
        if above and r["avgprice"] >= above:
            hits.append(f"🔺 {esc(r['name'])}: {rs(r['avgprice'])} ({rs(above)} {t(lang, 'above')})")
        if below and r["avgprice"] <= below:
            hits.append(f"🔻 {esc(r['name'])}: {rs(r['avgprice'])} ({rs(below)} {t(lang, 'below')})")
    if not hits:
        return None
    return t(lang, "alert_title").format(d=nice_date(day, lang)) + "\n" + "\n".join(hits)


# ---------- period summary and report card ----------

def by_auctioneer(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["name"]].append(r)
    return groups


def report_card(rows):
    """Per auctioneer: auctions, lots, kg sold, avg price, how often top of the day."""
    days = defaultdict(list)
    for r in rows:
        days[r["date"]].append(r)
    top_max = defaultdict(int)
    top_avg = defaultdict(int)
    for drows in days.values():
        if len(drows) < 2:
            continue
        top_max[max(drows, key=lambda r: r["maxprice"])["name"]] += 1
        top_avg[max(drows, key=lambda r: r["avgprice"])["name"]] += 1
    card = []
    for name, g in by_auctioneer(rows).items():
        card.append({
            "name": name,
            "auctions": len(g),
            "lots": sum(r["no_of_lots"] for r in g),
            "avg_lots": sum(r["no_of_lots"] for r in g) / len(g),
            "sold": sum(r["qty_sold"] for r in g),
            "sold_pct": sold_pct(g),
            "avg": wavg(g),
            "max": max(r["maxprice"] for r in g),
            "top_max": top_max[name],
            "top_avg": top_avg[name],
        })
    card.sort(key=lambda c: -c["avg"])
    return card


def period_message(all_rows, start, end, title, lang="en"):
    rows = in_range(all_rows, start, end)
    title = t(lang, "titles").get(title, title)
    head = f"📅 <b>{title}</b>\n{nice_date(start, lang)} → {nice_date(end, lang)}\n"
    if not rows:
        return head + "\n" + t(lang, "period_none")
    days = sorted({r["date"] for r in rows})
    top = max(rows, key=lambda r: r["maxprice"])
    best = max(rows, key=lambda r: r["avgprice"])
    most = max(rows, key=lambda r: r["no_of_lots"])
    low = min(rows, key=lambda r: r["avgprice"])
    L = [head]
    pairs = [
        (t(lang, "auctions"), str(len(rows))),
        (t(lang, "days"), str(len(days))),
        (t(lang, "lots"), n0(sum(r["no_of_lots"] for r in rows))),
        (t(lang, "sold_kg"), n0(sum(r["qty_sold"] for r in rows))),
        (t(lang, "sold_pct"), f"{sold_pct(rows):.0f}%"),
        (t(lang, "mkt_avg"), n0(wavg(rows))),
    ]
    # compare with the same-length period just before
    s, e = datetime.strptime(start, "%Y-%m-%d").date(), datetime.strptime(end, "%Y-%m-%d").date()
    span = (e - s).days + 1
    prev = in_range(all_rows, str(s - timedelta(days=span)), str(s - timedelta(days=1)))
    if prev:
        pairs.append((t(lang, "vs_before").format(n=span), change(wavg(rows) - wavg(prev))))
    L.append(kv_table(pairs, lang))
    L.append("")

    def when(r):
        return nice_date(r["date"], lang, year=False)

    L.append(t(lang, "highlights"))
    L.append(f"{t(lang, 'highest')}: <b>{rs(top['maxprice'])}</b> – {esc(top['name'])} ({when(top)})")
    L.append(f"{t(lang, 'best_single')}: <b>{rs(best['avgprice'])}</b> – {esc(best['name'])} ({when(best)})")
    L.append(f"{t(lang, 'most_lots')}: <b>{n0(most['no_of_lots'])}</b> – {esc(most['name'])} ({when(most)})")
    L.append(f"{t(lang, 'lowest')}: <b>{rs(low['avgprice'])}</b> – {esc(low['name'])} ({when(low)})")
    L.append("")

    card = report_card(rows)[:12]
    L.append(t(lang, "ranking"))
    head = t(lang, "rank_head")
    body = [(str(i), n0(c["avg"]), n0(c["max"]), n0(c["lots"]), f"{c['sold_pct']:.0f}%", str(c["auctions"]))
            for i, c in enumerate(card, 1)]
    if all(c["auctions"] == 1 for c in card):  # e.g. one week: every count is 1, so leave it out
        head, body = head[:-1], [b[:-1] for b in body]
    L.append(row_table(head, body))
    if t(lang, "legend_rank"):
        L.append(f"<i>{t(lang, 'legend_rank')}</i>")
    L.append(name_list([c["name"] for c in card]))
    return "\n".join(L)


def report_card_message(all_rows, days, lang="en"):
    end = max(r["date"] for r in all_rows)
    start = str(datetime.strptime(end, "%Y-%m-%d").date() - timedelta(days=days - 1))
    rows = in_range(all_rows, start, end)
    card = report_card(rows)
    L = [t(lang, "report_title").format(n=days), f"{nice_date(start, lang)} → {nice_date(end, lang)}", ""]
    L.append(t(lang, "price_tbl"))
    L.append(row_table(t(lang, "price_head"),
                       [(str(i), n0(c["avg"]), n0(c["max"]), str(c["top_max"]))
                        for i, c in enumerate(card, 1)]))
    L.append(f"<i>{t(lang, 'legend_price')}</i>")
    L.append("")
    L.append(t(lang, "vol_tbl"))
    L.append(row_table(t(lang, "vol_head"),
                       [(str(i), str(c["auctions"]), f"{c['avg_lots']:.0f}", f"{c['sold_pct']:.0f}%")
                        for i, c in enumerate(card, 1)]))
    if t(lang, "legend_vol"):
        L.append(f"<i>{t(lang, 'legend_vol')}</i>")
    L.append("")
    L.append(t(lang, "names"))
    L.append(name_list([c["name"] for c in card]))
    return "\n".join(L)


def auctioneer_names(all_rows, days=180):
    """Auctioneers active in the last `days` days, A–Z."""
    end = max(r["date"] for r in all_rows)
    start = str(datetime.strptime(end, "%Y-%m-%d").date() - timedelta(days=days))
    return sorted({r["name"] for r in all_rows if r["date"] >= start}, key=str.lower)


def find_auctioneer(all_rows, query):
    """Match what someone typed ("mas", "kcpmc", "spice more") to a name."""
    q = re.sub(r"[^a-z0-9 ]", "", query.lower()).strip()
    if not q:
        return None
    names = auctioneer_names(all_rows, days=3650)
    for n in names:  # exact short name / first word first
        if q in (short(n).lower(), short(n).split(",")[0].lower(), n.lower()):
            return n
    hits = [n for n in names if q in n.lower() or q in short(n).lower()]
    return hits[0] if len(hits) >= 1 else None


def auctioneer_message(all_rows, name, n=10, lang="en", stars=(), schedule=None, today=None):
    """schedule: from fetch_schedule (None = not reachable): adds the next auction date."""
    mine = [r for r in all_rows if r["name"] == name][-n:]
    if not mine:
        return t(lang, "auc_none")
    star = "⭐ " if name in stars else ""
    days = {r["date"] for r in mine}
    market = [r for r in all_rows if r["date"] in days]  # same days, whole market
    avg = wavg(mine)
    L = [t(lang, "auc_title").format(name=star + esc(name)),
         t(lang, "auc_sub").format(avg=n0(avg), chg=change(avg - wavg(market)), n=len(mine))]
    pairs = [
        (t(lang, "avg_lots"), f"{sum(r['no_of_lots'] for r in mine) / len(mine):.0f}"),
        (t(lang, "sold_pct"), f"{sold_pct(mine):.0f}%"),
        (t(lang, "best_max"), n0(max(r["maxprice"] for r in mine))),
    ]
    body = []
    for r in reversed(mine):  # newest first
        pct = 100 * r["qty_sold"] / r["total_qty_arrived"] if r["total_qty_arrived"] else 0
        d = datetime.strptime(r["date"], "%Y-%m-%d")
        body.append((d.strftime("%d-%m-%y"), n0(r["no_of_lots"]), f"{pct:.0f}%",
                     n0(r["avgprice"]), n0(r["maxprice"]), n0(r["minprice"])))
    # one box: the table, then the summary lines
    table = row_table(t(lang, "auc_head"), body)[5:-6]
    summary = kv_table(pairs, lang)[5:-6]
    L.append("<pre>" + table + "\n\n" + summary + "</pre>")
    L.append(f"<i>{t(lang, 'auc_legend')}</i>")
    if schedule is not None:
        nxt = next((a for a in next_auctions(schedule, today) if a["name"] == name), None)
        L.append("")
        L.append(t(lang, "auc_next") + "\n" + next_card(nxt, today, lang, with_name=False) if nxt
                 else t(lang, "auc_next_none"))
    return "\n".join(L)


def latest_message(all_rows, names, lang="en", stars=(), everyone=False):
    """The most recent auction of each auctioneer in `names`, newest first (like the archive table)."""
    last = {}
    for r in all_rows:  # rows are in date order, so the last one wins
        if r["name"] in names:
            last[r["name"]] = r
    rows = sorted(last.values(), key=lambda r: (r["date"], r["avgprice"]), reverse=True)
    title = t(lang, "latest_all" if everyone else "latest_mine")
    cards = [card(all_rows, r, i, lang, stars, show_date=True) for i, r in enumerate(rows, 1)]
    return title + "\n\n" + "\n\n".join(cards)


# ---------- upcoming auctions (Spices Board schedule) ----------
# The schedule gives only the date and "morning" / "afternoon"; these are the session times.
# Every auction runs live from both e-auction centres (Puttady and Bodinayakanur).

SESSIONS = {
    "morning": ((9, 30), (13, 30)),
    "afternoon": ((13, 30), (17, 30)),
}
_DROP = {"the", "and", "company", "co", "op", "ltd", "limited", "pvt", "private", "of"}
_SAME = {"district": "dist", "mktg": "marketing", "operative": "", "cooperative": ""}


def _key(name):
    """'THE KERALA CARDAMOM PROCESSING & MKTG.CO.LTD' -> 'keralacardamomprocessingmarketing'."""
    words = re.findall(r"[a-z]+", name.split(",")[0].lower())
    return "".join(_SAME.get(w, w) for w in words if w not in _DROP)


def match_name(company, names):
    """The results name ('Mas Enterprises, Vandanmettu') for a schedule name ('MAS ENTERPRISES LIMITED')."""
    k = _key(company)
    for n in names:
        if _key(n) == k:
            return n
    for n in names:  # 'State Trading Corporation' vs '... Corporation of India'
        kn = _key(n)
        if min(len(k), len(kn)) >= 8 and (k.startswith(kn) or kn.startswith(k)):
            return n
    return short_name(company)


def fetch_schedule(names, today):
    """Auctions on the Spices Board schedule from today for 30 days.

    Returns [{"date", "session", "status", "name"}]; names are matched to the results names.
    """
    data = urllib.parse.urlencode({"from_date": str(today), "to_date": str(today + timedelta(days=30)),
                                   "company": "", "auction_no": "", "reg_list": ""}).encode()
    req = urllib.request.Request(SCHEDULE, data=data, headers={**UA, "X-Requested-With": "XMLHttpRequest"})
    with urllib.request.urlopen(req, timeout=60) as r:
        items = json.load(r).get("data") or []
    return [{"date": a["AUCTIONDATE"], "session": (a.get("SESSION") or "").lower(),
             "status": (a.get("STATUS") or "").lower(), "name": match_name(a["COMPANY"], names)}
            for a in items if a.get("AUCTIONDATE")]


def next_auctions(schedule, now):
    """The next auction of each auctioneer still to come, soonest first."""
    if not isinstance(now, datetime):
        now = datetime.combine(now, datetime.min.time())
    def ends(a):
        h, m = SESSIONS.get(a["session"], ((0, 0), (23, 59)))[1]
        return datetime.strptime(a["date"], "%Y-%m-%d").replace(hour=h, minute=m)
    order = lambda a: (a["date"], 0 if a["session"] == "morning" else 1)
    first = {}
    for a in sorted(schedule, key=order):
        if a["status"] in ("conducted", "cancelled") or ends(a) <= now.replace(tzinfo=None):
            continue
        first.setdefault(a["name"], a)
    return list(first.values())


def _clock(h, m):
    return f"{(h - 1) % 12 + 1}:{m:02d} {'AM' if h < 12 else 'PM'}"


def next_card(a, now, lang="en", stars=(), with_name=True):
    d = datetime.strptime(a["date"], "%Y-%m-%d").date()
    today = now.date() if isinstance(now, datetime) else now
    when = t(lang, "long_date").format(wd=t(lang, "weekdays")[d.weekday()], d=d.day,
                                       m=t(lang, "months_long")[d.month - 1], y=d.year)
    days = (d - today).days
    rel = t(lang, f"rel_{days}") if days in (0, 1, 2) else t(lang, "rel_n").format(n=days)
    L = []
    if with_name:
        L.append(f"<b>{'⭐ ' if a['name'] in stars else ''}{esc(a['name'])}</b>")
    L.append(f"📅 <b>{when}</b>")
    if a["session"] in SESSIONS:
        (h1, m1), (h2, m2) = SESSIONS[a["session"]]
        L.append(f"🕘 {_clock(h1, m1)} – {_clock(h2, m2)} IST")
    L.append(f"📍 {esc(t(lang, 'centre'))}")
    session = t(lang, "s_" + a["session"]) if a["session"] in SESSIONS else a["session"].title()
    L.append(f"<i>{session} · {rel}</i>")
    return "\n".join(L)


def next_message(schedule, now, lang="en", stars=()):
    if schedule is None:
        return t(lang, "next_fail")
    upcoming = next_auctions(schedule, now)
    if not upcoming:
        return t(lang, "next_none")
    cards = [next_card(a, now, lang, stars) for a in upcoming]
    return t(lang, "next_title") + "\n\n" + "\n\n".join(cards) + f"\n\n<i>{t(lang, 'next_note')}</i>"


def dashboard_json(all_rows):
    cols = ["date", "name", "no_of_lots", "total_qty_arrived", "qty_sold", "maxprice", "avgprice", "minprice"]
    return {
        "updated": max(r["date"] for r in all_rows),
        "columns": cols,
        "rows": [[r[c] for c in cols] for r in all_rows],
    }
