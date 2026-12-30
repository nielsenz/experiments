"""Study C: 444 Years of Medieval-to-Early-Modern English Prices (1259–1702)
from Thorold Rogers' Historic Dataset (~190,663 real price quotes across 3 volumes!).

Strictly read-only on /Users/znielsen/projects/python/seven-centuries-prices-data/.

Investigates:
  1. The 444-Year Wheat & Daily-Wage Timeline (1259-1702):
     - Tracks annual median Wheat prices (pence/quarter) alongside Craftsman/Laborer daily wages,
       revealing the Great Famine (1315-17), the Black Death (1348-51) "Golden Age of Labor",
       and the 16th-Century New World Silver Price Revolution (~5x inflation!).
  2. Benford's Law vs Medieval Merchant Psychology (all 190,000+ prices):
     - Does medieval pricing obey Benford's first-digit law P(d) = log10(1 + 1/d), and how
       strongly do merchants cluster on exact shillings (price_pence % 12 == 0) & half-shillings?
  3. Rolling Price-Rounding Entropy & Geographic Market Dispersion (1259-1702):
     - Measures how cross-town wheat price dispersion (IQR/median) and shilling-rounding behavior
       shifted across four centuries of English economic history!
"""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
DATA = Path("/Users/znielsen/projects/python/seven-centuries-prices-data")


def load_rogers() -> pd.DataFrame:
    dfs = []
    for fn in ["rogers_vol2_1259-1400.csv", "rogers_vol3_1401-1582.csv", "rogers_vol6_1583-1702.csv"]:
        df = pd.read_csv(
            DATA / fn,
            usecols=["volume", "table", "year", "section", "place", "price_pence", "status", "uncertain"],
            low_memory=False,
        )
        dfs.append(df)
    all_df = pd.concat(dfs, ignore_index=True)
    all_df["year"] = pd.to_numeric(all_df["year"], errors="coerce")
    all_df["price_pence"] = pd.to_numeric(all_df["price_pence"], errors="coerce")
    all_df = all_df[all_df["year"].between(1259, 1702) & (all_df["price_pence"] > 0)].copy()
    all_df["year"] = all_df["year"].astype(int)
    return all_df


def first_digit(vals: np.ndarray) -> np.ndarray:
    # Leading non-zero digit of positive floats
    logs = np.floor(np.log10(vals))
    return np.floor(vals / (10.0 ** logs)).astype(int)


