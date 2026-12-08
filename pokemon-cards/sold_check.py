"""Re-score backtest signals against real completed sales from PokeInvest.

    python sold_check.py                       # English six-set signals, results/sold-check/
    python sold_check.py --max-calls 50        # spend at most 50 API calls this run
    python sold_check.py --signals results/pooled-jp-unstuck14/signals.csv --since 2026-07-01 \
        --sample 650 --out results/sold-check-jp     # Japanese sets, random sample of products

backtest.py "resells" at TCGplayer's market price. This keeps each signal's buy (the
TCGplayer low on the signal day) and replaces the resale price with the median of the
raw (ungraded) completed sales PokeInvest recorded for that product in the same window:
days 7-30 after the buy, and days 166-194 for the 6-month exit. A window needs at least
MIN_SALES sales; signals without that are reported as not covered, never as losses.

One API call per product (GET /api/sales/<tcgplayer id>?grade=RAW, up to 500 sales,
newest first), cached by pokeinvest.py. Prices by PokeInvest: https://www.pokeinvest.io
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import backtest as bt
import pokeinvest as pi

HERE = Path(__file__).resolve().parent
MIN_SALES = 3
NEAR_DAYS = 30            # sales_at_or_below_low: share of raw sales within this many days of
                          # the signal that went for the buy price or less (needs 5+ sales)
BUCKETS = [(.30, .40, "30-40%"), (.40, .50, "40-50%"), (.50, .70, "50-70%"), (.40, .70, "40-70%"), (.30, .70, "all 30-70%")]


def raw_sales(pid, max_calls):
    """Dated raw sales for one TCGplayer product, or None if PokeInvest doesn't carry it."""
    body = pi.get("sales", pid, cap=max_calls, grade="RAW")
    if body.get("_status") == 404:
        return None
    if str(body.get("tcgplayer_id")) != str(pid):
        raise RuntimeError(f"{pid}: PokeInvest answered with tcgplayer_id {body.get('tcgplayer_id')} ({body.get('name')})")
    rows = [(s["date"], s["price_usd"], s["platform"]) for s in body["sales"]
            if not s.get("outlier") and s.get("grader") is None and s.get("price_usd")]
    df = pd.DataFrame(rows, columns=["date", "price", "platform"])
    df["date"] = pd.to_datetime(df["date"])
    df.attrs.update(name=body.get("name"), set=body.get("set_name"), truncated=body.get("count", 0) >= 500)
    return df


def window(sales, day, lo, hi):
    w = sales[(sales.date >= day + pd.Timedelta(days=lo)) & (sales.date <= day + pd.Timedelta(days=hi))]
    return (len(w), float(w.price.median())) if len(w) >= MIN_SALES else (len(w), np.nan)


