"""Study A: The Rosetta Compass — Putting Minoan Linear A, Indus Valley Script,
Real Sperm Whale Click Rhythms, English Prose, and Synthetic Controls onto ONE
Unified Information-Theoretic Coordinate System!

Reads strictly read-only from:
  - /Users/znielsen/projects/python/linguistics/linear-a/phase-1/data/raw/processed_signs_no_linebreaks.csv
  - /Users/znielsen/projects/python/linguistics/indus-valley/data/processed/sequences.txt
  - ../02_sperm_whale_acoustics/extracted_whale_sequences.json
  - Built-in English prose (characters AND words) + Accounting inventory control

Key methodological safeguard:
  Raw bigram entropy H2 depends heavily on vocabulary size V and sample length N!
  So for EVERY corpus we compare its observed conditional entropy H(next | prev) AND
  its positional rigidity directly against 150 EXACT WITHIN-INSCRIPTION RANDOM SHUFFLES
  of the exact same tokens — producing a sample-size-fair Z-score and % excess predictability!
"""
from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parent
LINEAR_A_CSV = Path("/Users/znielsen/projects/python/linguistics/linear-a/phase-1/data/raw/processed_signs_no_linebreaks.csv")
INDUS_TXT = Path("/Users/znielsen/projects/python/linguistics/indus-valley/data/processed/sequences.txt")
WHALE_JSON = OUT.parent / "02_sperm_whale_acoustics/extracted_whale_sequences.json"
ACCOUNTING_CSV = Path("/Users/znielsen/projects/python/linguistics/linear-a/phase-2/data/control_datasets/administrative_accounting_corpus.csv")

# English prose reference split into sentence-like utterances (matching inscription scale)
ENGLISH_TEXT = """
it is a capital mistake to theorize before one has data
insensibly one begins to twist facts to suit theories instead of theories to suit facts
you see but you do not observe the distinction is clear
for example you have frequently seen the steps which lead up from the hall to this room
when you have eliminated the impossible whatever remains however improbable must be the truth
there is nothing more deceptive than an obvious fact
the world is full of obvious things which nobody by any chance ever observes
in solving a problem of this sort the grand thing is to be able to reason backward
most people if you describe a train of events to them will tell you what the result would be
the mathematical theory of communication begins with reproducing a message selected at another point
frequently the messages have meaning correlated according to some system with physical entities
as we examine longer sequences of symbols in natural language the statistical structure becomes constraining
letters do not occur with equal probability nor do they follow one another independently
the letter e appears far more often than z or q and after q the letter u follows almost always
this redundancy is not waste it is what allows human readers to understand speech in a noisy room
and what allows a statistical cryptanalyst to unlock an encrypted text without a dictionary
nature uses only the longest threads to weave her patterns so each small piece reveals the whole
from the motion of planets and pendulums to the vibrations of musical strings and metal plates
the same simple mathematical laws echo across scales and disciplines whenever we look closely
whenever we measure with patience and honesty we discover hidden order beneath apparent chaos
and sometimes hidden chaos beneath apparent order what seems impossible becomes transparent
ancient scribes pressing wet clay tablets on crete and stone seals along the indus river
left behind compact sequences of signs whose statistical rhythms still whisper across four thousand years
meanwhile deep beneath the atlantic ocean sperm whales exchange rapid rhythmic click codas
whose intervals cluster into distinct temporal beats that persist from one click to the next
by placing ancient scripts whale vocalizations and human language under one mathematical lens
we can measure how much structure order and directional predictability each communication system carries
""".strip().splitlines()


