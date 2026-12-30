"""Lab 4 Extension: 2D Spatial Zero-Determinant Ecosystem + Animated Nowak-May Kaleidoscope GIF.

Combines Press-Dyson Zero-Determinant strategies (Lab 4A) with 2D spatial geometry (Lab 4C):
  1. spatial_zd_ecosystem.png:
     Places 5 strategies (All-D, TFT, Pavlov, ZD-Extortion chi=3, Generous-ZD chi=2) on a
     90x90 2D spatial grid with noisy (1%) IPD payoffs and stochastic Fermi local imitation.
     Answers: Can ZD-Extortion survive in 2D space by preying on spatial borders, or do
     territorial clusters of Generous-ZD & Pavlov starve extortioners out?
  2. nowak_may_kaleidoscope.gif:
     Smooth 65-frame animated GIF of the classic 99x99 Nowak-May (1992) spatial kaleidoscope
     blooming from ONE single defector in the center of a cooperative ocean (b = 1.85)!
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from PIL import Image

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT))
from simulate import ipd_expected_payoffs, make_zd_extortion, make_zd_generous


def run_spatial_zd_ecosystem() -> dict:
    print("1. Running 2D spatial 5-strategy ZD ecosystem (90x90 grid, 120 generations)...")
    names = ["All-D", "TFT", "Pavlov (WSLS)", "ZD-Extortion (χ=3)", "Generous-ZD (χ=2)"]
    strats = [
        np.array([0.0, 0.0, 0.0, 0.0]),
        np.array([1.0, 0.0, 1.0, 0.0]),
        np.array([1.0, 0.0, 0.0, 1.0]),
        make_zd_extortion(chi=3.0),
        make_zd_generous(chi=2.0),
    ]
    K = len(names)
    # Precompute exact noisy (1% tremor) 5x5 pairwise payoff matrix
    M = np.zeros((K, K), dtype=np.float64)
    for i in range(K):
        for j in range(K):
            M[i, j], _ = ipd_expected_payoffs(strats[i], strats[j], eps=0.01)

    N = 90
    rng = np.random.default_rng(2026)
    # Start with hostile 40% All-D and 15% each of the other 4 strategies
    probs = [0.40, 0.15, 0.15, 0.15, 0.15]
    grid = rng.choice(K, size=(N, N), p=probs).astype(np.int32)

    offsets = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    snap_steps = [0, 8, 20, 45, 90]
    snaps = {0: grid.copy()}
    shares = np.zeros((121, K))
    for k in range(K):
        shares[0, k] = np.mean(grid == k)

    # Synchronous Fermi imitation (beta = 2.0): each cell compares payoff with one random Moore neighbor
    beta = 2.0
    for t in range(1, 121):
        # Sum pairwise IPD payoffs against all 8 Moore neighbors
        pay = np.zeros((N, N), dtype=np.float64)
        for dy, dx in offsets:
            nb = np.roll(np.roll(grid, dy, axis=0), dx, axis=1)
            pay += M[grid, nb]

        # Each cell picks a random neighbor direction (0..7) and copies via Fermi rule
        dirs = rng.integers(0, 8, size=(N, N))
        nb_strat = np.empty_like(grid)
        nb_pay = np.empty_like(pay)
        for d_idx, (dy, dx) in enumerate(offsets):
            mask = dirs == d_idx
            if np.any(mask):
                nb_strat[mask] = np.roll(np.roll(grid, dy, axis=0), dx, axis=1)[mask]
                nb_pay[mask] = np.roll(np.roll(pay, dy, axis=0), dx, axis=1)[mask]

        # Average payoff difference per neighbor
        diff = (nb_pay - pay) / 8.0
        p_copy = 1.0 / (1.0 + np.exp(-beta * diff))
        adopt = rng.random((N, N)) < p_copy
        grid = np.where(adopt, nb_strat, grid)

        if t in snap_steps:
            snaps[t] = grid.copy()
        for k in range(K):
            shares[t, k] = np.mean(grid == k)

    # Plot 5-frame spatial filmstrip + trajectory curve below
    colors = ["#ef4444", "#3b82f6", "#a855f7", "#f59e0b", "#22c55e"]  # All-D red, TFT blue, Pavlov purple, Extortion gold, Generous green
    cmap = ListedColormap(colors)

    fig = plt.figure(figsize=(15.5, 7.6), dpi=160)
    fig.patch.set_facecolor("#0f1117")
    gs = fig.add_gridspec(2, 5, height_ratios=[1.15, 1.0], hspace=0.34, wspace=0.14)

    for i, t in enumerate(snap_steps):
        ax = fig.add_subplot(gs[0, i])
        ax.imshow(snaps[t], cmap=cmap, interpolation="nearest", vmin=0, vmax=K - 1)
        ax.set_title(f"Gen t = {t}", color="#f0f6fc", fontsize=10.5, fontweight="bold")
        ax.axis("off")

    ax_bot = fig.add_subplot(gs[1, :])
    ax_bot.set_facecolor("#161b22")
    t_ax = np.arange(121)
    for k, (nm, col) in enumerate(zip(names, colors)):
        ax_bot.plot(t_ax, shares[:, k] * 100, color=col, lw=2.5, label=f"{nm} (end={shares[-1, k]*100:.1f}%)")
    ax_bot.set_xlabel("Generation (90×90 Spatial Grid, 1% Noise, Fermi Imitation)", color="#e6edf3", fontsize=10)
    ax_bot.set_ylabel("Territory Share (%)", color="#e6edf3", fontsize=10)
    ax_bot.set_title("Spatial Competition: Generous-ZD & Pavlov Form Cooperative Fortresses While Extortion Starves", color="#f0f6fc", fontweight="bold", fontsize=11)
    ax_bot.tick_params(colors="#c9d1d9")
    for sp in ax_bot.spines.values():
        sp.set_color("#30363d")
    ax_bot.legend(facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=9, ncol=5, loc="upper center")

    fig.suptitle("2D Spatial Zero-Determinant Ecosystem: Territory Wars Between Extortion, Generosity, and Reciprocity", color="white", fontsize=13.5, fontweight="bold", y=0.985)
    fig.savefig(OUT / "spatial_zd_ecosystem.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    out = {
        "final_shares_pct": {names[k]: round(float(shares[-1, k] * 100), 2) for k in range(K)},
        "peak_extortion_pct": round(float(shares[:, 3].max() * 100), 2),
        "peak_all_d_pct": round(float(shares[:, 0].max() * 100), 2),
    }
    print("   Spatial ZD final territory shares:", out)
    return out


def build_kaleidoscope_gif() -> None:
    print("2. Rendering nowak_may_kaleidoscope.gif (99x99, 65 frames from 1 central defector)...")
    N = 99
    b = 1.85
    grid = np.ones((N, N), dtype=np.int8)
    grid[N // 2, N // 2] = 0
    prev = grid.copy()
    offsets = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 0), (0, 1), (1, -1), (1, 0), (1, 1)]
    # RGB palette: 0=D->D crimson, 1=C->C deep blue, 2=D->C emerald, 3=C->D gold
    pal = np.array([[214, 40, 40], [29, 78, 216], [34, 197, 94], [250, 204, 21]], dtype=np.uint8)

    frames = []
    for t in range(65):
        code = np.zeros((N, N), dtype=np.int8)
        code[(prev == 0) & (grid == 0)] = 0
        code[(prev == 1) & (grid == 1)] = 1
        code[(prev == 0) & (grid == 1)] = 2
        code[(prev == 1) & (grid == 0)] = 3
        rgb = pal[code]
        img = Image.fromarray(rgb, mode="RGB").resize((N * 4, N * 4), Image.Resampling.NEAREST)
        frames.append(img)

        c_cnt = np.zeros((N, N), dtype=np.float64)
        for dy, dx in offsets:
            c_cnt += np.roll(np.roll(grid, dy, axis=0), dx, axis=1)
        payoff = np.where(grid == 1, c_cnt * 1.0, c_cnt * b)
        best_p = payoff.copy()
        best_s = grid.copy()
        for dy, dx in offsets:
            if dy == 0 and dx == 0:
                continue
            np_pay = np.roll(np.roll(payoff, dy, axis=0), dx, axis=1)
            np_s = np.roll(np.roll(grid, dy, axis=0), dx, axis=1)
            better = np_pay > best_p
            best_p = np.where(better, np_pay, best_p)
            best_s = np.where(better, np_s, best_s)
        prev = grid
        grid = best_s

    frames.extend([frames[-1]] * 6)
    frames[0].save(OUT / "nowak_may_kaleidoscope.gif", save_all=True, append_images=frames[1:], duration=110, loop=0, optimize=True)
    print("   Saved nowak_may_kaleidoscope.gif")


if __name__ == "__main__":
    eco = run_spatial_zd_ecosystem()
    build_kaleidoscope_gif()
    res_path = OUT / "results.json"
    res = json.loads(res_path.read_text()) if res_path.exists() else {}
    res["spatial_zd_ecosystem"] = eco
    res_path.write_text(json.dumps(res, indent=2) + "\n")
    print("Done Lab 4 Extension!")
