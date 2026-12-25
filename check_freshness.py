#!/usr/bin/env python3
"""Daily freshness check for TopGoviya.lk. It only reads files; it never changes a price or a page.

It warns (exit code 1, so GitHub sends an email) when
  1. a price list has had no new report for longer than normal,
  2. a price list has a date in the future,
  3. a page shows no date as new as its own price list (a page may be newer: early prices).

Weekends and holidays: only Monday-Friday are counted, and each limit is higher than the longest
normal gap (holidays included) seen from June 2025 to December 2026. No holiday list to maintain.
An old price list is reported when it starts, then every Monday. A page problem is reported every day.

Try it:  python check_freshness.py --today 2027-01-20          (pretend it is another day)
         python check_freshness.py --fake "Central Bank prices=2026-12-01"   (pretend a list is old)
"""
import argparse, json, os, re, sys
from datetime import date, datetime, timedelta, timezone

def load(f): return json.load(open(f, encoding="utf-8"))
def day(s): return date.fromisoformat(str(s)[:10])

# ---- newest date in each price list
def cbsl(): return max(map(day, load("data.json")["dates"]))
def dec(): return max(day(k) for k, v in load("dambulla_dec.json")["days"].items() if v)
def keppetipola(): return max(day(k) for k, v in load("keppetipola_dec.json")["days"].items() if v)
def harti(): return max(map(day, load("harti_data.json")["dates"]))
def spices(): return max(day(w["date"]) for w in load("dea_data.json")["weeks"])
def rubber(): return max(day(s["date"]) for s in load("rubber_data.json")["sales"])
def tea():                                   # monthly: the last day of the newest month
    y, m = map(int, load("tea_price_data.json")["latestMonth"].split("-"))
    return date(y + m // 12, m % 12 + 1, 1) - timedelta(1)
def market(name):
    def newest():
        items = load("harti_market_history.json")["markets"][name]
        return max(day(d) for days in items.values() for d in days)
    return newest

# name, newest date, limit, kind ("work" = missing working days, "days" = calendar days), what to do
LISTS = [
    ("Central Bank prices", cbsl, 3, "work", "Robot 'Update price data'. Is a new report on cbsl.gov.lk?"),
    ("Dambulla prices", dec, 4, "work", "Robot 'Dambulla DEC prices'. Is a new list on dambulladec.com?"),
    ("Keppetipola official list", keppetipola, 5, "work", "The newest Keppetipola price list (PDF) is needed."),
    ("HARTI wholesale", harti, 5, "work", "Robot 'Update HARTI wholesale data'. Is a new report on harti.gov.lk?"),
    ("Spice prices", spices, 16, "days", "The newest DEA price page is needed."),
    ("Rubber prices", rubber, 21, "days", "The newest RRISL auction prices are needed."),
    ("Tea prices", tea, 75, "days", "Robot 'Tea Board Monthly Prices'. Is a new month on srilankateaboard.lk?"),
]
# One market can miss a few reports, so its limit is higher. Not reported while HARTI as a whole is old.
for m in ("Peliyagoda", "Dambulla", "Kandy", "Meegoda", "Thambuththegama", "Nuwaraeliya", "Veyangoda", "Bandarawela", "Keppetipola"):
    LISTS.append((f"HARTI wholesale: {m}", market(m), 8, "work", "HARTI has new reports, but not for this market."))
# Norochchole is left out on purpose: HARTI has given no prices for it since 7 October 2026.

# page -> the price list whose newest date it must show
PAGES = [("price/tomato.html", "Central Bank prices"), ("market/peliyagoda-fish.html", "Central Bank prices"),
         ("index.html", "Dambulla prices"), ("dambulla/index.html", "Dambulla prices"), ("spice/pepper.html", "Spice prices"),
         ("market/kandy.html", "HARTI wholesale: Kandy"), ("market/peliyagoda.html", "HARTI wholesale: Peliyagoda"),
         ("market/keppetipola.html", "Keppetipola official list")]

def age(last, today, kind):
    if kind == "days": return (today - last).days
    # working days after the last report and before today (today's report may still come)
    return sum((last + timedelta(k)).weekday() < 5 for k in range(1, (today - last).days))

def check(today, fake=None, pages=True):
    """-> (rows for the table, problems to report now)"""
    fake, rows, now, newest, harti_old = fake or {}, [], [], {}, False
    for name, get, limit, kind, todo in LISTS:
        try:
            last = newest[name] = day(fake[name]) if name in fake else get()
        except Exception as e:
            rows.append((name, "?", "PROBLEM: the file cannot be read")); now.append(f"{name}: the file cannot be read ({type(e).__name__})."); continue
        n = age(last, today, kind); unit = "working days missing" if kind == "work" else "days old"
        if last > today:
            rows.append((name, last, "PROBLEM: date in the future")); now.append(f"{name}: the newest date is {last}, which is in the future."); continue
        if n < limit:
            rows.append((name, last, "OK")); continue
        started_today = age(last, today - timedelta(1), kind) < limit
        rows.append((name, last, f"OLD: {n} {unit}"))
        if name == "HARTI wholesale": harti_old = True
        if name.startswith("HARTI wholesale: ") and harti_old: continue
        if started_today or today.weekday() == 0 or name in fake:      # a test always reports
            now.append(f"{name}: last report {last}, {n} {unit}. {todo}")
    for page, name in PAGES if pages else []:
        if name not in newest or name in fake: continue
        try: ok = any(str(newest[name]) <= d <= str(today) for d in re.findall(r"20\d\d-\d\d-\d\d", open(page, encoding="utf-8").read()))
        except OSError: ok = False
        rows.append((page, newest[name], "OK" if ok else "PROBLEM: page is behind its price list"))
        if not ok: now.append(f"topgoviya.lk/{page} is behind: its price list has {newest[name]} ({name}).")
    return rows, now

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--today"); ap.add_argument("--fake", action="append", default=[]); a = ap.parse_args()
    today = day(a.today) if a.today else (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()
    fake = dict(x.rsplit("=", 1) for x in a.fake if x)
    unknown = set(fake) - {x[0] for x in LISTS}
    if unknown: sys.exit(f"Unknown price list: {', '.join(unknown)}")
    rows, now = check(today, fake)
    out = [f"# Freshness check, {today}" + ("  (TEST with a fake date)" if fake or a.today else ""), ""]
    out += (["**Please look at this:**", ""] + [f"- {x}" for x in now]) if now else [
        "Nothing new today. Lists marked OLD were reported before; the next reminder is on Monday." if any("OLD" in r for _, _, r in rows) else "Everything is fresh."]
    out += ["", "| Price list or page | Newest date | Result |", "|---|---|---|"] + [f"| {n} | {d} | {r} |" for n, d, r in rows]
    text = "\n".join(out); print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(text + "\n")
        for x in now: print(f"::error title=Old prices::{x}")
    return 1 if now else 0

if __name__ == "__main__":
    sys.exit(main())
