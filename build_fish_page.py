#!/usr/bin/env python3
"""Builds market/peliyagoda-fish.html (Peliyagoda fish wholesale prices) from the
Central Bank daily price reports in pdfs/.

Rules:
- Every price shows the date of the report it came from.
- Peliyagoda, Negombo, Narahenpita and Pettah are never mixed in one column.
- A price older than MAX_AGE days is not shown. A missing price is never filled in.
build_market_pages.py calls make(). If anything fails, the old page stays as it is.
"""
import datetime, glob, os

from update import parse_page2, extract_prices, date_from, FISH_IN_OTHER
from build_pages import SITE, e, money, fdate, slug, NAMES

SLUG = "peliyagoda-fish"
URL = f"{SITE}/market/{SLUG}.html"
REPORTS = 24        # newest reports to read (about one month)
MAX_AGE = 14        # days
FISH = ["Kelawalla", "Thalapath", "Balaya", "Paraw", "Salaya", "Hurulla", "Linna"]
DRIED = ["Katta (Imp)", "Sprat (Imp)"]
OLD_NOTE_FROM = "Wholesale prices: <a"       # start / end of the source line in the shared page footer
OLD_NOTE_TO = "Not an official publication."


def d_(iso):
    return datetime.date.fromisoformat(iso)


def read_reports(pdf_dir="pdfs", n=REPORTS):
    """{date: {fish: {"wholesale": {market: price}, "retail": {market: price}}}}, oldest first."""
    files = sorted(glob.glob(os.path.join(pdf_dir, "price_report_*_e*.pdf")), key=lambda f: (date_from(f), f))[-n:]
    out = {}
    for f in files:
        rows = parse_page2(f)
        day = {k: extract_prices(r["category"], r["values"], k) for k, r in rows.items()
               if r["category"] == "Fish" or k in FISH_IN_OTHER}
        # The report's last retail column is Narahenpita (its name is only at the top of the table).
        for k, p in day.items():
            if "Marandagahamula" in p["retail"]:      # (older copy of update.py)
                p["retail"]["Narahenpita"] = p["retail"].pop("Marandagahamula")
        if day:
            out[date_from(f)] = day
    return dict(sorted(out.items()))


def history(rep, name, kind, market):
    """[(date, price)] for one fish in one market, oldest first."""
    h = [(d, ((day.get(name) or {}).get(kind) or {}).get(market)) for d, day in rep.items()]
    return [(d, v) for d, v in h if v is not None]


def fresh(h, newest):
    return bool(h) and (d_(newest) - d_(h[-1][0])).days <= MAX_AGE


def si_name(name):
    return (NAMES.get(name) or {}).get("si", name)


def name_cell(name):
    link = f"../price/{slug(name)}.html"
    label = e(si_name(name))
    if os.path.exists(os.path.join("price", slug(name) + ".html")):
        label = f'<a href="{link}">{label}</a>'
    return f'{label}<br><small style="color:var(--muted)">{e(name)}</small>'


def small(t):
    return f'<br><small style="font-weight:500;color:var(--muted)">{t}</small>'


def day_si(iso):
    from build_market_pages import short_si
    return short_si(iso)


def change(h):
    """Change against the previous Peliyagoda price, with the date of that price."""
    if len(h) < 2:
        return "—"
    (d0, a), (_, b) = h[-2], h[-1]
    pct = (b - a) / a * 100
    k = "flat" if abs(pct) < 0.5 else ("up" if pct > 0 else "down")
    arrow = {"up": "▲", "down": "▼", "flat": "■"}[k]
    return (f'<span class="chg {k}" style="font-size:13px;padding:3px 8px">{arrow} {pct:+.0f}%</span>'.replace("+0%", "0%").replace("-0%", "0%")
            + small(f"{day_si(d0)}: {money(a)}"))


def price_cell(rep, name, kind, market, newest, cls="n"):
    h = history(rep, name, kind, market)
    if not fresh(h, newest):
        return f'<td class="{cls}">—</td>'
    return f'<td class="{cls}">{money(h[-1][1])}{small(day_si(h[-1][0]))}</td>'


