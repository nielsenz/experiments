"""Backtest: how often did TCGplayer listings sit far enough under fair value to
profit after tax, fees and shipping?

    python backtest.py                               # data/sv-scarlet-violet-151
    python backtest.py --set-dir data/<set-slug> --out results/<set-slug>
    python backtest.py --sealed-only                 # sealed products only
    python backtest.py --max-stuck-days 14           # drop lows unchanged for >14 days

Uses the daily snapshots from fetch_tcgcsv.py. Reads local files only.
"""

import argparse
import glob
import json
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent

# --- model ---
HALF_LIFE = 7            # days, EMA of card level vs. group index
MIN_GROUP = 5            # rarities with fewer cards use the whole-set index
# --- eligibility / signal ---
MIN_FAIR = 20.0
LOOKBACK, MIN_PRICED = 30, 20
SIGNAL_GAP = 0.30
COOLDOWN = 14
# --- costs ---
SALES_TAX = 0.08375
SHIP_IN = 3.00
EBAY_FEE, EBAY_FIXED, SHIP_OUT = 0.1325, 0.40, 5.00
HOLD_FROM, HOLD_TO = 7, 30
LONG_FROM, LONG_TO = 166, 194    # second exit: ~6 months (180 days +/- 2 weeks)
BUCKETS = [-np.inf, 0, .10, .20, .25, .30, .40, .50, np.inf]
LABELS = ["<0%", "0-10%", "10-20%", "20-25%", "25-30%", "30-40%", "40-50%", "50%+"]


def load(set_dir):
    rows = []
    for f in sorted(glob.glob(os.path.join(set_dir, "prices", "*.json"))):
        day = Path(f).stem
        for r in json.load(open(f))["results"]:
            rows.append((day, f"{r['productId']}|{r['subTypeName']}",
                         r.get("marketPrice"), r.get("lowPrice")))
    df = pd.DataFrame(rows, columns=["day", "key", "market", "low"])
    if df.empty or df["market"].isna().all():
        raise SystemExit(f"{set_dir}: no price rows to backtest")
    df["day"] = pd.to_datetime(df["day"])
    days = pd.date_range(df["day"].min(), df["day"].max(), freq="D")
    market = df.pivot_table(index="day", columns="key", values="market", aggfunc="first").reindex(days)
    low = df.pivot_table(index="day", columns="key", values="low", aggfunc="first").reindex(days)
    low = low.reindex(columns=market.columns)
    market = market.where(market > 0)
    low = low.where(low > 0)
    products = {p["productId"]: p for p in json.load(open(os.path.join(set_dir, "products.json")))}
    return market, low, products


SEALED_WORDS = re.compile(
    r"\b(booster|box|pack|packs|deck|decks|collection|set|tin|bundle|file|kit|case|display|"
    r"starter|premium|gift|binder|sleeves?|playmat|blister|special|bag|album|build)\b",
    re.I)


def is_sealed(product):
    """Sealed products have no rarity, no card number, and a sealed-product word in the name.
    English sets leave rarity and number blank only on sealed products. Japanese sets also
    leave rarity blank on many modern singles, the number blank on vintage singles, and
    both blank on some promos and energies, so the name check is what separates those."""
    if not product:  # in the price files but not in the current product list: as before
        return True
    rarity = product.get("rarity")
    return ((not rarity or rarity == "None") and not product.get("number")
            and bool(SEALED_WORDS.search(product.get("name") or "")))


def group_index(log_m, groups):
    """Chain-linked median daily log change per group, aligned to log_m's columns."""
    chg = log_m.diff()
    whole = chg.median(axis=1).fillna(0).cumsum()
    idx = pd.DataFrame(index=log_m.index, columns=log_m.columns, dtype=float)
    for g, cols in groups.groupby(groups).groups.items():
        cols = list(cols)
        series = whole if len(cols) < MIN_GROUP else chg[cols].median(axis=1).fillna(0).cumsum()
        for c in cols:
            idx[c] = series
    return idx


def unchanged_days(low):
    """Days the low price has sat at exactly its current value, up to and including t.
    Up to 3 missing snapshot days in a row don't break the run."""
    lf = low.ffill(limit=3)
    runs = (lf != lf.shift()).cumsum()
    days = pd.DataFrame({c: lf[c].groupby(runs[c]).cumcount() + 1 for c in lf.columns},
                        index=lf.index)
    return days.where(low.notna())


