"""Download TCGplayer price history for one Pokémon set from tcgcsv.com.

Reads public daily snapshots only. Each daily archive is downloaded once into
data/archive/ and never fetched again; only <date>/3/<groupId>/prices is kept.

    python fetch_tcgcsv.py                 # Scarlet & Violet 151 (group 23237)
    python fetch_tcgcsv.py --group 23237 --start 2024-02-08 --end 2026-12-05
"""

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
import time
from pathlib import Path

import py7zr
import requests

BASE = "https://tcgcsv.com"
CATEGORY = 3  # Pokémon
USER_AGENT = "pokemon-cards-backtest/0.1 (personal research; github.com/nielsenz/experiments)"
PAUSE = 0.25
EXTRACT_WORKERS = 3
SEVEN_ZIP = shutil.which("7zz") or shutil.which("7z")
HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

session = requests.Session()
session.headers["User-Agent"] = USER_AGENT


def polite_get(url, tries=8):
    """GET with the base pause; on 429/5xx wait (Retry-After, else 30s doubling) and retry."""
    wait = 30
    for attempt in range(tries):
        r = session.get(url, timeout=300)
        time.sleep(PAUSE)
        if r.status_code != 429 and r.status_code < 500:
            return r
        retry_after = r.headers.get("Retry-After", "")
        delay = int(retry_after) if retry_after.isdigit() else wait
        print(f"  {r.status_code} on {url.rsplit('/', 1)[-1]}, waiting {delay}s", flush=True)
        time.sleep(delay)
        wait = min(wait * 2, 900)
    r.raise_for_status()
    return r


def get_json(url):
    r = polite_get(url)
    r.raise_for_status()
    return r.json()


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def find_group(group_id=None, name=None):
    groups = get_json(f"{BASE}/tcgplayer/{CATEGORY}/groups")["results"]
    for g in groups:
        if group_id is not None and g["groupId"] == group_id:
            return g
        if name and name.lower() in g["name"].lower():
            return g
    sys.exit(f"set not found: group={group_id} name={name!r}")


def save_products(group, out_dir):
    rows = get_json(f"{BASE}/tcgplayer/{CATEGORY}/{group['groupId']}/products")["results"]
    products = []
    for p in rows:
        ext = {e["name"]: e["value"] for e in p.get("extendedData", [])}
        products.append({
            "productId": p["productId"],
            "name": p["name"],
            "rarity": ext.get("Rarity"),
            "number": ext.get("Number"),
        })
    (out_dir / "products.json").write_text(json.dumps(products, indent=1))
    return products


def download_archive(day):
    """Return the local path of the day's archive, downloading it only if absent."""
    arch_dir = DATA / "archive"
    arch_dir.mkdir(parents=True, exist_ok=True)
    path = arch_dir / f"prices-{day}.ppmd.7z"
    if path.exists():
        return path, False
    r = polite_get(f"{BASE}/archive/tcgplayer/prices-{day}.ppmd.7z")
    if r.status_code == 404:
        return None, True
    r.raise_for_status()
    tmp = path.with_suffix(".part")
    tmp.write_bytes(r.content)
    tmp.rename(path)
    return path, True


def extract_prices(archive, day, group_id, prices_dir):
    member = f"{day}/{CATEGORY}/{group_id}/prices"
    with tempfile.TemporaryDirectory() as tmp:
        if SEVEN_ZIP:  # native 7-Zip is ~4x faster than py7zr on these PPMd archives
            subprocess.run([SEVEN_ZIP, "x", "-y", f"-o{tmp}", str(archive), member],
                           check=True, stdout=subprocess.DEVNULL)
        else:
            with py7zr.SevenZipFile(archive) as z:
                if member not in z.getnames():
                    return False
                z.extract(path=tmp, targets=[member])
        src = Path(tmp) / member
        if not src.exists():
            return False
        shutil.move(src, prices_dir / f"{day}.json")
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--group", type=int, default=23237, help="TCGplayer groupId (default: SV 151)")
    ap.add_argument("--name", help="find the set by name instead of groupId")
    ap.add_argument("--start", default="2024-02-08")
    ap.add_argument("--end", default=None, help="last day, default yesterday (UTC)")
    args = ap.parse_args()

    group = find_group(None if args.name else args.group, args.name)
    gid = group["groupId"]
    out_dir = DATA / slugify(group["name"])
    prices_dir = out_dir / "prices"
    prices_dir.mkdir(parents=True, exist_ok=True)
    products = save_products(group, out_dir)
    print(f"{group['name']} (group {gid}): {len(products)} products -> {out_dir}")

    start = dt.date.fromisoformat(args.start)
    end = dt.date.fromisoformat(args.end) if args.end else dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)
    # Downloads stay sequential and paced; extraction is local CPU work, so it
    # runs on a few threads (7z is a subprocess, so threads run in parallel).
    day, fetched, missing, jobs = start, 0, [], {}
    with ThreadPoolExecutor(max_workers=EXTRACT_WORKERS) as pool:
        while day <= end:
            ds = day.isoformat()
            out = prices_dir / f"{ds}.json"
            archive, was_fetched = download_archive(ds)
            fetched += was_fetched and archive is not None
            if archive is None:
                missing.append(ds)
            elif not out.exists():
                jobs[ds] = pool.submit(extract_prices, archive, ds, gid, prices_dir)
            if was_fetched and fetched and fetched % 50 == 0:
                print(f"  {ds}: {fetched} archives downloaded so far", flush=True)
            day += dt.timedelta(days=1)
    extracted = 0
    for ds, job in sorted(jobs.items()):
        if job.result():
            extracted += 1
        else:
            missing.append(ds)
    missing.sort()

    print(f"downloaded {fetched} new archives, extracted {extracted} days, "
          f"{len(list(prices_dir.glob('*.json')))} days on disk, {len(missing)} missing")
    if missing:
        print("missing:", ", ".join(missing[:20]) + (" ..." if len(missing) > 20 else ""))


if __name__ == "__main__":
    main()