def line(label, d, col_tcg, col_sold):
    c = d.dropna(subset=[col_sold, col_tcg])
    if not len(c):
        return {"gap": label, "signals": len(d), "covered": 0}
    return {"gap": label, "signals": len(d), "covered": len(c), "products": c.pid.nunique(),
            "tcg_won": (c[col_tcg] > 0).mean(), "tcg_median": c[col_tcg].median(),
            "sold_won": (c[col_sold] > 0).mean(), "sold_median": c[col_sold].median(),
            "sold_mean": c[col_sold].mean()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--signals", default="results/pooled-unstuck14/signals.csv")
    ap.add_argument("--out", default="results/sold-check")
    ap.add_argument("--max-gap", type=float, default=0.70, help="leave out likely mislistings at or above this gap")
    ap.add_argument("--max-calls", type=int, default=pi.MONTHLY_CAP, help="stop when this month's API calls reach this")
    ap.add_argument("--since", help="only signals on or after this day (PokeInvest's raw sales mostly start mid-2026)")
    ap.add_argument("--sample", type=int, help="score a seeded random sample of this many products, not all of them")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    sig = pd.read_csv(HERE / a.signals, low_memory=False)
    sig = sig[sig.gap < a.max_gap].copy()
    sig["day"] = pd.to_datetime(sig["day"])
    sig["pid"] = sig["key"].str.split("|").str[0]
    sig["printing"] = sig["key"].str.split("|").str[1]
    if a.since:
        sig = sig[sig.day >= a.since].copy()

    # products with the biggest gaps first, so a capped run covers the trades that matter most
    order = sig.groupby("pid").gap.max().sort_values(ascending=False).index
    if a.sample:
        # drawn before any sold price is seen; signals of products outside the sample are dropped
        order = pd.Index(sorted(order)).to_series().sample(min(a.sample, len(order)), random_state=a.seed).index
        sig = sig[sig.pid.isin(order)].copy()
        print(f"sample: {len(order)} products, {len(sig)} signals (seed {a.seed})")
    sales, missing, skipped, truncated = {}, [], [], []
    for pid in order:
        try:
            s = raw_sales(pid, a.max_calls)
        except pi.CapReached as e:
            skipped.append(pid)
            continue
        if s is None:
            missing.append(pid)
        else:
            sales[pid] = s
            if s.attrs["truncated"]:
                truncated.append(pid)
    print(f"products: {len(order)}, with sales data: {len(sales)}, not carried: {len(missing)}, "
          f"not fetched (call cap): {len(skipped)}, hit the 500-sale limit: {len(truncated)}")
    print(f"API calls this month: {pi.calls_this_month()}")

    rows = []
    for r in sig.itertuples():
        s = sales.get(r.pid)
        if s is None:
            rows.append((np.nan,) * 7 + (pd.NaT,))
            continue
        n1, p1 = window(s, r.day, bt.HOLD_FROM, bt.HOLD_TO)
        n6, p6 = window(s, r.day, bt.LONG_FROM, bt.LONG_TO)
        near = s[(s.date - r.day).abs() <= pd.Timedelta(days=NEAR_DAYS)].price
        below = float((near <= r.low).mean()) if len(near) >= 5 else np.nan
        rows.append((n1, p1, bt.roi(r.low, p1), n6, p6, bt.roi(r.low, p6), below, s.date.min()))
    cols = ["sold_n", "sold_price", "roi_sold", "sold_n_6m", "sold_price_6m", "roi_sold_6m",
            "sales_at_or_below_low", "first_sale"]
    sig[cols] = pd.DataFrame(rows, index=sig.index, columns=cols)
    sig["sold_vs_market"] = sig.sold_price / sig.resale

    out = HERE / a.out
    out.mkdir(parents=True, exist_ok=True)
    sig.drop(columns=["bucket"], errors="ignore").to_csv(out / "signals_sold.csv", index=False, float_format="%.4f")

    tables = []
    for exit_name, tcg, sold in [("7-30d", "roi", "roi_sold"), ("6m", "roi_6m", "roi_sold_6m")]:
        for kind in ("all", "singles", "sealed"):
            d = sig if kind == "all" else sig[sig.kind == kind]
            for lo, hi, label in BUCKETS:
                tables.append({"exit": exit_name, "kind": kind,
                               **line(label, d[(d.gap >= lo) & (d.gap < hi)], tcg, sold)})
    t = pd.DataFrame(tables)
    t.to_csv(out / "by_gap_sold.csv", index=False, float_format="%.4f")
    pd.set_option("display.width", 200)
    print(t[t.covered > 0].to_string(index=False, float_format=lambda x: f"{x:.3f}"))

    c = sig.dropna(subset=["roi_sold"])
    print(f"\ncovered signals: {len(c)} of {len(sig)}; signal days {c.day.min():%Y-%m-%d} to {c.day.max():%Y-%m-%d}")
    print(f"sold price / TCGplayer market price in the same window: median {c.sold_vs_market.median():.3f}, "
          f"quartiles {c.sold_vs_market.quantile(.25):.3f}-{c.sold_vs_market.quantile(.75):.3f}")
    print(f"median sales per covered window: {c.sold_n.median():.0f}")
    big = c[c.gap >= .40]
    print(f"40%+ under: median share of nearby raw sales at or below the buy price "
          f"{big.sales_at_or_below_low.median():.1%}; none at or below it in "
          f"{(big.sales_at_or_below_low == 0).sum()} of {big.sales_at_or_below_low.notna().sum()} trades")


if __name__ == "__main__":
    main()
