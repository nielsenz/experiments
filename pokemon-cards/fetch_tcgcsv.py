"""Download TCGplayer price history for one or more Pokémon sets from tcgcsv.com.

Reads public daily snapshots only. Each daily archive is downloaded once into
data/archive/ and never fetched again; only <date>/3/<groupId>/prices is kept.

    python fetch_tcgcsv.py                 # Scarlet & Violet 151 (group 23237)
    python fetch_tcgcsv.py --group 23237 --start 2024-02-08 --end 2026-12-05
    python fetch_tcgcsv.py --group 23821 23651 23353 23228 2848   # several sets, one pass
    python fetch_tcgcsv.py --category 85 --all-groups               # every Japanese set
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
CATEGORY = 3  # Pokémon (English); 85 is Pokemon Japan. Set with --category.
PREFIX = {3: "", 85: "jp-"}  # data folder prefix per category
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


_groups = None


def all_groups():
    global _groups
    if _groups is None:
        _groups = get_json(f"{BASE}/tcgplayer/{CATEGORY}/groups")["results"]
    return _groups


def find_group(group_id=None, name=None):
    groups = all_groups()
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


def extract_prices(archive, day, targets):
    """Extract <day>/3/<groupId>/prices for each (groupId, prices_dir) in targets,
    in one pass over the archive. Returns the groupIds found."""
    members = {f"{day}/{CATEGORY}/{gid}/prices": (gid, d) for gid, d in targets}
    found = []
    with tempfile.TemporaryDirectory() as tmp:
        if SEVEN_ZIP:  # native 7-Zip is ~4x faster than py7zr on these PPMd archives
            # a member missing from the archive (set not released yet) is not an error
            subprocess.run([SEVEN_ZIP, "x", "-y", f"-o{tmp}", str(archive), *members],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            with py7zr.SevenZipFile(archive) as z:
                present = [m for m in members if m in set(z.getnames())]
                if present:
                    z.reset()
                    z.extract(path=tmp, targets=present)
        for member, (gid, prices_dir) in members.items():
            src = Path(tmp) / member
            if src.exists():
                shutil.move(src, prices_dir / f"{day}.json")
                found.append(gid)
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--group", type=int, nargs="+", default=[23237],
                    help="one or more TCGplayer groupIds (default: SV 151)")
    ap.add_argument("--name", nargs="+", help="find sets by name instead of groupId")
    ap.add_argument("--category", type=int, default=3, help="3 = Pokémon (English), 85 = Pokemon Japan")
    ap.add_argument("--all-groups", action="store_true", help="every set in the category")
    ap.add_argument("--start", default="2024-02-08")
    ap.add_argument("--end", default=None, help="last day, default yesterday (UTC)")
    args = ap.parse_args()

    global CATEGORY
    CATEGORY = args.category
    if args.all_groups:
        groups = all_groups()
        DATA.mkdir(exist_ok=True)
        (DATA / f"{PREFIX.get(CATEGORY, f'c{CATEGORY}-')}groups.json").write_text(json.dumps(groups, indent=1))
    elif args.name:
        groups = [find_group(name=n) for n in args.name]
    else:
        groups = [find_group(group_id=g) for g in args.group]
    sets = []
    for group in groups:
        out_dir = DATA / (PREFIX.get(CATEGORY, f"c{CATEGORY}-") + slugify(group["name"]))
        prices_dir = out_dir / "prices"
        prices_dir.mkdir(parents=True, exist_ok=True)
        products_file = out_dir / "products.json"
        # with --all-groups, keep product lists already saved (hundreds of requests otherwise)
        products = (json.loads(products_file.read_text()) if args.all_groups and products_file.exists()
                    else save_products(group, out_dir))
        print(f"{group['name']} (group {group['groupId']}): {len(products)} products -> {out_dir}")
        sets.append((group["groupId"], prices_dir))

    start = dt.date.fromisoformat(args.start)
    end = dt.date.fromisoformat(args.end) if args.end else dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)
    # Downloads stay sequential and paced; extraction is local CPU work, so it
    # runs on a few threads (7z is a subprocess, so threads run in parallel).
    day, fetched, no_archive, jobs = start, 0, [], {}
    with ThreadPoolExecutor(max_workers=EXTRACT_WORKERS) as pool:
        while day <= end:
            ds = day.isoformat()
            archive, was_fetched = download_archive(ds)
            fetched += was_fetched and archive is not None
            todo = [(gid, d) for gid, d in sets if not (d / f"{ds}.json").exists()]
            if archive is None:
                no_archive.append(ds)
            elif todo:
                jobs[ds] = (pool.submit(extract_prices, archive, ds, todo), todo)
            if was_fetched and fetched and fetched % 50 == 0:
                print(f"  {ds}: {fetched} archives downloaded so far", flush=True)
            day += dt.timedelta(days=1)

    not_in_archive = {gid: [] for gid, _ in sets}
    for ds, (job, todo) in sorted(jobs.items()):
        found = job.result()
        for gid, _ in todo:
            if gid not in found:
                not_in_archive[gid].append(ds)

    print(f"downloaded {fetched} new archives; {len(no_archive)} days had no archive"
          + (f" ({', '.join(no_archive[:10])})" if no_archive else ""))
    for gid, prices_dir in sets:
        miss = not_in_archive[gid]
        span = f", not in the archive on {len(miss)} days ({miss[0]} to {miss[-1]})" if miss else ""
        print(f"  group {gid}: {len(list(prices_dir.glob('*.json')))} days on disk{span}")


if __name__ == "__main__":
    main()
