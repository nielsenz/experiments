"""Lab 1: Quantitative Phase Space, Topological Order Parameters, and Mitosis Atlas
of the 2D Gray-Scott Reaction-Diffusion System.

Equations:
    du/dt = D_u * laplacian(u) - u * v^2 + F * (1 - u)
    dv/dt = D_v * laplacian(v) + u * v^2 - (F + k) * v
    with standard Pearson parameters D_u = 0.16, D_v = 0.08 (grid dx = 1, dt = 1).

Explores:
  1. Dense 10x10 phase-space scan across F in [0.014, 0.078], k in [0.044, 0.068],
     measuring four quantitative order parameters per (F, k):
       - Spatial Shannon entropy H(v)
       - Temporal activity (mean |dv| over last 400 steps: static vs dynamic/chaotic)
       - Dominant spatial wavelength via 2D radial FFT
       - Euler characteristic chi = #components(v>0.25) - #holes(v<=0.25)
         (distinguishes positive-chi discrete spots/mitosis, near-zero stripes/labyrinths,
          and negative-chi inverted holes/foam!)
  2. High-res (160x160) showcase of 9 canonical regimes (Pearson alpha..mu) plus
     a time-lapse of self-replicating mitosis spots (F=0.030, k=0.062) and
     pulsating/chaotic solitons (F=0.026, k=0.052).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib.pyplot as plt
import numpy as np
from scipy import ndimage

OUT = Path(__file__).resolve().parent
D_U = 0.16
D_V = 0.08


def laplacian(Z: np.ndarray) -> np.ndarray:
    """9-point isotropic periodic Laplacian (more rotationally symmetric than 5-point)."""
    return (
        0.05 * (np.roll(np.roll(Z, 1, 0), 1, 1) + np.roll(np.roll(Z, 1, 0), -1, 1)
                + np.roll(np.roll(Z, -1, 0), 1, 1) + np.roll(np.roll(Z, -1, 0), -1, 1))
        + 0.20 * (np.roll(Z, 1, 0) + np.roll(Z, -1, 0) + np.roll(Z, 1, 1) + np.roll(Z, -1, 1))
        - Z
    ) * 4.0  # scaled so standard 5-point diffusion rate matches D_u=0.16, D_v=0.08


def init_grid(N: int, seed: int = 42, mode: str = "multi") -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    U = np.ones((N, N), dtype=np.float64)
    V = np.zeros((N, N), dtype=np.float64)
    if mode == "center":
        r = max(3, N // 18)
        c = N // 2
        U[c - r : c + r, c - r : c + r] = 0.50
        V[c - r : c + r, c - r : c + r] = 0.25
        U += rng.uniform(-0.02, 0.02, (N, N))
        V += rng.uniform(0.0, 0.02, (N, N))
    else:
        # 5 small seeded patches so both spreading waves and localized mitosis ignite reliably
        centers = [(N // 2, N // 2), (N // 4, N // 4), (3 * N // 4, N // 4), (N // 4, 3 * N // 4), (3 * N // 4, 3 * N // 4)]
        r = max(2, N // 24)
        for cy, cx in centers:
            U[cy - r : cy + r, cx - r : cx + r] = 0.50
            V[cy - r : cy + r, cx - r : cx + r] = 0.25
        U += rng.uniform(-0.015, 0.015, (N, N))
        V += rng.uniform(0.0, 0.015, (N, N))
    return np.clip(U, 0, 1), np.clip(V, 0, 1)


def simulate_gs(F: float, k: float, N: int = 80, steps: int = 5000, seed: int = 42, mode: str = "multi", snapshots: list[int] | None = None):
    U, V = init_grid(N, seed=seed, mode=mode)
    saved = {}
    v_prev = None
    activity_acc = 0.0
    activity_n = 0
    for t in range(1, steps + 1):
        uvv = U * V * V
        U += D_U * laplacian(U) - uvv + F * (1.0 - U)
        V += D_V * laplacian(V) + uvv - (F + k) * V
        np.clip(U, 0.0, 1.0, out=U)
        np.clip(V, 0.0, 1.0, out=V)
        if snapshots and t in snapshots:
            saved[t] = V.copy()
        if t >= steps - 400 and t % 20 == 0:
            if v_prev is not None:
                activity_acc += float(np.mean(np.abs(V - v_prev)))
                activity_n += 1
            v_prev = V.copy()
    activity = activity_acc / max(1, activity_n)
    return U, V, activity, saved


def order_parameters(V: np.ndarray, activity: float) -> dict:
    v_mean = float(V.mean())
    v_std = float(V.std())
    # Spatial Shannon entropy (20 bins on [0, 0.6])
    hist, _ = np.histogram(V, bins=20, range=(0.0, 0.6))
    p = hist / hist.sum()
    p = p[p > 0]
    entropy = float(-np.sum(p * np.log2(p)))

    # Topological Euler characteristic on binary mask V > threshold
    if v_std < 0.015:
        n_comp, n_holes, euler, dom_wavelength = 0, 0, 0, np.nan
        regime = "dead_low" if v_mean < 0.1 else "uniform_high"
    else:
        thresh = max(0.15, float(V.mean()))
        mask = V > thresh
        _, n_comp = ndimage.label(mask)
        _, n_holes = ndimage.label(~mask)
        euler = int(n_comp - n_holes)
        # 2D FFT dominant spatial frequency (excluding DC)
        vc = V - V.mean()
        psd = np.abs(np.fft.fftshift(np.fft.fft2(vc))) ** 2
        N = V.shape[0]
        yy, xx = np.ogrid[:N, :N]
        rr = np.sqrt((yy - N // 2) ** 2 + (xx - N // 2) ** 2)
        mask_r = rr >= 1.5
        peak_r = float(rr[mask_r][np.argmax(psd[mask_r])])
        dom_wavelength = float(N / peak_r) if peak_r > 0 else np.nan

        if activity > 0.008:
            regime = "dynamic_chaos_waves"
        elif euler > 8:
            regime = "spots_mitosis"
        elif euler < -8:
            regime = "inverted_holes"
        else:
            regime = "stripes_labyrinth"

    return {
        "v_mean": round(v_mean, 4),
        "v_std": round(v_std, 4),
        "entropy_bits": round(entropy, 3),
        "activity": round(activity, 5),
        "n_components": int(n_comp),
        "n_holes": int(n_holes),
        "euler": int(euler),
        "dom_wavelength_px": round(dom_wavelength, 2) if np.isfinite(dom_wavelength) else None,
        "regime": regime,
    }


def main():
    print("1. Scanning 11x11 Gray-Scott (F, k) phase space (121 simulations at 72x72, 4200 steps)...")
    Fs = np.linspace(0.014, 0.074, 11)
    ks = np.linspace(0.045, 0.067, 11)
    grid_res = []
    ent_mat = np.zeros((len(Fs), len(ks)))
    act_mat = np.zeros((len(Fs), len(ks)))
    eul_mat = np.zeros((len(Fs), len(ks)))
    std_mat = np.zeros((len(Fs), len(ks)))

    for i, F in enumerate(Fs):
        for j, k in enumerate(ks):
            _, V, act, _ = simulate_gs(float(F), float(k), N=72, steps=4200, seed=42)
            op = order_parameters(V, act)
            op["F"] = round(float(F), 4)
            op["k"] = round(float(k), 4)
            grid_res.append(op)
            ent_mat[i, j] = op["entropy_bits"]
            act_mat[i, j] = op["activity"]
            eul_mat[i, j] = np.clip(op["euler"], -40, 40)
            std_mat[i, j] = op["v_std"]

    # Summarize regimes found
    from collections import Counter
    reg_counts = Counter(r["regime"] for r in grid_res)
    print("   Phase counts:", dict(reg_counts))

    # Plot 1: 3-panel quantitative phase diagram
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8), dpi=160)
    fig.patch.set_facecolor("#0f1117")
    extent = [ks[0], ks[-1], Fs[0], Fs[-1]]
    panels = [
        (ent_mat, "Spatial Shannon Entropy H(v) [bits]", "magma", None, None),
        (np.log10(act_mat + 1e-6), "Temporal Activity log10(|Δv|) — Chaos Ridge", "inferno", -5.5, -1.0),
        (eul_mat, "Topological Euler Char χ = Comp − Holes\n(+Spots / 0 Stripes / −Holes)", "RdBu_r", -35, 35),
    ]
    for ax, (mat, title, cmap, vmin, vmax) in zip(axes, panels):
        ax.set_facecolor("#0f1117")
        im = ax.imshow(mat, origin="lower", extent=extent, aspect="auto", cmap=cmap, vmin=vmin, vmax=vmax, interpolation="bilinear")
        ax.set_xlabel("Kill rate k", color="#e6edf3", fontsize=10)
        ax.set_ylabel("Feed rate F", color="#e6edf3", fontsize=10)
        ax.set_title(title, color="#f0f6fc", fontsize=10.5, pad=8)
        ax.tick_params(colors="#c9d1d9", labelsize=8.5)
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        cb.ax.tick_params(colors="#c9d1d9", labelsize=8)
    fig.suptitle("Gray-Scott Reaction-Diffusion: Quantitative Phase Space & Topological Transitions", color="white", fontsize=13, y=1.01, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT / "phase_diagram.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    # 2. High-res 3x3 showcase of 9 distinct morphologies
    print("2. Rendering 9 high-res (144x144) morphologies across the Gray-Scott zoo...")
    zoo = [
        ("Mitosis (Self-Replicating Spots)", 0.030, 0.062, 6500, "center"),
        ("Pulsating Solitons", 0.026, 0.059, 6500, "center"),
        ("Spiral / Turbulent Waves", 0.018, 0.051, 5500, "multi"),
        ("Coral / Branching Growth", 0.054, 0.062, 6500, "center"),
        ("Turing Labyrinth", 0.038, 0.060, 6500, "multi"),
        ("Worms & Loops", 0.058, 0.065, 6500, "multi"),
        ("Chaos-Stripe Coexistence", 0.026, 0.053, 5500, "multi"),
        ("Inverted Foam / Holes", 0.050, 0.060, 6500, "multi"),
        ("Swiss Cheese (Negative-χ)", 0.032, 0.056, 6500, "multi"),
    ]
    zoo_stats = []
    fig, axes = plt.subplots(3, 3, figsize=(11.5, 11.5), dpi=160)
    fig.patch.set_facecolor("#0d1117")
    for ax, (name, F, k, steps, mode) in zip(axes.flat, zoo):
        _, V, act, _ = simulate_gs(F, k, N=144, steps=steps, seed=17, mode=mode)
        op = order_parameters(V, act)
        op["name"] = name
        op["F"] = F
        op["k"] = k
        zoo_stats.append(op)
        ax.imshow(V, cmap="inferno", interpolation="bilinear", vmin=0.0, vmax=max(0.35, float(V.max())))
        ax.set_title(f"{name}\nF={F:.3f}, k={k:.3f} | χ={op['euler']:+d} | H={op['entropy_bits']:.2f}b", color="#f0f6fc", fontsize=9.2, pad=5)
        ax.axis("off")
    fig.suptitle("The Gray-Scott Morphogenesis Zoo (144×144, 9-Point Isotropic Laplacian)", color="white", fontsize=13.5, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT / "morphogenesis_zoo.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    # 3. Time-lapse of self-replicating mitosis from a single seed!
    print("3. Capturing Mitosis self-replication time-lapse (F=0.030, k=0.062)...")
    snap_steps = [200, 800, 1600, 2800, 4500, 7000]
    _, _, _, snaps = simulate_gs(0.030, 0.062, N=144, steps=7000, seed=7, mode="center", snapshots=snap_steps)
    fig, axes = plt.subplots(1, len(snap_steps), figsize=(16, 3.1), dpi=160)
    fig.patch.set_facecolor("#0d1117")
    mitosis_comp = {}
    for ax, t in zip(axes, snap_steps):
        V = snaps[t]
        _, nc = ndimage.label(V > 0.20)
        mitosis_comp[str(t)] = int(nc)
        ax.imshow(V, cmap="magma", interpolation="bilinear", vmin=0.0, vmax=0.45)
        ax.set_title(f"t = {t:,}\n{nc} cells", color="#f0f6fc", fontsize=10)
        ax.axis("off")
    fig.suptitle("Emergent Self-Replication (Mitosis) From a Single Seed — F=0.030, k=0.062", color="white", fontsize=12.5, fontweight="bold", y=1.03)
    fig.tight_layout()
    fig.savefig(OUT / "mitosis_timelapse.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    summary = {
        "phase_scan_counts": dict(reg_counts),
        "mitosis_cell_count_by_step": mitosis_comp,
        "zoo": zoo_stats,
        "peak_chaos_point": max(grid_res, key=lambda r: r["activity"]),
        "peak_entropy_point": max(grid_res, key=lambda r: r["entropy_bits"]),
        "max_positive_euler_point": max(grid_res, key=lambda r: r["euler"]),
        "max_negative_euler_point": min(grid_res, key=lambda r: r["euler"]),
    }
    (OUT / "results.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("Done Lab 1! Mitosis cell counts:", mitosis_comp)
    print("Peak chaos:", summary["peak_chaos_point"])
    print("Peak entropy:", summary["peak_entropy_point"])


if __name__ == "__main__":
    main()
