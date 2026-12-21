"""Weekly eBay Australia prices for the binder tracker.

Pulls the last 14 days of eBay.com.au sold listings (Australian sellers only) for the cards in
prices/cards.json through Apify (actor caffein.dev/ebay-sold-listings), keeps only clean raw
English copies of the exact card, and writes prices.js:

  typical price (median of the last 7 days, or 14 if the week had under 3 sales), the last sale,
  and the median of the last 7 days vs the 7 days before
  (arrow up / down, or steady when the move is under 3%).

Run:  APIFY_TOKEN=... python prices/update_prices.py
Or:   python prices/update_prices.py --from-files raw1.json raw2.json   (no internet, no cost)
"""
import json
import os
import re
import statistics
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "prices" / "cards.json"
OUT = ROOT / "prices.js"
SALES_LOG = ROOT / "prices" / "sales.json"   # every clean sale we've seen, so history builds up

ACTOR = "caffein.dev~ebay-sold-listings"
PRICE_PER_RESULT = 0.0035
DAYS = 8                       # each Monday pulls the last 8 days; older weeks come from prices/sales.json
COUNT = 35
MAX_SPEND_USD = 2.5            # hard cap for one weekly run
STEADY_BAND = 0.03             # moves smaller than 3% show as steady
MIN_PER_WEEK = 3               # sales needed in each week before showing an arrow

BAD = re.compile(r"\b(psa|cgc|bgs|beckett|graded|slab|ace\s*\d|tag\s*\d|gem\s*mint\s*10|lot|bundle|"
                 r"proxy|custom|orica|replica|fake|japanese|jpn|japan|chinese|korean|thai|indonesian|"
                 r"french|fr|carte|fran[cç]ais|german|deutsch|italian|italiano|spanish|espa[nñ]ol|portuguese|"
                 r"pick|choose|select|complete\s*set|master\s*set|booster\s*box|"
                 r"empty|damaged|creased|jumbo|oversized?)\b|\b\d+\s*x\b|\bx\s*\d+\b|\s[&+]\s", re.I)


def money(s):
    if s is None:
        return None
    m = re.search(r"[\d,]+(?:\.\d+)?", str(s))
    return float(m.group(0).replace(",", "")) if m else None


def matches(card, title):
    t = (title or "").lower()
    if BAD.search(t):
        return False
    if not all(re.search(rf"\b{re.escape(w)}\b", t) for w in card["must"]):
        return False
    if any(w in t for w in card.get("not", [])):
        return False
    if card.get("any") and not any(w in t for w in card["any"]):
        return False
    return bool(re.search(card["number"], t))


def clean(card, items):
    out = []
    for it in items:
        if it.get("keyword") != card["query"]:
            continue
        if not matches(card, it.get("title")):
            continue
        # On ebay.com.au, itemLocation is empty for Australian sellers and names the country for
        # sellers abroad. The search's "domestic" filter lets some overseas sellers through.
        if it.get("itemLocation"):
            continue
        # Best Offer sales only show the asking price, not what was paid, so they're left out.
        if it.get("isBestOfferAccepted") or it.get("listingType") == "best_offer_accepted":
            continue
        price = money(it.get("soldPrice"))
        if not price or (it.get("soldCurrency") or "AUD").upper() != "AUD" or not it.get("endedAt"):
            continue
        # Delivered price: the card plus postage, which is what a buyer actually pays.
        ship = 0.0
        if it.get("shippingType") not in ("free", "pickup") and it.get("shippingPrice"):
            if (it.get("shippingCurrency") or "AUD").upper() != "AUD":
                continue
            ship = money(it.get("shippingPrice")) or 0.0
        out.append({"id": str(it.get("itemId")), "date": it["endedAt"], "price": round(price + ship, 2),
                    "item": round(price, 2), "shipping": round(ship, 2),
                    "title": it.get("title"), "url": it.get("url")})
    return out


def drop_outliers(sales):
    if len(sales) < 5:
        return sales
    med = statistics.median(s["price"] for s in sales)
    return [s for s in sales if 0.4 * med <= s["price"] <= 2.5 * med]


