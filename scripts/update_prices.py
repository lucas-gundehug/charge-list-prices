#!/usr/bin/env python3
"""Read operator list prices and update list-prices.json.

Only operators whose public price page states an ad hoc price including VAT
are included: OK and Circle K (verified 15 Dec 2026). Q8 and Eviny do not
state VAT on their pages and E.ON's prices are app/subscription prices, so
they stay out until that changes. Format: docs/list-prices.md in the
charge repository.
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = {"User-Agent": "charge-list-prices (+https://github.com/lucas-gundehug/charge-list-prices)"}
OUT = Path(__file__).resolve().parent.parent / "list-prices.json"
REFRESH_AFTER_HOURS = 48  # rows expire in Charge after 4 days


def fetch_text(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8", "replace")
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text)


def price(s):
    v = float(s.replace(".", "").replace(",", "."))
    if not 1.60 <= v <= 10:
        raise ValueError(f"price out of range: {v}")
    return v


def ok_row(now):
    url = "https://www.ok.dk/privat/produkter/opladning/ude/ladestander-priser"
    t = fetch_text(url)
    ac = re.search(r"Normallader \(3,7-22 kW\)\s*([\d.,]+) kr\./kWh", t)
    dc_under = re.search(r"Hurtiglader \(23-99 kW\)\s*([\d.,]+) kr\./kWh", t)
    dc = re.search(r"Lynlader \(100\+ kW\)\s*([\d.,]+) kr\./kWh", t)
    date = re.search(r"inkl\. moms gældende d\. (\d{2})\.(\d{2})\.(\d{4})", t)
    if not (ac and dc_under and dc and date):
        raise ValueError("OK page did not match expected pattern")
    return {
        "operator": "OK",
        "ac": price(ac.group(1)),
        "dcUnder100": price(dc_under.group(1)),
        "dc": price(dc.group(1)),
        "priceDate": f"{date.group(3)}-{date.group(2)}-{date.group(1)}",
        "sourceUrl": url,
        "fetchedAt": now,
    }


def circlek_row(now):
    url = "https://www.circlek.dk/opladning/pris"
    t = fetch_text(url)
    m = re.search(r"El-Lynlader.*?Pris inkl\. moms:?\s*([\d.,]+).*?Dato:?\s*(\d{4}-\d{2}-\d{2})", t)
    if not m:
        raise ValueError("Circle K page did not match expected pattern")
    return {
        "operator": "Circle K",
        "dc": price(m.group(1)),
        "priceDate": m.group(2),
        "sourceUrl": url,
        "fetchedAt": now,
    }


def main():
    now_dt = datetime.now(timezone.utc)
    now = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    rows, errors = [], []
    for fn in (ok_row, circlek_row):
        try:
            rows.append(fn(now))
        except Exception as e:  # keep going; a missing operator is reported
            errors.append(f"{fn.__name__}: {e}")
    if not rows:
        print("No prices read:\n" + "\n".join(errors), file=sys.stderr)
        return 1

    old = {}
    if OUT.exists():
        try:
            old = {r["operator"]: r for r in json.loads(OUT.read_text())["prices"]}
        except Exception:
            old = {}

    def price_key(r):
        return {k: r.get(k) for k in ("ac", "dcUnder100", "dc", "priceDate")}

    changed = [r["operator"] for r in rows if price_key(old.get(r["operator"], {})) != price_key(r)]
    stale = False
    for r in rows:
        prev = old.get(r["operator"], {}).get("fetchedAt")
        if prev:
            age_h = (now_dt - datetime.fromisoformat(prev.replace("Z", "+00:00"))).total_seconds() / 3600
            stale = stale or age_h >= REFRESH_AFTER_HOURS
    if old and not changed and not stale:
        print("Prices unchanged and file is fresh; nothing to commit.")
        return 0

    data = {"version": 1, "generatedAt": now, "prices": rows}
    OUT.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print("Updated:", ", ".join(changed) if changed else "fetchedAt refresh")
    if errors:
        print("Warnings:\n" + "\n".join(errors), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
