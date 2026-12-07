"""Pool backtest results across sets: ROI by gap bucket, per set and pooled,
singles vs sealed, for both exits (7-30 days and ~6 months).

    python report.py results/<set>-unstuck14 ...      # one folder per set; writes results/pooled-unstuck14/

Reads the signals.csv and summary.json that backtest.py wrote for each set.
Sealed products: no rarity, no card number, and a sealed word in the name (see
backtest.is_sealed). Two kinds of signal are flagged:

- likely mislisting: 70% or more under fair value (--max-gap). Left out of the table and
  listed in junk_signals.csv; on the English sets these were placeholder prices such as a
  $1 Elite Trainer Box, not buyable bargains.
- possible played copy: a single card with fair value of $150 or more, bought 40% or more
  under fair value (--played-fair). lowPrice covers any condition, and a played copy of an
  expensive card is normally priced this far under Near Mint. Kept in the table, with
  "-unflagged" rows that leave them out.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
KINDS = ("singles", "singles-unflagged", "sealed", "all", "all-unflagged")
BUCKETS = [(.30, .40, "30-40%"), (.40, .50, "40-50%"), (.50, 99, "50%+")]  # 50%+ stops at --max-gap
EXITS = [("roi", "7-30d"), ("roi_6m", "6m")]


def bucket(gap):
    for lo, hi, label in BUCKETS:
        if lo <= gap < hi:
            return label
    return None


def cell(r):
    r = r.dropna()
    return {"trades": len(r),
            "win_rate": (r > 0).mean() if len(r) else None,
            "median_roi": r.median() if len(r) else None,
            "mean_roi": r.mean() if len(r) else None}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="+", help="backtest output folders, one per set")
    ap.add_argument("--out", default=None, help="default results/pooled-<suffix of first folder>")
    ap.add_argument("--max-gap", type=float, default=0.70,
                    help="leave out signals at least this far under fair value (default 0.70)")
    ap.add_argument("--played-fair", type=float, default=150.0,
                    help="flag singles at this fair value or more, 40%%+ under, as possible played copies")
    args = ap.parse_args()

    frames, baselines = [], []
    for d in map(Path, args.dirs):
        summary = json.loads((d / "summary.json").read_text())
        set_name = Path(summary["set_dir"]).name
        f = d / "signals.csv"
        s = pd.read_csv(f) if f.stat().st_size > 2 else pd.DataFrame()
        if len(s):
            s["set"] = set_name
            frames.append(s)
        if not summary.get("eligible_card_days"):
            continue
        baselines.append({"set": set_name, "days": " to ".join(summary["days"]),
                          "eligible_cards": summary["eligible_cards"],
                          "signals": summary["signals"]["signals_total"],
                          **{f"buy_low_every_day_{k}": summary["baseline_buy_low_every_day"].get(k)
                             for k in ("win_rate", "median_roi")},
                          **{f"buy_low_every_day_6m_{k}": summary["baseline_buy_low_every_day_6m_exit"].get(k)
                             for k in ("win_rate", "median_roi")}})
    if not frames:
        raise SystemExit("no signals in any of the folders given")
    sig = pd.concat(frames, ignore_index=True)
    if "kind" not in sig:  # results written before backtest.py recorded kind
        sig["kind"] = sig["rarity"].map(lambda r: "sealed" if r == "Unknown" else "singles")
    sig["kind"] = sig["kind"].fillna(sig["rarity"].map(lambda r: "sealed" if r == "Unknown" else "singles"))
    sig["possible_played_copy"] = ((sig["kind"] == "singles") & (sig["fair"] >= args.played_fair)
                                   & (sig["gap"] >= .40))
    junk = sig[sig["gap"] >= args.max_gap]
    sig = sig[sig["gap"] < args.max_gap].copy()
    sig["gap_bucket"] = sig["gap"].map(bucket)

    rows = []
    for set_name in sorted(sig["set"].unique()) + ["pooled"]:
        part = sig if set_name == "pooled" else sig[sig["set"] == set_name]
        for kind in KINDS:
            k = part if kind.startswith("all") else part[part["kind"] == kind.split("-")[0]]
            if kind.endswith("-unflagged"):
                k = k[~k["possible_played_copy"]]
            for _, _, label in BUCKETS:
                b = k[k["gap_bucket"] == label]
                row = {"set": set_name, "kind": kind, "gap": label}
                for col, name in EXITS:
                    for stat, v in cell(b[col]).items():
                        row[f"{name}_{stat}"] = v
                rows.append(row)
    table = pd.DataFrame(rows)

    drivers = (sig[sig["gap"] >= .40].dropna(subset=["roi"])
               .groupby(["set", "kind", "name", "possible_played_copy"])
               .agg(trades=("roi", "size"), wins=("roi", lambda r: int((r > 0).sum())),
                    median_roi=("roi", "median"), median_roi_6m=("roi_6m", "median"))
               .sort_values("trades", ascending=False).reset_index())

    suffix = Path(args.dirs[0]).name.split("-")[-1] if "-unstuck" in Path(args.dirs[0]).name else "all"
    out = Path(args.out or HERE / "results" / f"pooled-{suffix}")
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "by_set_kind_gap.csv", index=False, float_format="%.4f")
    drivers.to_csv(out / "drivers_40pct_plus.csv", index=False, float_format="%.4f")
    pd.DataFrame(baselines).to_csv(out / "baselines.csv", index=False, float_format="%.4f")
    sig.to_csv(out / "signals.csv", index=False, float_format="%.4f")
    junk.to_csv(out / "junk_signals.csv", index=False, float_format="%.4f")

    pd.set_option("display.width", 200)
    fmt = lambda x: "" if pd.isna(x) else f"{x:.2f}"
    print(pd.DataFrame(baselines).to_string(index=False, float_format=fmt))
    print(table.to_string(index=False, float_format=fmt))
    print(drivers.head(20).to_string(index=False, float_format=fmt))
    print(f"flagged {int(sig['possible_played_copy'].sum())} signals as possible played copies")
    print(f"left out {len(junk)} signals at least {args.max_gap:.0%} under fair value (junk_signals.csv)")
    print(f"wrote {out}/")


if __name__ == "__main__":
    main()