def main():
    print("Loading 444 years of Thorold Rogers English prices (1259-1702)...")
    df = load_rogers()
    print(f"  Loaded {len(df):,} valid positive price records across {df['year'].nunique()} years")

    # 1. Annual Wheat prices (median pence per quarter, filtering extreme unit outliers 12..1800d)
    wheat = df[(df["section"] == "WHEAT") & (df["price_pence"].between(12, 1800))].copy()
    w_yr = wheat.groupby("year").agg(
        n=("price_pence", "size"),
        med_d=("price_pence", "median"),
        q25=("price_pence", lambda s: s.quantile(0.25)),
        q75=("price_pence", lambda s: s.quantile(0.75)),
    ).reset_index()
    w_yr = w_yr[w_yr["n"] >= 3].copy()
    w_yr["iqr_ratio"] = (w_yr["q75"] - w_yr["q25"]) / w_yr["med_d"]
    w_yr["med_10y"] = w_yr["med_d"].rolling(10, center=True, min_periods=4).median()

    # Daily carpenter/mason/laborer wages (from Prices of Labour, filtering reasonable daily wages 1..48 pence)
    lab = df[df["table"].astype(str).str.contains("Labour", case=False, na=False)].copy()
    lab_day = lab[lab["price_pence"].between(1.0, 48.0)].copy()
    l_yr = lab_day.groupby("year").agg(n=("price_pence", "size"), med_wage=("price_pence", "median")).reset_index()
    l_yr = l_yr[l_yr["n"] >= 5].copy()
    l_yr["wage_10y"] = l_yr["med_wage"].rolling(10, center=True, min_periods=4).median()

    # Real purchasing power: days of labor required to buy 1 quarter of wheat!
    rw = w_yr[["year", "med_d"]].merge(l_yr[["year", "med_wage"]], on="year", how="inner")
    rw["days_per_quarter"] = rw["med_d"] / rw["med_wage"]
    rw["days_15y"] = rw["days_per_quarter"].rolling(15, center=True, min_periods=5).median()

    # Era comparisons (Pre-Black Death 1260-1347 vs Golden Age 1380-1490 vs Silver Price Rev 1600-1700)
    def era_stats(y0, y1):
        ws = wheat[wheat["year"].between(y0, y1)]["price_pence"]
        ls = lab_day[lab_day["year"].between(y0, y1)]["price_pence"]
        wm = float(ws.median())
        lm = float(ls.median())
        return {
            "n_wheat": int(len(ws)),
            "median_wheat_pence": round(wm, 1),
            "median_wage_pence": round(lm, 2),
            "days_labor_per_quarter_wheat": round(wm / lm, 1),
        }

    eras = {
        "Pre_Black_Death_1260_1347": era_stats(1260, 1347),
        "Great_Famine_1315_1317": era_stats(1315, 1317),
        "Post_Plague_Golden_Age_1380_1490": era_stats(1380, 1490),
        "Tudor_Price_Revolution_1550_1600": era_stats(1550, 1600),
        "17th_Century_1601_1700": era_stats(1601, 1700),
    }
    print("Era comparison:", json.dumps(eras, indent=2))

    # 2. Benford's Law & Shilling-Rounding Psychology (mod 12 pence = 1 shilling!)
    vals = df["price_pence"].values
    digs = first_digit(vals)
    digs = digs[(digs >= 1) & (digs <= 9)]
    emp_benf = np.array([np.mean(digs == d) for d in range(1, 10)])
    th_benf = np.array([np.log10(1.0 + 1.0 / d) for d in range(1, 10)])
    benf_mad = float(np.mean(np.abs(emp_benf - th_benf)) * 100.0)

    # Remainder modulo 12 pence (for prices >= 12 pence, i.e., >= 1 shilling)
    p12 = df[df["price_pence"] >= 12.0]["price_pence"].values
    rem12 = np.round(p12).astype(int) % 12
    mod12_pct = [round(float(np.mean(rem12 == r) * 100), 2) for r in range(12)]
    exact_shilling_pct = mod12_pct[0]
    half_shilling_pct = mod12_pct[6]
    print(f"Benford MAD = {benf_mad:.2f}pp | Exact shilling (%12==0) = {exact_shilling_pct:.1f}% (uniform=8.3%) | Half-shilling (%12==6) = {half_shilling_pct:.1f}%")

    # Market integration by 50-year bin (cross-town wheat dispersion IQR/median)
    disp_bins = []
    for y0 in range(1260, 1700, 40):
        sub = w_yr[w_yr["year"].between(y0, y0 + 39)]
        if len(sub) >= 5:
            disp_bins.append({"period": f"{y0}-{min(1702, y0+39)}", "med_iqr_ratio": round(float(sub["iqr_ratio"].median() * 100), 1)})

    # 2x2 Master Figure
    fig, axes = plt.subplots(2, 2, figsize=(15.8, 11.0), dpi=160)
    fig.patch.set_facecolor("#0b0e14")
    for ax in axes.flat:
        ax.set_facecolor("#161b22")
        ax.tick_params(colors="#c9d1d9", labelsize=9)
        for sp in ax.spines.values():
            sp.set_color("#30363d")

    # Panel A: 444 Years of English Wheat Prices (log scale so both Famine and Price Revolution shine!)
    ax = axes[0, 0]
    ax.semilogy(w_yr["year"], w_yr["med_d"], color="#58a6ff", lw=1.0, alpha=0.45, label="Annual Median Wheat (pence/qtr)")
    ax.semilogy(w_yr["year"], w_yr["med_10y"], color="#ffa657", lw=2.6, label="10-Year Smoothed Trend")
    events = [
        (1316, 185, "Great Famine\n(1315–17)"),
        (1349, 68, "Black Death\n(1348–50)"),
        (1597, 680, "1590s Dearths &\nSilver Inflation"),
    ]
    for yr, yv, txt in events:
        ax.axvline(yr, color="#ff7b72", ls=":", lw=1.1, alpha=0.75)
        ax.text(yr + 4, yv, txt, color="#f0f6fc", fontsize=8.2, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.25", facecolor="#0b0e14", edgecolor="#ff7b72", alpha=0.82))
    ax.set_xlabel("Year (1259 – 1702)", color="#e6edf3")
    ax.set_ylabel("Wheat Price (pence / quarter, log scale)", color="#e6edf3")
    ax.set_title(f"A. 444 Years of English Wheat Prices (n = {len(wheat):,} Medieval Quotes)", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0b0e14", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.3, loc="lower right")

    # Panel B: Real Cost of Bread — Days of Labor to Buy 1 Quarter of Wheat!
    ax = axes[0, 1]
    ax.plot(rw["year"], rw["days_per_quarter"], color="#d2a8ff", lw=0.9, alpha=0.35, label="Annual Ratio (Wheat / Daily Wage)")
    ax.plot(rw["year"], rw["days_15y"], color="#7ee787", lw=2.8, label="15-Year Trend (Days of Labor / Qtr Wheat)")
    ax.axvspan(1380, 1490, color="#7ee787", alpha=0.12, label="Post-Plague 'Golden Age of Labor'")
    ax.axvspan(1550, 1650, color="#ff7b72", alpha=0.12, label="Tudor/Stuart Real-Wage Squeeze")
    ax.set_xlabel("Year (1259 – 1702)", color="#e6edf3")
    ax.set_ylabel("Days of Labor to Buy 1 Quarter of Wheat (Lower = Richer!)", color="#e6edf3")
    ax.set_title("B. Real Purchasing Power Across 4 Centuries (The Black Death Wage Boom!)", color="#f0f6fc", fontweight="bold")
    ax.set_ylim(0, 75)
    ax.legend(facecolor="#0b0e14", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.0, loc="upper left")

    # Panel C: Benford's Law Test Across 190,663 Medieval Prices
    ax = axes[1, 0]
    ds = np.arange(1, 10)
    w = 0.38
    ax.bar(ds - w / 2, emp_benf * 100, w, color="#58a6ff", label=f"Observed Medieval Prices (n={len(digs):,})")
    ax.plot(ds, th_benf * 100, "o--", color="#ffa657", lw=2.4, ms=7, label=f"Benford's Law log10(1+1/d) (MAD={benf_mad:.2f}pp)")
    ax.set_xticks(ds)
    ax.set_xlabel("Leading Digit of Price (in Pence)", color="#e6edf3")
    ax.set_ylabel("Frequency (%)", color="#e6edf3")
    ax.set_title("C. Benford's Law in the Middle Ages (With a Digit-1 & Digit-2 Shilling Twist!)", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0b0e14", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.3)

    # Panel D: Medieval Shilling-Rounding Psychology (Price mod 12 pence)
    ax = axes[1, 1]
    rems = np.arange(12)
    bar_cols = ["#7ee787" if r == 0 else ("#ffa657" if r == 6 else ("#d2a8ff" if r in (4, 8) else "#484f58")) for r in rems]
    ax.bar(rems, mod12_pct, color=bar_cols, edgecolor="#0b0e14")
    ax.axhline(100 / 12, color="#ff7b72", ls="--", lw=1.4, label="Uniform (8.3% each)")
    ax.annotate(f"Exact Shillings\n({exact_shilling_pct:.1f}%!)", xy=(0, exact_shilling_pct), xytext=(1.3, exact_shilling_pct - 2.5),
                arrowprops=dict(arrowstyle="->", color="#7ee787", lw=1.4), color="#7ee787", fontsize=9, fontweight="bold")
    ax.annotate(f"Half-Shillings (6d)\n({half_shilling_pct:.1f}%!)", xy=(6, half_shilling_pct), xytext=(7.2, half_shilling_pct + 2.5),
                arrowprops=dict(arrowstyle="->", color="#ffa657", lw=1.4), color="#ffa657", fontsize=9, fontweight="bold")
    ax.set_xticks(rems)
    ax.set_xticklabels([f"{r}d" for r in rems], color="#e6edf3")
    ax.set_xlabel("Price Remainder Modulo 12 Pence (1 Shilling = 12d)", color="#e6edf3")
    ax.set_ylabel("Share of All Prices ≥ 1 Shilling (%)", color="#e6edf3")
    ax.set_title("D. Medieval Merchant Psychology: Obsessive Shilling & Half-Shilling Rounding", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0b0e14", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.3, loc="upper right")

    fig.suptitle("444 Years of Medieval England (1259–1702): Inflation, Plague Wages, Benford's Law & Shilling Psychology", color="white", fontsize=13.5, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT / "medieval_prices_dashboard.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    out = {
        "total_valid_records": int(len(df)),
        "wheat_records": int(len(wheat)),
        "labor_records": int(len(lab_day)),
        "eras": eras,
        "benford_mad_pp": round(benf_mad, 2),
        "benford_observed_pct": [round(float(x * 100), 2) for x in emp_benf],
        "mod12_shilling_pct": mod12_pct,
        "wheat_dispersion_by_era": disp_bins,
    }
    (OUT / "results.json").write_text(json.dumps(out, indent=2) + "\n")
    print("Done Study C!")


if __name__ == "__main__":
    main()