def resale(market, lo=HOLD_FROM, hi=HOLD_TO):
    """Median market price over days t+lo..t+hi; NaN if the window runs past the data."""
    fwd = market.shift(-lo).rolling(hi - lo + 1, min_periods=1).median()
    fwd = fwd.shift(-(hi - lo))
    fwd.iloc[max(len(fwd) - hi, 0):] = np.nan
    return fwd


def roi(cost_price, sale_price):
    cost = cost_price * (1 + SALES_TAX) + SHIP_IN
    proceeds = sale_price * (1 - EBAY_FEE) - EBAY_FIXED - SHIP_OUT
    return proceeds / cost - 1


def stats(r):
    r = r.dropna()
    return {"n": int(len(r)),
            "win_rate": float((r > 0).mean()) if len(r) else None,
            "median_roi": float(r.median()) if len(r) else None,
            "mean_roi": float(r.mean()) if len(r) else None}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set-dir", default=str(HERE / "data" / "sv-scarlet-violet-151"))
    ap.add_argument("--out", default=None, help="output folder (default results/<set-slug>[-sealed])")
    ap.add_argument("--sealed-only", action="store_true",
                    help="only sealed products (no rarity, no card number, sealed word in the name)")
    ap.add_argument("--max-stuck-days", type=int, default=None,
                    help="drop card-days whose low price has sat at exactly the same value "
                         "for more than this many days (likely not buyable)")
    args = ap.parse_args()
    suffix = ("-sealed" if args.sealed_only else "") + \
        (f"-unstuck{args.max_stuck_days}" if args.max_stuck_days is not None else "")
    out = Path(args.out or HERE / "results" / (Path(args.set_dir).name + suffix))
    out.mkdir(parents=True, exist_ok=True)

    market, low, products = load(args.set_dir)
    prod = {k: products.get(int(k.split("|")[0]), {}) for k in market.columns}
    sealed = pd.Series({k: is_sealed(p) for k, p in prod.items()})
    # index group: the rarity; products without one are "Unknown" if sealed, or
    # "Unrated single" (only happens in Japanese sets)
    rarity = pd.Series({k: p.get("rarity") or ("Unknown" if sealed[k] else "Unrated single")
                        for k, p in prod.items()})
    if args.sealed_only:
        # Sealed products have no rarity or number. They form one index group
        # of their own either way, so their fair values match the full run.
        keep = sealed.index[sealed]
        market, low, rarity = market[keep], low[keep], rarity[keep]

    log_m = np.log(market)
    index = group_index(log_m, rarity)
    level = (log_m - index).ewm(halflife=HALF_LIFE, ignore_na=False).mean()
    fair = np.exp(level + index).shift(1)                       # as of t-1
    priced = market.notna().rolling(LOOKBACK, min_periods=1).sum().shift(1)
    eligible = (fair >= MIN_FAIR) & (priced >= MIN_PRICED) & low.notna()
    stuck = unchanged_days(low)
    dropped_stuck = 0
    if args.max_stuck_days is not None:
        too_long = eligible & (stuck > args.max_stuck_days)
        dropped_stuck = int(too_long.sum().sum())
        eligible &= ~too_long

    gap = 1 - low / fair
    fwd = resale(market)
    roi_low = roi(low, fwd)
    roi_mkt = roi(market, fwd)
    fwd_long = resale(market, LONG_FROM, LONG_TO)
    roi_long = roi(low, fwd_long)
    still_there = (low.shift(-1) <= low).where(low.shift(-1).notna())

    # long table of eligible card-days
    st = lambda f, name: f.where(eligible).stack().rename(name)
    long = pd.concat([st(gap, "gap"), st(fair, "fair"), st(low, "low"), st(market, "market"),
                      st(fwd, "resale"), st(roi_low, "roi"), st(roi_mkt, "roi_market"),
                      st(fwd_long, "resale_6m"), st(roi_long, "roi_6m"),
                      st(still_there.astype(float), "next_day_low_still_there"),
                      st(stuck, "low_unchanged_days")], axis=1)
    long.index.names = ["day", "key"]
    long = long.reset_index().dropna(subset=["gap"])
    long["bucket"] = pd.cut(long["gap"], BUCKETS, labels=LABELS, right=False)

    # signals: gap >= 30%, one per card per 14 days
    sigs = []
    for key, g in long[long["gap"] >= SIGNAL_GAP].sort_values("day").groupby("key"):
        last = None
        for _, r in g.iterrows():
            if last is None or (r["day"] - last).days >= COOLDOWN:
                sigs.append(r)
                last = r["day"]
    signals = pd.DataFrame(sigs).reset_index(drop=True)
    if len(signals):
        pid = signals["key"].str.split("|").str[0].astype(int)
        signals.insert(2, "name", pid.map(lambda p: products.get(p, {}).get("name")))
        signals.insert(3, "rarity", signals["key"].map(rarity))
        signals.insert(4, "kind", signals["key"].map(lambda k: "sealed" if sealed[k] else "singles"))
        signals["day"] = signals["day"].dt.date

    sig_bucket = (signals["bucket"] if len(signals) else pd.Series(dtype=object)).astype(str)
    by_gap = []
    for label, g in long.groupby("bucket", observed=False):
        s = stats(g["roi"])
        empty = pd.Series(dtype=float)
        sg = stats(signals.loc[sig_bucket == label, "roi"]) if len(signals) else stats(empty)
        sl = stats(signals.loc[sig_bucket == label, "roi_6m"]) if len(signals) else stats(empty)
        by_gap.append({"gap": label, "card_days": int(len(g)), "with_outcome": s["n"],
                       "win_rate": s["win_rate"], "median_roi": s["median_roi"], "mean_roi": s["mean_roi"],
                       "next_day_low_still_there": float(g["next_day_low_still_there"].mean())
                       if g["next_day_low_still_there"].notna().any() else None,
                       "signal_trades": sg["n"], "signal_win_rate": sg["win_rate"],
                       "signal_median_roi": sg["median_roi"],
                       "signal_trades_6m": sl["n"], "signal_win_rate_6m": sl["win_rate"],
                       "signal_median_roi_6m": sl["median_roi"]})
    by_gap = pd.DataFrame(by_gap)

    summary = {
        "set_dir": str(args.set_dir),
        "sealed_only": bool(args.sealed_only),
        "max_stuck_days": args.max_stuck_days,
        "card_days_dropped_as_stuck": dropped_stuck,
        "days": [str(market.index.min().date()), str(market.index.max().date())],
        "n_days": int(len(market)),
        "n_cards": int(market.shape[1]),
        "eligible_card_days": int(len(long)),
        "eligible_cards": int(long["key"].nunique()),
        "share_of_card_days_with_gap_ge_30pct": float((long["gap"] >= SIGNAL_GAP).mean()),
        "signals": {**(stats(signals["roi"]) if len(signals) else {"n": 0}),
                    "signals_total": int(len(signals)),
                    "cards_with_signal": int(signals["key"].nunique()) if len(signals) else 0,
                    "next_day_low_still_there": float(signals["next_day_low_still_there"].mean())
                    if len(signals) else None},
        "signals_6m_exit": stats(signals["roi_6m"]) if len(signals) else {"n": 0},
        "baseline_buy_at_market_every_day": stats(long["roi_market"]),
        "baseline_buy_low_every_day": stats(long["roi"]),
        "baseline_buy_low_every_day_6m_exit": stats(long["roi_6m"]),
        "params": {"half_life": HALF_LIFE, "min_fair": MIN_FAIR, "priced": f"{MIN_PRICED}/{LOOKBACK}",
                   "signal_gap": SIGNAL_GAP, "cooldown_days": COOLDOWN, "sales_tax": SALES_TAX,
                   "ship_in": SHIP_IN, "ebay_fee": EBAY_FEE, "ebay_fixed": EBAY_FIXED,
                   "ship_out": SHIP_OUT, "resale_window": [HOLD_FROM, HOLD_TO],
                   "resale_window_6m": [LONG_FROM, LONG_TO]},
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    by_gap.to_csv(out / "by_gap.csv", index=False, float_format="%.4f")
    signals.to_csv(out / "signals.csv", index=False, float_format="%.4f")

    print(json.dumps(summary, indent=2))
    print(by_gap.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    print(f"wrote {out}/summary.json, by_gap.csv, signals.csv")


if __name__ == "__main__":
    main()