def build(rep):
    from build_market_pages import shell, dl_buttons
    newest = list(rep)[-1]                                   # newest report
    pel = {n: history(rep, n, "wholesale", "Peliyagoda") for n in FISH}
    show = [n for n in FISH if fresh(pel[n], newest)]
    if not show:
        return None
    show.sort(key=lambda n: (-d_(pel[n][-1][0]).toordinal(), FISH.index(n)))     # newest prices first
    top_date = pel[show[0]][-1][0]                           # newest Peliyagoda price
    today_list = [n for n in show if pel[n][-1][0] == top_date]
    older = [n for n in show if pel[n][-1][0] != top_date]
    d_si, d_en = fdate(d_(top_date), "si"), fdate(d_(top_date), "en")

    # ---- the answer, first
    ans = ", ".join(f"{si_name(n)} රු. {money(pel[n][-1][1])}" for n in today_list)
    body = (f'<p class="crumb"><a href="../index.html">TopGoviya.lk</a> / <a href="index.html">වෙළඳපොළ මිල</a> / '
            f'<a href="peliyagoda.html">පෑලියගොඩ</a> / මාළු</p>'
            f'<h1>🐟 පෑලියගොඩ මාලු මිල අද</h1>'
            f'<p class="alt">Peliyagoda fish market price list today<br>பேலியகோட மீன் சந்தை விலை இன்று</p>'
            f'<p style="background:var(--card);border:1px solid var(--line);border-left:4px solid #0e4f4a;border-radius:10px;'
            f'padding:10px 12px;margin:14px 0 0;font-size:15px;line-height:1.6">📌 <b>{d_si} තොග මිල (කිලෝවකට):</b> {e(ans)}.'
            f'<span lang="en" style="display:block;margin-top:4px;font-size:13px;color:var(--muted)">Wholesale price per kg on {d_en}: '
            + e(", ".join(f"{n} Rs. {money(pel[n][-1][1])}" for n in today_list)) + '.</span></p>'
            f'<p class="stale" id="oldNote" data-d="{newest}" hidden></p>')

    # ---- table 1: Peliyagoda
    rows = "".join(f'<tr><td>{name_cell(n)}</td><td class="n">{money(pel[n][-1][1])}'
                   f'{small(day_si(pel[n][-1][0]))}</td><td class="n">{change(pel[n])}</td></tr>' for n in show)
    body += (f'<h2>පෑලියගොඩ තොග මිල<span>Peliyagoda wholesale, Rs. per kg</span></h2>'
             f'<div class="scroll"><table><thead><tr><th>මාළු / Fish</th><th class="n">මිල<br>Price</th>'
             f'<th class="n">කලින් මිල<br>Previous</th></tr></thead><tbody>{rows}</tbody></table></div>')
    if older:
        body += (f'<p class="tip">📅 හැම මිලක් යටම එහි දිනය තියෙනවා. {d_si} වාර්තාවේ {e(", ".join(si_name(n) for n in older))} '
                 f'සඳහා පෑලියගොඩ මිලක් නැහැ. ඒ නිසා පෙන්වන්නේ කලින් වාර්තාවක මිලයි.'
                 f'<br><span lang="en">Each price shows its own date. Fish missing from the {d_en} report show their last reported price.</span></p>')

    # ---- PDF / picture / share (wholesale price + its date, both markets)
    neg = {n: history(rep, n, "wholesale", "Negombo") for n in FISH}
    lines = [{"c": "පෑලියගොඩ තොග මිල"}] + [
        {"s": si_name(n), "e": n, "ws": pel[n][-1][1], "rt": day_si(pel[n][-1][0])} for n in show]
    nshow = [n for n in FISH if fresh(neg[n], newest)]
    if nshow:
        lines += [{"c": "මීගමුව තොග මිල"}] + [
            {"s": si_name(n), "e": n, "ws": neg[n][-1][1], "rt": day_si(neg[n][-1][0])} for n in nshow]
    data = {"key": "f", "kind": "cbsl", "slug": "peliyagoda", "fname": "fish-price-list", "si": "පෑලියගොඩ මාළු",
            "sub": "මාළු තොග මිල ලැයිස්තුව", "subEn": "Fish wholesale price list", "src": "මහ බැංකු වාර්තාව",
            "date": d_si, "iso": top_date, "url": URL, "logo": "../icon-192x192.png", "stale": "", "lines": lines,
            "foot": ["දත්ත: ශ්‍රී ලංකා මහ බැංකුවේ දෛනික මිල වාර්තාව. Central Bank of Sri Lanka daily price report.",
                     "තොග මිල, රු. / කි.ග්‍රෑ. · හැම මිලක් ළඟම එහි වාර්තා දිනය ඇත.",
                     "මිල ගණන් මඟපෙන්වීමක් පමණි. ඔබේ තීරණ ඔබේ වගකීම වේ."],
            "msg": f"පෑලියගොඩ මාලු තොග මිල ({d_si}, මහ බැංකුව) {URL}"}
    btn = dl_buttons("f", data)
    for a, b in (("'තොග / Wholesale'", "'තොග මිල (රු.)'"), ("'සිල්ලර / Retail'", "'මිල දිනය'"),
                 ("ctx.font = '700 31px ' + MONO; ctx.fillStyle = C.ink; ctx.fillText(L.rt != null ? money(L.rt) : '—', R3, y + 40);",
                  "ctx.font = '600 24px ' + SI; ctx.fillStyle = C.muted; ctx.fillText(L.rt || '—', R3, y + 40);")):
        if btn.count(a) != 1:
            raise ValueError("download button code changed: " + a[:40])
        btn = btn.replace(a, b)
    body += btn

    # ---- table 2: Negombo + Narahenpita
    rows = "".join(
        f'<tr><td>{name_cell(n)}</td>' + price_cell(rep, n, "wholesale", "Negombo", newest, "n w")
        + price_cell(rep, n, "retail", "Negombo", newest) + price_cell(rep, n, "retail", "Narahenpita", newest) + '</tr>'
        for n in FISH)
    body += (f'<h2>මීගමුව සහ නාරාහේන්පිට මිල<span>Negombo and Narahenpita, Rs. per kg</span></h2>'
             f'<p class="asof" style="margin:0 0 10px">තොග = තොග වෙළෙන්දා විකුණන මිල. සිල්ලර = පාරිභෝගිකයා ගෙවන මිල.</p>'
             f'<style>.f4 th,.f4 td{{padding:9px 8px}}.f4 td:first-child,.f4 th:first-child{{padding-left:12px}}'
             f'@media(max-width:480px){{.f4{{font-size:14px}}.f4 th{{font-size:12px}}}}</style>'
             f'<div class="scroll"><table class="f4"><thead><tr><th>මාළු / Fish</th><th class="n">මීගමුව<br>තොග</th>'
             f'<th class="n">මීගමුව<br>සිල්ලර</th><th class="n">නාරාහේන්පිට<br>සිල්ලර</th></tr></thead><tbody>{rows}</tbody></table></div>')

    # ---- table 3: lowest / highest in the last 30 days
    start = (d_(newest) - datetime.timedelta(days=30)).isoformat()
    rows = ""
    for n in FISH:
        v = [p for d, p in pel[n] if d >= start]
        if len(v) >= 5:
            rows += f'<tr><td>{name_cell(n)}</td><td class="n">{money(min(v))}</td><td class="n">{money(max(v))}</td><td class="n">{len(v)}</td></tr>'
    if rows:
        body += (f'<h2>පසුගිය දින 30 අඩුම සහ වැඩිම මිල<span>Peliyagoda wholesale, lowest and highest in 30 days</span></h2>'
                 f'<div class="scroll"><table class="f4"><thead><tr><th>මාළු / Fish</th><th class="n">අඩුම<br>Lowest</th>'
                 f'<th class="n">වැඩිම<br>Highest</th><th class="n">මිල ලැබුණු<br>දින ගණන</th></tr></thead><tbody>{rows}</tbody></table></div>')

    # ---- table 4: dried fish (Pettah)
    rows = "".join(f'<tr><td>{name_cell(n)}</td>' + price_cell(rep, n, "wholesale", "Pettah", newest, "n w")
                   + price_cell(rep, n, "retail", "Pettah", newest) + '</tr>'
                   for n in DRIED if fresh(history(rep, n, "wholesale", "Pettah"), newest))
    if rows:
        body += (f'<h2>කරවල සහ හාල් මැස්සෝ<span>Dried fish and sprats, Pettah, Rs. per kg</span></h2>'
                 f'<p class="asof" style="margin:0 0 10px">මේවා කොළඹ පිටකොටුවේ මිල. පෑලියගොඩ මිල නොවේ. / These are Pettah prices, not Peliyagoda.</p>'
                 f'<div class="scroll"><table><thead><tr><th>වර්ගය / Item</th><th class="n">තොග<br>Wholesale</th>'
                 f'<th class="n">සිල්ලර<br>Retail</th></tr></thead><tbody>{rows}</tbody></table></div>')

    # ---- good to know
    body += (f'<div class="story"><p><b>දැනගන්න</b></p>'
             f'<p>මේ මිල ගන්නේ ශ්‍රී ලංකා මහ බැංකුවේ දෛනික මිල වාර්තාවෙන්. නවතම වාර්තාව: {fdate(d_(newest), "si")}. '
             f'සෙනසුරාදා සහ ඉරිදා වාර්තාවක් නිකුත් වෙන්නේ නැහැ.</p>'
             f'<p>මාළුවාගේ ප්‍රමාණය සහ තත්ත්වය අනුව ඔබට ලැබෙන මිල වෙනස් වෙන්න පුළුවන්. මිලදී ගන්න කලින් වෙළෙන්දාගෙන් අහන්න.</p>'
             f'<p lang="en">Source: Central Bank of Sri Lanka daily price report. Newest report: {fdate(d_(newest), "en")}. '
             f'No reports on Saturday and Sunday. The price you get can change with size and quality.</p></div>'
             f'<p class="asof" style="font-size:12.5px"><a href="../data-sources.html">දත්ත මූලාශ්‍ර / Data sources</a> · '
             f'මිලක් වැරදි යැයි සිතේද? <a href="../contact.html?t=price">අපට දන්වන්න</a> / Spotted a wrong price? Tell us.</p>'
             f'<a class="cta" href="peliyagoda.html">🥬 පෑලියගොඩ එළවළු මිල බලන්න / Peliyagoda vegetable prices →</a>')
    # if the robot ever stops, tell the visitor instead of looking fresh
    body += ('<script>(function(){var n=document.getElementById("oldNote");if(!n)return;'
             'var k=Math.floor((Date.now()-new Date(n.getAttribute("data-d")+"T00:00:00+05:30"))/864e5);'
             'if(k>=5){n.hidden=false;n.textContent="⏳ මේ මිල දින "+k+"ක් පරණයි. / These prices are "+k+" days old.";}})();</script>')

    title = f"පෑලියගොඩ මාලු මිල අද {d_(top_date).strftime('%Y.%m.%d')} | Peliyagoda Fish Market Price List Today"
    desc = (f"Peliyagoda fish market price list today ({d_en}), wholesale per kg: "
            + ", ".join(f"{n} Rs. {money(pel[n][-1][1])}" for n in today_list)
            + ". Negombo prices too. PDF download. පෑලියගොඩ මාළු මිල අද.")
    jsonld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "TopGoviya.lk", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": "Market prices", "item": f"{SITE}/market/"},
        {"@type": "ListItem", "position": 3, "name": "Peliyagoda market price", "item": f"{SITE}/market/peliyagoda.html"},
        {"@type": "ListItem", "position": 4, "name": "Peliyagoda fish price", "item": URL}]}
    page = shell(title, desc, URL, body, jsonld)
    i, j = page.index(OLD_NOTE_FROM), page.index(OLD_NOTE_TO)
    page = (page[:i] + 'Fish prices: <a href="https://www.cbsl.gov.lk/en/statistics/economic-indicators/price-report" rel="noopener">'
            'Central Bank of Sri Lanka daily price report</a>. ' + page[j:])
    return page, newest


def make(pdf_dir="pdfs"):
    """Writes the page. Returns the newest report date, or None (old page kept)."""
    rep = read_reports(pdf_dir)
    r = build(rep) if rep else None
    if not r:
        return None
    with open(f"market/{SLUG}.html", "w", encoding="utf-8", newline="\n") as f:
        f.write(r[0])
    print(f"Built market/{SLUG}.html, newest report {r[1]}")
    return r[1]


if __name__ == "__main__":
    import sys
    make(sys.argv[1] if len(sys.argv) > 1 else "pdfs")
