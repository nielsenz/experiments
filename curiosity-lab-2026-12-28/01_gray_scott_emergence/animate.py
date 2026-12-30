"""Lab 1 Extension: Living Continuous Phase Map + Animated Mitosis & Spiral Wave GIFs.

Creates:
  1. living_phase_map.png: A single 220x340 reaction-diffusion canvas where (F, k) varies
     continuously across space (k left->right, F bottom->top) — showing mitosis spots,
     Turing labyrinths, coral, and inverted holes coexisting seamlessly on one giant sheet!
  2. mitosis_growth.gif: Smooth animated GIF watching digital cells divide from a single seed
     at (F=0.030, k=0.062) — 70 frames from t=0 to t=7000.
  3. spiral_chaos.gif: Smooth animated GIF of living spiral & turbulent waves at
     (F=0.018, k=0.051) — 70 frames after warmup.
"""
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib.cm as cm
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent
D_U = 0.16
D_V = 0.08


def laplacian(Z: np.ndarray) -> np.ndarray:
    return (
        0.05 * (np.roll(np.roll(Z, 1, 0), 1, 1) + np.roll(np.roll(Z, 1, 0), -1, 1)
                + np.roll(np.roll(Z, -1, 0), 1, 1) + np.roll(np.roll(Z, -1, 0), -1, 1))
        + 0.20 * (np.roll(Z, 1, 0) + np.roll(Z, -1, 0) + np.roll(Z, 1, 1) + np.roll(Z, -1, 1))
        - Z
    ) * 4.0


def array_to_pil(V: np.ndarray, cmap_name: str = "inferno", vmax: float = 0.42, scale: int = 2) -> Image.Image:
    norm = np.clip(V / vmax, 0.0, 1.0)
    rgba = (cm.get_cmap(cmap_name)(norm) * 255).astype(np.uint8)
    img = Image.fromarray(rgba[:, :, :3], mode="RGB")
    if scale > 1:
        img = img.resize((img.width * scale, img.height * scale), Image.Resampling.BILINEAR)
    return img


