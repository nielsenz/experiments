"""Checks behind the Japanese out-of-sample section of the README.

    python jp_diagnostics.py      # reads results/pooled-jp-unstuck14/ and data/jp-*/

Writes results/pooled-jp-unstuck14/diagnostics.csv and prints:
- how often marketPrice and lowPrice change from one day to the next, Japanese vs English
  (eligible card-days: fair-value-sized cards priced on 20 of the last 30 days);
- singles split by when TCGplayer listed the set (2010 or before, 2011-2019, 2020+);
- singles split by whether the resale price differs from the market price on the buy day
  by 2% or more ("moved") or not ("frozen").
"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backtest as bt  # noqa: E402

GAPS = [(.30, .40, "30-40%"), (.40, .50, "40-50%"), (.50, .70, "50-70%")]
EN_SETS = ["sv-scarlet-violet-151", "sv-prismatic-evolutions", "sv08-surging-sparks",
           "sv-paldean-fates", "sv03-obsidian-flames", "swsh07-evolving-skies"]


def change_share(set_dir):
    market, low, _ = bt.load(set_dir)
    ok = (market >= bt.MIN_FAIR) & (market.rolling(30, min_periods=1).count() >= bt.MIN_PRICED)
    if not ok.values.any():
        return np.nan, np.nan
    moved = lambda f: ((f.diff().abs() > 1e-9) & f.notna() & f.shift().notna())[ok].stack().mean()
    return moved(market), moved(low)


def rows_for(frame, label):
    out = []
    for lo, hi, gap in GAPS:
        b = frame[(frame["gap"] >= lo) & (frame["gap"] < hi)]
        row = {"group": label, "gap": gap}
        for col, name in (("roi", "7-30d"), ("roi_6m", "6m")):
            r = b[col].dropna()
            row.update({f"{name}_trades": len(r),
                        f"{name}_win_rate": (r > 0).mean() if len(r) else None,
                        f"{name}_median_roi": r.median() if len(r) else None})
        out.append(row)
    return out


def main():
    pooled = HERE / "results" / "pooled-jp-unstuck14"
    sig = pd.read_csv(pooled / "signals.csv")
    singles = sig[sig["kind"] == "singles"].copy()

    jp_sets = sorted(singles["set"].unique())
    rng = np.random.default_rng(0)
    sample = list(rng.choice(jp_sets, size=min(40, len(jp_sets)), replace=False))
    jp = [change_share(HERE / "data" / s) for s in sample]
    en = [change_share(HERE / "data" / s) for s in EN_SETS]
    print(f"marketPrice changes on {np.nanmedian([m for m, _ in jp]):.1%} of eligible card-days "
          f"in Japanese sets ({len(sample)} sampled) vs {np.nanmedian([m for m, _ in en]):.1%} in English")
    print(f"lowPrice changes on {np.nanmedian([l for _, l in jp]):.1%} (Japanese) vs "
          f"{np.nanmedian([l for _, l in en]):.1%} (English)")

    listed = {}
    # set listing years come from the groups list that fetch_tcgcsv.py --all-groups saves
    groups_file = HERE / "data" / "jp-groups.json"
    if groups_file.exists():
        for g in json.loads(groups_file.read_text()):
            slug = "jp-" + re.sub(r"[^a-z0-9]+", "-", g["name"].lower()).strip("-")
            listed[slug] = int(g["publishedOn"][:4])
    rows = []
    if listed:
        singles["listed"] = pd.cut(singles["set"].map(listed), [0, 2010, 2019, 2100],
                                   labels=["listed 2010 or before", "listed 2011-2019", "listed 2020+"])
        for era, e in singles.groupby("listed", observed=True):
            rows += rows_for(e, str(era))
    singles["moved"] = (singles["resale"] / singles["market"] - 1).abs() >= .02
    rows += rows_for(singles[~singles["moved"]], "resale = buy-day market (frozen)")
    rows += rows_for(singles[singles["moved"]], "resale differs 2%+ (moved)")
    table = pd.DataFrame(rows)
    table.to_csv(pooled / "diagnostics.csv", index=False, float_format="%.4f")
    frozen = (~singles.loc[(singles["gap"] >= .4) & singles["roi"].notna(), "moved"]).mean()
    print(f"{frozen:.0%} of Japanese singles signals 40-70% under resell at the buy-day market price (within 2%)")
    print(table.to_string(index=False, float_format=lambda x: f"{x:.2f}"))


if __name__ == "__main__":
    main()
