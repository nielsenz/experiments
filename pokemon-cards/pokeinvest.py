"""Small cached client for the PokeInvest data API (https://www.pokeinvest.io/data-api).

Every response is saved under data/pokeinvest/ and never fetched twice, because the
free key allows 1,000 calls a month. The key is read from .env (POKEINVEST_API_KEY)
and sent only in the X-API-Key header.

    python pokeinvest.py search "umbreon vmax 215"
    python pokeinvest.py sales 246723
    python pokeinvest.py price-history 246723
    python pokeinvest.py calls                      # calls made so far this month
"""
import argparse
import datetime as dt
import json
import pathlib
import re
import sys
import time

import requests

HERE = pathlib.Path(__file__).parent
CACHE = HERE / "data" / "pokeinvest"
BASE = "https://www.pokeinvest.io"
MONTHLY_CAP = 900          # stop before the free tier's 1,000
PAUSE = 0.5                # seconds between live calls
KEYED = {"sales", "price-history", "prices", "population", "population-history"}


class CapReached(RuntimeError):
    pass


def _key():
    for line in (HERE / ".env").read_text().splitlines():
        if line.startswith("POKEINVEST_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("POKEINVEST_API_KEY is not set in .env")


def _ledger():
    p = CACHE / "_calls.json"
    return json.loads(p.read_text()) if p.exists() else {}


def calls_this_month():
    return _ledger().get(dt.date.today().strftime("%Y-%m"), 0)


def _count_call(headers):
    led = _ledger()
    m = dt.date.today().strftime("%Y-%m")
    led[m] = led.get(m, 0) + 1
    limits = {k: v for k, v in headers.items() if re.search(r"limit|remaining|quota", k, re.I)}
    if limits:
        led["last_limit_headers"] = limits
    (CACHE / "_calls.json").write_text(json.dumps(led, indent=1))


def get(endpoint, card=None, cap=MONTHLY_CAP, **params):
    """Cached GET. Returns the JSON body, or {"_status": 404} for an unknown card."""
    params = {k: v for k, v in sorted(params.items()) if v is not None}
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", "_".join([str(card or "")] + [f"{k}-{v}" for k, v in params.items()]))
    path = CACHE / endpoint / f"{slug}.json"
    if path.exists():
        return json.loads(path.read_text())
    path.parent.mkdir(parents=True, exist_ok=True)
    keyed = endpoint in KEYED
    if keyed and calls_this_month() >= cap:
        raise CapReached(f"{calls_this_month()} keyed calls this month, cap is {cap}")
    url = f"{BASE}/api/{endpoint}" + (f"/{card}" if card else "")
    headers = {"User-Agent": "pokemon-cards-backtest"}
    if keyed:
        headers["X-API-Key"] = _key()
    r = requests.get(url, params=params, headers=headers, timeout=60)
    if keyed:
        _count_call(r.headers)
    time.sleep(PAUSE)
    if r.status_code == 404:
        body = {"_status": 404}
    elif r.status_code == 200:
        body = r.json()
    else:   # 401 / 429 / 5xx: do not cache, so a later run can retry
        raise RuntimeError(f"{endpoint} {card}: HTTP {r.status_code} {r.text[:200]}")
    path.write_text(json.dumps(body))
    return body


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("endpoint")
    ap.add_argument("card", nargs="?")
    ap.add_argument("--grade")
    ap.add_argument("--days", type=int)
    a = ap.parse_args()
    if a.endpoint == "calls":
        print(json.dumps(_ledger(), indent=1))
        sys.exit()
    if a.endpoint == "search":
        out = get("search", q=a.card, limit=8)
    else:
        out = get(a.endpoint, a.card, grade=a.grade, days=a.days)
    print(json.dumps(out, indent=1)[:6000])
