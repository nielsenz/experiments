"""Rising tide check: how much of each signal's return is the discount, and how much is
the product's market price moving after the buy?

    python tide_check.py                                   # English six-set signals
    python tide_check.py results/pooled-jp-unstuck14/signals.csv

For every signal it compares the actual ROI with the ROI the same buy would have made
had the market price stayed where it was on the signal day ("flat"): buy the low, resell
at that day's market price, same costs. The difference is price movement, not the model.
"""
import sys
from pathlib import Path

import pandas as pd

import backtest as bt

HERE = Path(__file__).resolve().parent


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "results/pooled-unstuck14/signals.csv"
    d = pd.read_csv(HERE / path, low_memory=False)
    d = d[d.gap < 0.70].copy()                      # 70%+ under are placeholder listings
    d["flat"] = bt.roi(d.low, d.market)
    d["gap_bucket"] = pd.cut(d.gap, [.30, .40, .50, .70], right=False, labels=["30-40%", "40-50%", "50-70%"])
    rows = []
    for (kind, gap), g in d.groupby(["kind", "gap_bucket"], observed=True):
        a, c = g.dropna(subset=["roi"]), g.dropna(subset=["roi_6m"])
        rows.append({"kind": kind, "gap": gap,
                     "trades": len(a), "flat": a.flat.median(), "actual": a.roi.median(),
                     "market_move": (a.resale / a.market - 1).median(),
                     "trades_6m": len(c), "flat_6m": c.flat.median(), "actual_6m": c.roi_6m.median(),
                     "market_move_6m": (c.resale_6m / c.market - 1).median()})
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda x: f"{x:+.3f}"))


if __name__ == "__main__":
    main()