def summarise(sales, today):
    sales = sorted(drop_outliers(sales), key=lambda s: s["date"], reverse=True)
    if not sales:
        return None
    week = today - timedelta(days=7)
    fortnight = today - timedelta(days=14)
    this = [s["price"] for s in sales if date.fromisoformat(s["date"]) > week]
    prev = [s["price"] for s in sales if fortnight < date.fromisoformat(s["date"]) <= week]
    recent = this if len(this) >= MIN_PER_WEEK else this + prev
    typical = statistics.median(recent) if len(recent) >= MIN_PER_WEEK else sales[0]["price"]
    res = {"typical": round(typical, 2), "typicalN": len(recent) if len(recent) >= MIN_PER_WEEK else 1,
           "last": sales[0]["price"], "lastDate": sales[0]["date"], "lastUrl": sales[0]["url"],
           "n7": len(this), "nPrev": len(prev)}
    if len(this) >= MIN_PER_WEEK and len(prev) >= MIN_PER_WEEK:
        m1, m0 = statistics.median(this), statistics.median(prev)
        ch = (m1 - m0) / m0
        res.update(week=round(m1, 2), prevWeek=round(m0, 2), change=round(ch, 3),
                   trend="up" if ch > STEADY_BAND else "down" if ch < -STEADY_BAND else "steady")
    else:
        res["trend"] = None
    return res


# ------------------------------------------------------------------ Apify
def run_searches(cards, token):
    import requests
    api, h = "https://api.apify.com/v2", {"Authorization": f"Bearer {token}"}
    queries = sorted({c["query"] for c in cards.values()})
    batches = [queries[i:i + 6] for i in range(0, len(queries), 6)]
    cap = round(MAX_SPEND_USD / len(batches), 2)
    runs = []
    for kw in batches:
        body = {"keywords": kw, "ebaySite": "ebay.com.au", "itemLocation": "domestic", "daysToScrape": DAYS,
                "count": COUNT, "categoryId": "183454", "sortOrder": "endedRecently", "exactMatch": False}
        r = requests.post(f"{api}/acts/{ACTOR}/runs", headers=h, json=body, timeout=60,
                          params={"timeout": 900, "maxTotalChargeUsd": cap})
        r.raise_for_status()
        runs.append(r.json()["data"]["id"])
    items, cost = [], 0.0
    for rid in runs:
        for _ in range(30):
            run = requests.get(f"{api}/actor-runs/{rid}", headers=h, params={"waitForFinish": 60}, timeout=90).json()["data"]
            if run["status"] not in ("READY", "RUNNING"):
                break
        cost += float(run.get("usageTotalUsd") or 0)
        if run.get("defaultDatasetId"):
            items += requests.get(f"{api}/datasets/{run['defaultDatasetId']}/items", headers=h,
                                  params={"clean": "true", "format": "json"}, timeout=120).json()
    return items, round(cost, 3)


def main():
    cards = json.loads(CARDS.read_text())
    if "--from-files" in sys.argv:
        items = [it for p in sys.argv[sys.argv.index("--from-files") + 1:] for it in json.loads(Path(p).read_text())]
        cost = None
    else:
        token = os.environ.get("APIFY_TOKEN")
        if not token:
            sys.exit("APIFY_TOKEN is not set")
        items, cost = run_searches(cards, token)

    # Keep every clean sale we've ever seen (dedupe by eBay item), so a quiet week still has a last sale.
    log = json.loads(SALES_LOG.read_text()) if SALES_LOG.exists() else {}
    for key, card in cards.items():
        known = {s["id"]: s for s in log.get(key, [])}
        for s in clean(card, items):
            known[s["id"]] = s
        log[key] = sorted(known.values(), key=lambda s: s["date"], reverse=True)[:200]
    SALES_LOG.write_text(json.dumps(log, indent=1, ensure_ascii=False))

    today = date.today()
    prices = {k: summarise(v, today) for k, v in log.items() if k in cards}
    prices = {k: v for k, v in prices.items() if v}
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "source": "eBay Australia sold listings, Australian sellers, delivered price (card + postage), Best Offers excluded",
           "currency": "AUD", "cost_usd": cost, "prices": prices}
    OUT.write_text("// Written by prices/update_prices.py. Don't edit by hand.\nwindow.PRICES = "
                   + json.dumps(out, indent=1, ensure_ascii=False) + ";\n")
    print(f"{len(prices)} of {len(cards)} cards priced from {len(items)} listings" + (f", cost US${cost}" if cost is not None else ""))
    for k, v in prices.items():
        print(f"  {k:16} last ${v['last']:>7.2f} {v['lastDate']}  7d n={v['n7']} prev n={v['nPrev']}  {v['trend']} {v.get('change','')}")


if __name__ == "__main__":
    main()