def build_living_phase_map() -> None:
    print("1. Simulating 220x340 continuous spatial-gradient Living Phase Map (8,500 steps)...")
    H, W = 220, 340
    # Continuous (F, k) gradient across the canvas covering the richest living band!
    # Vertical axis (bottom->top): F from 0.016 to 0.064
    # Horizontal axis (left->right): k from 0.050 to 0.066
    F_1d = np.linspace(0.064, 0.016, H)  # row 0 = top (high F), row H-1 = bottom (low F)
    k_1d = np.linspace(0.050, 0.066, W)
    F_grid = F_1d[:, None]
    k_grid = k_1d[None, :]

    rng = np.random.default_rng(2026)
    U = np.ones((H, W), dtype=np.float64)
    V = np.zeros((H, W), dtype=np.float64)
    # Seed a lattice of small perturbations across the entire canvas so every local (F, k) zone ignites
    for y in range(10, H - 10, 16):
        for x in range(10, W - 10, 16):
            U[y - 2 : y + 3, x - 2 : x + 3] = 0.50
            V[y - 2 : y + 3, x - 2 : x + 3] = 0.25
    U += rng.uniform(-0.015, 0.015, (H, W))
    V += rng.uniform(0.0, 0.015, (H, W))
    np.clip(U, 0, 1, out=U)
    np.clip(V, 0, 1, out=V)

    for _ in range(8500):
        uvv = U * V * V
        U += D_U * laplacian(U) - uvv + F_grid * (1.0 - U)
        V += D_V * laplacian(V) + uvv - (F_grid + k_grid) * V
        np.clip(U, 0.0, 1.0, out=U)
        np.clip(V, 0.0, 1.0, out=V)

    fig, ax = plt.subplots(figsize=(13.5, 8.5), dpi=180)
    fig.patch.set_facecolor("#0d1117")
    ax.imshow(V, cmap="inferno", extent=[k_1d[0], k_1d[-1], F_1d[-1], F_1d[0]], aspect="auto", interpolation="bilinear", vmin=0.0, vmax=0.42)
    ax.set_xlabel("Kill rate k  (left = inverted holes / chaos  →  right = mitosis spots & worms)", color="#e6edf3", fontsize=11)
    ax.set_ylabel("Feed rate F  (bottom = waves / chaos  →  top = coral / foam)", color="#e6edf3", fontsize=11)
    ax.set_title("One Continuous Gray-Scott Universe: Every Morphology Emerging Simultaneously Across (F, k)", color="white", fontsize=13.5, fontweight="bold", pad=12)
    ax.tick_params(colors="#c9d1d9", labelsize=9.5)
    for sp in ax.spines.values():
        sp.set_color("#30363d")

    # Helpful plain-English callouts directly on the map
    annots = [
        (0.0625, 0.030, "Self-Replicating\nMitosis Spots"),
        (0.0600, 0.044, "Turing Labyrinths\n& Coral"),
        (0.0555, 0.034, "Inverted Holes /\nSwiss Cheese"),
        (0.0525, 0.020, "Turbulent\nSpiral Waves"),
    ]
    for kx, fy, txt in annots:
        ax.text(kx, fy, txt, color="white", fontsize=9.2, fontweight="bold", ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.35", facecolor="#0d1117", edgecolor="#58a6ff", alpha=0.80))

    fig.tight_layout()
    fig.savefig(OUT / "living_phase_map.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    print("   Saved living_phase_map.png")


def build_mitosis_gif() -> None:
    print("2. Rendering mitosis_growth.gif (160x160, 72 frames)...")
    N = 160
    F, k = 0.030, 0.062
    rng = np.random.default_rng(7)
    U = np.ones((N, N), dtype=np.float64)
    V = np.zeros((N, N), dtype=np.float64)
    c, r = N // 2, 7
    U[c - r : c + r, c - r : c + r] = 0.50
    V[c - r : c + r, c - r : c + r] = 0.25
    U += rng.uniform(-0.015, 0.015, (N, N))
    V += rng.uniform(0.0, 0.015, (N, N))

    frames = []
    for t in range(1, 7201):
        uvv = U * V * V
        U += D_U * laplacian(U) - uvv + F * (1.0 - U)
        V += D_V * laplacian(V) + uvv - (F + k) * V
        np.clip(U, 0.0, 1.0, out=U)
        np.clip(V, 0.0, 1.0, out=V)
        if t % 100 == 0:
            frames.append(array_to_pil(V, cmap_name="magma", vmax=0.44, scale=2))
    # Hold final frame briefly before looping
    frames.extend([frames[-1]] * 8)
    frames[0].save(OUT / "mitosis_growth.gif", save_all=True, append_images=frames[1:], duration=70, loop=0, optimize=True)
    print("   Saved mitosis_growth.gif")


def build_spiral_gif() -> None:
    print("3. Rendering spiral_chaos.gif (160x160, 70 frames)...")
    N = 160
    F, k = 0.018, 0.051
    rng = np.random.default_rng(19)
    U = np.ones((N, N), dtype=np.float64)
    V = np.zeros((N, N), dtype=np.float64)
    for cy, cx in [(45, 45), (115, 45), (80, 100), (40, 125), (120, 120)]:
        U[cy - 6 : cy + 6, cx - 6 : cx + 6] = 0.50
        V[cy - 6 : cy + 6, cx - 6 : cx + 6] = 0.25
    U += rng.uniform(-0.02, 0.02, (N, N))
    V += rng.uniform(0.0, 0.02, (N, N))

    # Warm up 1,800 steps so spirals are fully alive
    for _ in range(1800):
        uvv = U * V * V
        U += D_U * laplacian(U) - uvv + F * (1.0 - U)
        V += D_V * laplacian(V) + uvv - (F + k) * V
        np.clip(U, 0.0, 1.0, out=U)
        np.clip(V, 0.0, 1.0, out=V)

    frames = []
    for t in range(1, 2101):
        uvv = U * V * V
        U += D_U * laplacian(U) - uvv + F * (1.0 - U)
        V += D_V * laplacian(V) + uvv - (F + k) * V
        np.clip(U, 0.0, 1.0, out=U)
        np.clip(V, 0.0, 1.0, out=V)
        if t % 30 == 0:
            frames.append(array_to_pil(V, cmap_name="inferno", vmax=0.40, scale=2))
    frames[0].save(OUT / "spiral_chaos.gif", save_all=True, append_images=frames[1:], duration=65, loop=0, optimize=True)
    print("   Saved spiral_chaos.gif")


if __name__ == "__main__":
    build_living_phase_map()
    build_mitosis_gif()
    build_spiral_gif()
    print("Done Lab 1 Extension!")