def load_linear_a() -> list[list[str]]:
    by_id = defaultdict(list)
    with open(LINEAR_A_CSV, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sign = row["sign"].strip()
            if sign:
                by_id[row["inscription_id"]].append((int(row["position"]), sign))
    seqs = []
    for _, items in by_id.items():
        items.sort(key=lambda x: x[0])
        s = [x[1] for x in items]
        if len(s) >= 2:
            seqs.append(s)
    return seqs


def load_indus() -> list[list[str]]:
    seqs = []
    for line in INDUS_TXT.read_text(encoding="utf-8").splitlines():
        toks = line.strip().split()
        if len(toks) >= 2:
            seqs.append(toks)
    return seqs


def load_whales() -> list[list[str]]:
    d = json.loads(WHALE_JSON.read_text())
    return [s for s in d["sequences"] if len(s) >= 2]


def load_accounting_control() -> list[list[str]]:
    if not ACCOUNTING_CSV.exists():
        return []
    by_id = defaultdict(list)
    with open(ACCOUNTING_CSV, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        id_col = cols[0]
        sign_col = "sign" if "sign" in cols else cols[1]
        for row in reader:
            val = row[sign_col].strip()
            if val:
                by_id[row[id_col]].append(val)
    return [s for s in by_id.values() if len(s) >= 2][:600]


def shannon_entropy(counts: Counter) -> float:
    tot = sum(counts.values())
    if tot == 0:
        return 0.0
    p = np.array(list(counts.values()), dtype=np.float64) / tot
    return float(-np.sum(p * np.log2(p)))


def conditional_bigram_entropy(seqs: list[list[str]], reverse: bool = False) -> tuple[float, float]:
    """Return (H1, H2 = H(next | prev)) computed strictly within utterance boundaries."""
    uni = Counter()
    bi = Counter()
    prev_c = Counter()
    for s in seqs:
        t = s[::-1] if reverse else s
        uni.update(t)
        for a, b in zip(t[:-1], t[1:]):
            bi[(a, b)] += 1
            prev_c[a] += 1
    H1 = shannon_entropy(uni)
    # H(Y | X) = H(X, Y) - H(X)
    H_xy = shannon_entropy(bi)
    H_x = shannon_entropy(prev_c)
    H2 = max(0.0, H_xy - H_x)
    return H1, H2


def positional_boundary_score(seqs: list[list[str]]) -> tuple[float, float]:
    """Measure how strongly signs specialize into Start vs Middle vs End positions:
    Returns (H_start / H_all, H_end / H_all) — lower means sharper opening/closing markers!
    """
    starts = Counter(s[0] for s in seqs)
    ends = Counter(s[-1] for s in seqs)
    all_c = Counter(tok for s in seqs for tok in s)
    h_all = shannon_entropy(all_c)
    if h_all <= 0:
        return 1.0, 1.0
    return shannon_entropy(starts) / h_all, shannon_entropy(ends) / h_all


def zipf_slope(seqs: list[list[str]]) -> tuple[float, np.ndarray, np.ndarray]:
    c = Counter(tok for s in seqs for tok in s)
    freqs = np.array(sorted(c.values(), reverse=True), dtype=np.float64)
    ranks = np.arange(1, len(freqs) + 1, dtype=np.float64)
    # Fit log-log slope over ranks 1..min(60, V)
    k = min(60, len(freqs))
    if k < 4:
        return 0.0, ranks, freqs
    slope = float(np.polyfit(np.log10(ranks[:k]), np.log10(freqs[:k]), 1)[0])
    return slope, ranks, freqs


def analyze_corpus(name: str, seqs: list[list[str]], rng: np.random.Generator, n_shuf: int = 120) -> dict:
    n_seqs = len(seqs)
    n_toks = sum(len(s) for s in seqs)
    vocab = len(set(tok for s in seqs for tok in s))
    mean_len = n_toks / max(1, n_seqs)

    H1, H2_fwd = conditional_bigram_entropy(seqs, reverse=False)
    _, H2_rev = conditional_bigram_entropy(seqs, reverse=True)
    red_fwd = (H1 - H2_fwd) / H1 if H1 > 0 else 0.0

    # Exact within-inscription shuffled null (destroys sequential order while keeping exact N, V, and lengths!)
    shuf_h2 = np.empty(n_shuf)
    shuf_start = np.empty(n_shuf)
    shuf_end = np.empty(n_shuf)
    for i in range(n_shuf):
        s_shuf = [list(rng.permutation(s)) for s in seqs]
        _, shuf_h2[i] = conditional_bigram_entropy(s_shuf, reverse=False)
        shuf_start[i], shuf_end[i] = positional_boundary_score(s_shuf)

    # Excess sequential predictability BEYOND shuffled null (bits & % of H1 & Z-score)
    shuf_mean = float(shuf_h2.mean())
    shuf_std = float(shuf_h2.std(ddof=1)) + 1e-9
    excess_bits = shuf_mean - H2_fwd
    excess_pct_of_h1 = (excess_bits / H1 * 100.0) if H1 > 0 else 0.0
    order_z = excess_bits / shuf_std

    start_ratio, end_ratio = positional_boundary_score(seqs)
    start_rigidity_z = float((shuf_start.mean() - start_ratio) / (shuf_start.std(ddof=1) + 1e-9))
    end_rigidity_z = float((shuf_end.mean() - end_ratio) / (shuf_end.std(ddof=1) + 1e-9))

    # Directional asymmetry: positive means forward (left->right) is MORE predictable than backward
    dir_asym_bits = H2_rev - H2_fwd
    z_slope, ranks, freqs = zipf_slope(seqs)

    # Top boundary signs
    top_start = Counter(s[0] for s in seqs).most_common(3)
    top_end = Counter(s[-1] for s in seqs).most_common(3)

    return {
        "name": name,
        "n_utterances": n_seqs,
        "n_tokens": n_toks,
        "vocab": vocab,
        "mean_len": round(mean_len, 2),
        "H1_bits": round(H1, 3),
        "H2_fwd_bits": round(H2_fwd, 3),
        "H2_rev_bits": round(H2_rev, 3),
        "H2_shuffled_null_bits": round(shuf_mean, 3),
        "excess_order_bits": round(excess_bits, 3),
        "excess_order_pct_H1": round(excess_pct_of_h1, 2),
        "order_z_score": round(order_z, 1),
        "dir_asym_bits": round(dir_asym_bits, 4),
        "start_rigidity_z": round(start_rigidity_z, 1),
        "end_rigidity_z": round(end_rigidity_z, 1),
        "zipf_slope": round(z_slope, 3),
        "top_start": top_start,
        "top_end": top_end,
        "_ranks": ranks,
        "_freqs": freqs,
    }


def main():
    rng = np.random.default_rng(20261229)
    lin_a = load_linear_a()
    indus = load_indus()
    whales = load_whales()
    acct = load_accounting_control()
    eng_chars = [list(re.sub(r"\s+", " ", ln.strip())) for ln in ENGLISH_TEXT]
    # Also create a 100% pure random shuffled copy of Linear A as our null floor!
    lin_a_null = [list(rng.permutation(s)) for s in lin_a]

    corpora = [
        ("English (Chars)", eng_chars),
        ("Minoan Linear A", lin_a),
        ("Indus Valley Script", indus),
        ("Sperm Whale Codas", whales),
        ("Admin Accounting Control", acct),
        ("Shuffled Null (Linear A)", lin_a_null),
    ]
    corpora = [(n, s) for n, s in corpora if len(s) >= 5]

    results = []
    print("=== THE ROSETTA COMPASS: COMPARATIVE INFORMATION-THEORY AUDIT ===")
    for nm, seqs in corpora:
        r = analyze_corpus(nm, seqs, rng, n_shuf=120)
        results.append(r)
        print(
            f"  {nm:25s} | N={r['n_tokens']:5d} V={r['vocab']:3d} len={r['mean_len']:4.1f} | "
            f"H1={r['H1_bits']:.2f} H2={r['H2_fwd_bits']:.2f} (null={r['H2_shuffled_null_bits']:.2f}) | "
            f"Order={r['excess_order_pct_H1']:+5.1f}% (z={r['order_z_score']:+5.1f}) | "
            f"StartZ={r['start_rigidity_z']:+4.1f} EndZ={r['end_rigidity_z']:+4.1f} | Zipf={r['zipf_slope']:+.2f}"
        )

    # 2x2 Master Figure: The Rosetta Compass
    fig, axes = plt.subplots(2, 2, figsize=(15.8, 11.2), dpi=160)
    fig.patch.set_facecolor("#0b0e14")
    palette = {
        "English (Chars)": "#7ee787",
        "Minoan Linear A": "#58a6ff",
        "Indus Valley Script": "#ffa657",
        "Sperm Whale Codas": "#d2a8ff",
        "Admin Accounting Control": "#f0c808",
        "Shuffled Null (Linear A)": "#ff7b72",
    }
    for ax in axes.flat:
        ax.set_facecolor("#161b22")
        ax.tick_params(colors="#c9d1d9", labelsize=9)
        for sp in ax.spines.values():
            sp.set_color("#30363d")

    # Panel A: The Rosetta Compass Scatter (symlog y-axis so Linear A, Indus, Whales, English, and Accounting ALL spread cleanly!)
    ax = axes[0, 0]
    ax.set_yscale("symlog", linthresh=4.0)
    offsets_map = {
        "English (Chars)": (-95, 14),
        "Minoan Linear A": (10, -24),
        "Indus Valley Script": (-45, 14),
        "Sperm Whale Codas": (10, -18),
        "Admin Accounting Control": (-155, -20),
        "Shuffled Null (Linear A)": (10, 12),
    }
    for r in results:
        col = palette.get(r["name"], "#e6edf3")
        pos_rig = max(r["start_rigidity_z"], r["end_rigidity_z"])
        ax.scatter([r["excess_order_pct_H1"]], [pos_rig], s=190, color=col, edgecolors="white", lw=1.3, zorder=5)
        ox, oy = offsets_map.get(r["name"], (8, 8))
        ax.annotate(
            f"{r['name']}\n(Order {r['excess_order_pct_H1']:+.1f}%, z={r['order_z_score']:+.0f})",
            (r["excess_order_pct_H1"], pos_rig),
            textcoords="offset points",
            xytext=(ox, oy),
            color=col,
            fontsize=8.3,
            fontweight="bold",
            arrowprops=dict(arrowstyle="-", color=col, lw=0.9, alpha=0.65),
        )
    ax.axvline(0, color="#8b949e", ls=":", lw=1.1)
    ax.axhline(0, color="#8b949e", ls=":", lw=1.1)
    ax.set_xlim(-2.5, 36)
    ax.set_ylim(-2.5, 220)
    ax.set_xlabel("Excess Sequential Structure Beyond Shuffled Null (% of H₁)", color="#e6edf3", fontsize=9.8)
    ax.set_ylabel("Boundary Rigidity Z-Score (symlog scale)", color="#e6edf3", fontsize=9.8)
    ax.set_title("A. The Rosetta Compass: Sequential Syntax vs Opening/Closing Rigidity", color="#f0f6fc", fontweight="bold")

    # Panel B: Zipf's Law Normalized Rank-Frequency Curves
    ax = axes[0, 1]
    for r in results:
        if "Null" in r["name"]:
            continue
        col = palette.get(r["name"], "#e6edf3")
        fr = r["_freqs"] / r["_freqs"][0]
        ax.loglog(r["_ranks"], fr, "o-", color=col, ms=3.5, lw=2.0, alpha=0.9, label=f"{r['name']} (slope={r['zipf_slope']:.2f}, V={r['vocab']})")
    rr = np.geomspace(1, 200, 100)
    ax.loglog(rr, 1.0 / rr, ":", color="#8b949e", lw=1.5, label="Ideal Zipf (1/rank, slope=−1.0)")
    ax.set_xlabel("Symbol Rank (log scale)", color="#e6edf3")
    ax.set_ylabel("Relative Frequency (f / f_max, log scale)", color="#e6edf3")
    ax.set_title("B. Zipf's Power Law Across Millennia & Species", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0b0e14", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.0, loc="lower left")

    # Panel C: Real vs Shuffled Null Bigram Predictability Bar Chart
    ax = axes[1, 0]
    names_short = [r["name"].replace(" Control", "").replace(" (Linear A)", "") for r in results]
    vals = [r["excess_order_pct_H1"] for r in results]
    cols = [palette.get(r["name"], "#58a6ff") for r in results]
    y_pos = np.arange(len(results))
    ax.barh(y_pos, vals, color=cols, height=0.58)
    ax.axvline(0, color="#e6edf3", lw=1.0)
    for i, (v, r) in enumerate(zip(vals, results)):
        ax.text(v + (0.3 if v >= 0 else -0.3), i, f"{v:+.1f}% (z={r['order_z_score']:+.1f})", va="center", ha="left" if v >= 0 else "right", color="#f0f6fc", fontsize=8.7, fontweight="bold")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(names_short, color="#e6edf3", fontsize=9.2)
    ax.set_xlabel("Excess Bigram Predictability Over Exact Shuffled Null (% of H₁)", color="#e6edf3")
    ax.set_title("C. How Strongly Does Each Symbol Predict the Next? (Sample-Size Fair)", color="#f0f6fc", fontweight="bold")
    ax.set_xlim(min(-2, min(vals) - 2), max(vals) + 6)

    # Panel D: Start vs End Boundary Rigidity (Opening vs Closing Lock-In!)
    ax = axes[1, 1]
    x = np.arange(len(results))
    w = 0.36
    sz = [r["start_rigidity_z"] for r in results]
    ez = [r["end_rigidity_z"] for r in results]
    ax.bar(x - w / 2, sz, w, color="#58a6ff", label="Start-of-Inscription Rigidity (Z vs shuffle)")
    ax.bar(x + w / 2, ez, w, color="#ffa657", label="End-of-Inscription Rigidity (Z vs shuffle)")
    ax.axhline(2.0, color="#7ee787", ls="--", lw=1.1, label="z = +2.0 significance bar")
    ax.set_xticks(x)
    ax.set_xticklabels([n.replace(" ", "\n") for n in names_short], color="#e6edf3", fontsize=8.2)
    ax.set_ylabel("Boundary Rigidity Z-Score (higher = fixed markers)", color="#e6edf3")
    ax.set_title("D. Opening vs Closing Lock-In (Why Indus Seals End With Specific Signs!)", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0b0e14", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.2, loc="upper right")

    fig.suptitle("The Rosetta Compass: Minoan Linear A vs Indus Valley Script vs Sperm Whale Codas vs English", color="white", fontsize=14, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT / "rosetta_compass.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    clean_res = [{k: v for k, v in r.items() if not k.startswith("_")} for r in results]
    (OUT / "results.json").write_text(json.dumps(clean_res, indent=2) + "\n")
    print("Done Study A!")


if __name__ == "__main__":
    main()
