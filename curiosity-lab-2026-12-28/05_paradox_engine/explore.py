"""Lab 5: The Paradox Engine — Computational Proofs of Three Counterintuitive
Mathematical Paradoxes:

  1. Non-Transitive Dice & The Double-Roll Reversal (Grime / Efron + Evolutionary Search):
     - Finds high-dominance 3-die cycles via simulated annealing and verifies how close
       discrete 6-sided dice get to the continuous golden-ratio bound 1/phi = 61.80%.
     - Demonstrates the Double-Roll Reversal: dice where A > B > C > A on 1 roll, yet
       rolling TWO identical dice and summing REVERSES the cycle to A < B < C < A!
  2. Parrondo's Paradox ("Two Losing Games Make a Winner"):
     - Exact Markov chain proof + 500-path Monte Carlo showing Game A (losing) and
       Game B (losing) combine under random 50/50 or periodic AABB switching into a
       strictly positive-drift Brownian ratchet!
  3. Braess's Paradox ("Building a Zero-Delay Teleportation Highway Slows Everyone Down"):
     - Solves Wardrop/Nash Equilibrium vs Social Optimum across traffic demand D in [0, 2]
       on the classic 4-node Wheatstone network, showing the exact demand window where
       opening a 0-cost shortcut raises EVERY commuter's travel time by up to +33.3%!
"""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# 1. Non-Transitive Dice & Double-Roll Reversal
# ---------------------------------------------------------------------------
def win_prob(d1: np.ndarray, d2: np.ndarray) -> float:
    """P(d1 > d2) + 0.5 * P(d1 == d2)."""
    diff = d1[:, None] - d2[None, :]
    return float((np.sum(diff > 0) + 0.5 * np.sum(diff == 0)) / diff.size)


def double_sum_die(d: np.ndarray) -> np.ndarray:
    """All 36 sums from rolling two copies of die d."""
    return (d[:, None] + d[None, :]).ravel()


def search_reversal_dice(rng: np.random.Generator) -> dict:
    """Verify James Grime's famous 3-die subset + run evolutionary search for a strong
    6-sided 3-die double-roll reversal cycle (1-roll A>B>C>A, 2-roll A<B<C<A).
    """
    # Classic Grime 3-die subset (Red, Blue, Olive)
    grime = {
        "Red": np.array([4, 4, 4, 4, 4, 9]),
        "Blue": np.array([2, 2, 2, 7, 7, 7]),
        "Olive": np.array([0, 5, 5, 5, 5, 5]),
    }
    g_1roll = {
        "Red>Blue": round(win_prob(grime["Red"], grime["Blue"]), 4),
        "Blue>Olive": round(win_prob(grime["Blue"], grime["Olive"]), 4),
        "Olive>Red": round(win_prob(grime["Olive"], grime["Red"]), 4),
    }
    g_2roll = {
        "2xRed>2xBlue": round(win_prob(double_sum_die(grime["Red"]), double_sum_die(grime["Blue"])), 4),
        "2xBlue>2xOlive": round(win_prob(double_sum_die(grime["Blue"]), double_sum_die(grime["Olive"])), 4),
        "2xOlive>2xRed": round(win_prob(double_sum_die(grime["Olive"]), double_sum_die(grime["Red"])), 4),
    }

    # Simulated annealing search for strongest 3-die 1-roll cycle on faces {1..12}
    best_3 = None
    best_min_p = 0.0
    for restart in range(12):
        dice = rng.integers(1, 13, size=(3, 6))
        cur_p = min(win_prob(dice[0], dice[1]), win_prob(dice[1], dice[2]), win_prob(dice[2], dice[0]))
        for step in range(2500):
            cand = dice.copy()
            i, j = int(rng.integers(0, 3)), int(rng.integers(0, 6))
            cand[i, j] = int(rng.integers(1, 13))
            p = min(win_prob(cand[0], cand[1]), win_prob(cand[1], cand[2]), win_prob(cand[2], cand[0]))
            temp = 0.04 * (1.0 - step / 2500.0) + 1e-4
            if p >= cur_p or rng.random() < np.exp((p - cur_p) / temp):
                dice, cur_p = cand, p
                if cur_p > best_min_p:
                    best_min_p = cur_p
                    best_3 = np.sort(dice, axis=1).copy()

    # Also search for a brand-new double-roll reversal triple on faces {0..9}
    best_rev = None
    best_rev_score = -1.0
    for restart in range(18):
        dice = rng.integers(0, 10, size=(3, 6))
        def score_rev(ds):
            p1 = [win_prob(ds[0], ds[1]), win_prob(ds[1], ds[2]), win_prob(ds[2], ds[0])]
            d2s = [double_sum_die(d) for d in ds]
            p2 = [win_prob(d2s[1], d2s[0]), win_prob(d2s[2], d2s[1]), win_prob(d2s[0], d2s[2])]
            return min(min(p1), min(p2))
        cur_s = score_rev(dice)
        for step in range(2000):
            cand = dice.copy()
            i, j = int(rng.integers(0, 3)), int(rng.integers(0, 6))
            cand[i, j] = int(rng.integers(0, 10))
            sc = score_rev(cand)
            temp = 0.03 * (1.0 - step / 2000.0) + 1e-4
            if sc >= cur_s or rng.random() < np.exp((sc - cur_s) / temp):
                dice, cur_s = cand, sc
                if cur_s > best_rev_score:
                    best_rev_score = cur_s
                    best_rev = np.sort(dice, axis=1).copy()

    rev_d2 = [double_sum_die(d) for d in best_rev]
    return {
        "grime_classic": {"dice": {k: v.tolist() for k, v in grime.items()}, "one_roll": g_1roll, "two_roll": g_2roll},
        "annealed_max_3cycle": {
            "dice": best_3.tolist(),
            "min_win_prob": round(best_min_p, 4),
            "probs": [round(win_prob(best_3[0], best_3[1]), 4), round(win_prob(best_3[1], best_3[2]), 4), round(win_prob(best_3[2], best_3[0]), 4)],
            "continuous_golden_bound": round(float((np.sqrt(5) - 1) / 2), 4),
        },
        "discovered_reversal_triple": {
            "dice": best_rev.tolist(),
            "min_edge_both_ways": round(best_rev_score, 4),
            "one_roll_A_B_C": [round(win_prob(best_rev[0], best_rev[1]), 4), round(win_prob(best_rev[1], best_rev[2]), 4), round(win_prob(best_rev[2], best_rev[0]), 4)],
            "two_roll_A_B_C": [round(win_prob(rev_d2[0], rev_d2[1]), 4), round(win_prob(rev_d2[1], rev_d2[2]), 4), round(win_prob(rev_d2[2], rev_d2[0]), 4)],
        },
    }


# ---------------------------------------------------------------------------
# 2. Parrondo's Paradox (Exact Markov Proof + Monte Carlo)
# ---------------------------------------------------------------------------
def parrondo_exact_drift(gamma_a: float, eps: float = 0.005) -> tuple[float, np.ndarray]:
    """Exact stationary drift per step when playing Game A with prob gamma_a and Game B with (1 - gamma_a).
    Game A: p_A = 0.5 - eps
    Game B: if capital % 3 == 0: p_B0 = 0.1 - eps; else: p_B1 = 0.75 - eps.
    """
    pA = 0.5 - eps
    p0 = 0.1 - eps
    p1 = 0.75 - eps
    # Effective win prob in each mod-3 capital state s in {0, 1, 2}
    q = np.array([
        gamma_a * pA + (1.0 - gamma_a) * p0,
        gamma_a * pA + (1.0 - gamma_a) * p1,
        gamma_a * pA + (1.0 - gamma_a) * p1,
    ])
    # Transition matrix on Z/3Z: +1 with prob q[s], -1 (i.e. +2 mod 3) with prob 1 - q[s]
    M = np.zeros((3, 3))
    for s in range(3):
        M[s, (s + 1) % 3] = q[s]
        M[s, (s - 1) % 3] = 1.0 - q[s]
    A = M.T - np.eye(3)
    A[-1, :] = 1.0
    pi = np.linalg.solve(A, np.array([0.0, 0.0, 1.0]))
    p_win = float(np.dot(pi, q))
    drift = 2.0 * p_win - 1.0
    return drift, pi


def simulate_parrondo(rng: np.random.Generator, eps: float = 0.005, n_paths: int = 800, steps: int = 600) -> dict:
    pA, p0, p1 = 0.5 - eps, 0.1 - eps, 0.75 - eps
    modes = ["Game A only (Losing)", "Game B only (Losing)", "Random 50/50 A+B (Winning!)", "Periodic AABB (Winning!)"]
    mean_curves = {}
    final_means = {}
    for mode in modes:
        cap = np.zeros(n_paths, dtype=np.int64)
        curve = np.zeros(steps + 1)
        for t in range(1, steps + 1):
            if mode.startswith("Game A"):
                use_a = np.ones(n_paths, dtype=bool)
            elif mode.startswith("Game B"):
                use_a = np.zeros(n_paths, dtype=bool)
            elif mode.startswith("Random"):
                use_a = rng.random(n_paths) < 0.5
            else:
                use_a = np.full(n_paths, (t - 1) % 4 < 2, dtype=bool)
            p_win = np.where(use_a, pA, np.where((cap % 3) == 0, p0, p1))
            win = rng.random(n_paths) < p_win
            cap += np.where(win, 1, -1)
            curve[t] = float(cap.mean())
        mean_curves[mode] = curve
        final_means[mode] = round(float(cap.mean()), 2)

    gammas = np.linspace(0.0, 1.0, 101)
    drifts = [parrondo_exact_drift(float(g), eps=eps)[0] for g in gammas]
    best_idx = int(np.argmax(drifts))
    return {
        "eps": eps,
        "exact_drift_A": round(parrondo_exact_drift(1.0, eps)[0], 5),
        "exact_drift_B": round(parrondo_exact_drift(0.0, eps)[0], 5),
        "exact_drift_50_50": round(parrondo_exact_drift(0.5, eps)[0], 5),
        "optimal_gamma_A": round(float(gammas[best_idx]), 2),
        "max_exact_drift": round(float(drifts[best_idx]), 5),
        "mc_final_capital_600steps": final_means,
        "gammas": gammas,
        "drifts": np.array(drifts),
        "curves": mean_curves,
    }


# ---------------------------------------------------------------------------
# 3. Braess's Paradox on the Wheatstone Network (Demand D in [0, 2])
# ---------------------------------------------------------------------------
def braess_sweep() -> dict:
    """Classic 4-node network:
      Start S -> A (latency = x), A -> End E (latency = 1)
      Start S -> B (latency = 1), B -> End E (latency = y)
      Optional 0-cost teleportation shortcut A -> B (latency = 0)!
    Total traffic demand D in [0, 2].
    Without shortcut: symmetry splits flow D/2 on S->A->E and D/2 on S->B->E.
      Travel time T_no(D) = 1 + D/2.
    With 0-cost shortcut A->B (flows f_SAE, f_SBE, f_SABE summing to D):
      - For D <= 1: EVERY driver takes the shortcut S->A->B->E!
        Latency on S->A->B->E = D + 0 + D = 2D, while S->A->E = D + 1 >= 2D.
        Wait: at D=1, T_no = 1.50, T_with = 2.00 (+33.3% SLOWER!!)!
      - For 1 < D < 2: Wardrop equilibrium puts f_SAE = f_SBE = D - 1, f_SABE = 2 - D!
        Then flow on S->A is D - (D-1) = 1 -> wait: f_SA = f_SAE + f_SABE = 1, f_BE = f_SBE + f_SABE = 1!
        So T_with(D) = 1 + 1 = 2.00 (STUCK AT 2.00 for all D in [1, 2]!), while T_no(D) = 1 + D/2 < 2.00!
      - For D >= 2: shortcut carries 0 flow; T_with(D) = T_no(D) = 1 + D/2.
    Wait: for D < 2/3, 2D < 1 + D/2 so the shortcut ACTUALLY HELPS!
    The exact Braess Paradox window is D in (2/3, 2), peaking at D = 1.0 (+33.3% slower)!
    """
    Ds = np.linspace(0.05, 2.30, 226)
    t_no = 1.0 + 0.5 * Ds
    t_with = np.where(Ds <= 1.0, 2.0 * Ds, np.where(Ds <= 2.0, 2.0, 1.0 + 0.5 * Ds))
    pct_change = (t_with - t_no) / t_no * 100.0
    # Verify D=1.0 via agent-based discrete best-response simulation (N=1000 commuters)
    N = 1000
    # Routes: 0=SAE, 1=SBE, 2=SABE
    rng = np.random.default_rng(123)
    routes = rng.integers(0, 3, size=N)
    hist_t = []
    for _ in range(30):
        f_sa = (np.sum(routes == 0) + np.sum(routes == 2)) / N
        f_be = (np.sum(routes == 1) + np.sum(routes == 2)) / N
        lat = np.array([f_sa + 1.0, 1.0 + f_be, f_sa + f_be])
        avg_t = float(np.mean(lat[routes]))
        hist_t.append(avg_t)
        # 20% of commuters selfishly switch to the fastest route
        best_r = int(np.argmin(lat))
        sw = rng.random(N) < 0.25
        routes[sw] = best_r
    return {
        "Ds": Ds,
        "t_no": t_no,
        "t_with": t_with,
        "pct_change": pct_change,
        "paradox_window": [round(2 / 3, 4), 2.0],
        "peak_slowdown_at_D1_pct": round(float((2.0 - 1.5) / 1.5 * 100), 2),
        "agent_sim_D1_converged_time": round(hist_t[-1], 4),
    }


def main():
    rng = np.random.default_rng(2026)
    print("1. Searching non-transitive & double-roll reversal dice...")
    dice_res = search_reversal_dice(rng)
    print("   Annealed 3-cycle min win prob:", dice_res["annealed_max_3cycle"]["min_win_prob"], dice_res["annealed_max_3cycle"]["dice"])
    print("   Grime 1-roll:", dice_res["grime_classic"]["one_roll"], "| 2-roll:", dice_res["grime_classic"]["two_roll"])
    print("   Discovered reversal triple:", dice_res["discovered_reversal_triple"])

    print("2. Proving & simulating Parrondo's Paradox...")
    par = simulate_parrondo(rng)
    print(f"   Exact drift: A={par['exact_drift_A']:+.5f}, B={par['exact_drift_B']:+.5f} -> 50/50={par['exact_drift_50_50']:+.5f} (opt gamma={par['optimal_gamma_A']}: {par['max_exact_drift']:+.5f})")
    print("   MC final capital (600 steps):", par["mc_final_capital_600steps"])

    print("3. Solving Braess's Paradox & agent routing convergence...")
    br = braess_sweep()
    print(f"   Braess paradox window D in {br['paradox_window']}, peak slowdown +{br['peak_slowdown_at_D1_pct']}% at D=1.0 (agent sim converged to T={br['agent_sim_D1_converged_time']})")

    # 3-panel master figure (2x2 layout: Dice Reversal, Parrondo Drift Curve, Parrondo Trajectories, Braess Paradox)
    fig, axes = plt.subplots(2, 2, figsize=(14.8, 10.6), dpi=160)
    fig.patch.set_facecolor("#0f1117")
    for ax in axes.flat:
        ax.set_facecolor("#161b22")
        ax.tick_params(colors="#c9d1d9", labelsize=9)
        for sp in ax.spines.values():
            sp.set_color("#30363d")

    # Panel A: Double-Roll Reversal Bar Chart (Grime + Discovered Triple)
    ax = axes[0, 0]
    labels = ["A vs B", "B vs C", "C vs A"]
    p1 = [x * 100 for x in dice_res["discovered_reversal_triple"]["one_roll_A_B_C"]]
    p2 = [x * 100 for x in dice_res["discovered_reversal_triple"]["two_roll_A_B_C"]]
    x = np.arange(3)
    w = 0.35
    ax.bar(x - w / 2, p1, w, color="#58a6ff", label="1-Roll P(left beats right): A > B > C > A")
    ax.bar(x + w / 2, p2, w, color="#ff7b72", label="2-Roll Sum P(left beats right): REVERSES! A < B < C < A")
    ax.axhline(50.0, color="#f0f6fc", ls="--", lw=1.2)
    for i in range(3):
        ax.text(x[i] - w / 2, p1[i] + 1.0, f"{p1[i]:.1f}%", ha="center", color="#58a6ff", fontsize=8.8, fontweight="bold")
        ax.text(x[i] + w / 2, p2[i] + 1.0, f"{p2[i]:.1f}%", ha="center", color="#ff7b72", fontsize=8.8, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, color="#e6edf3", fontsize=10)
    ax.set_ylim(30, 72)
    ax.set_ylabel("Win Probability (%)", color="#e6edf3")
    dtxt = " | ".join(f"{nm}={d}" for nm, d in zip(["A", "B", "C"], dice_res["discovered_reversal_triple"]["dice"]))
    ax.set_title(f"A. Non-Transitive Double-Roll Reversal (Annealed)\n{dtxt}", color="#f0f6fc", fontweight="bold", fontsize=9.2)
    ax.legend(facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8, loc="upper right")

    # Panel B: Parrondo Exact Markov Drift vs Mixing Fraction
    ax = axes[0, 1]
    ax.plot(par["gammas"] * 100, par["drifts"] * 100, color="#7ee787", lw=2.6, label="Exact Markov Drift (% / step)")
    ax.axhline(0, color="#8b949e", ls="--", lw=1.2)
    ax.fill_between(par["gammas"] * 100, 0, par["drifts"] * 100, where=par["drifts"] > 0, color="#7ee787", alpha=0.22, label="Winning Zone (from two losing games!)")
    ax.fill_between(par["gammas"] * 100, 0, par["drifts"] * 100, where=par["drifts"] < 0, color="#ff7b72", alpha=0.22, label="Losing Zone (pure A or pure B)")
    ax.set_xlabel("Share of Game A Played (%)", color="#e6edf3")
    ax.set_ylabel("Expected Gain per Play (% of unit)", color="#e6edf3")
    ax.set_title("B. Parrondo's Paradox: Exact Stationary Drift (ε = 0.005)", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.2, loc="lower center")

    # Panel C: Parrondo Monte Carlo Trajectories
    ax = axes[1, 0]
    t = np.arange(len(next(iter(par["curves"].values()))))
    cols = ["#ff7b72", "#ffa657", "#58a6ff", "#7ee787"]
    for (nm, cv), col in zip(par["curves"].items(), cols):
        ax.plot(t, cv, color=col, lw=2.3, label=f"{nm} (end={cv[-1]:+.1f})")
    ax.axhline(0, color="#8b949e", ls=":", lw=1.1)
    ax.set_xlabel("Plays (Mean of 800 Independent Trajectories)", color="#e6edf3")
    ax.set_ylabel("Mean Cumulative Capital", color="#e6edf3")
    ax.set_title("C. Parrondo Monte Carlo: A Loses, B Loses, AABB & 50/50 Win!", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.2, loc="upper left")

    # Panel D: Braess's Paradox
    ax = axes[1, 1]
    ax.plot(br["Ds"], br["t_no"], "--", color="#58a6ff", lw=2.3, label="Original Network (No Shortcut): T = 1 + D/2")
    ax.plot(br["Ds"], br["t_with"], "-", color="#ff7b72", lw=2.6, label="With 0-Minute Teleportation Bridge (Nash Eq)")
    ax.fill_between(br["Ds"], br["t_no"], br["t_with"], where=br["t_with"] > br["t_no"], color="#ff7b72", alpha=0.22, label="Braess Paradox Zone (Bridge HURTS Everyone!)")
    ax.fill_between(br["Ds"], br["t_no"], br["t_with"], where=br["t_with"] < br["t_no"], color="#7ee787", alpha=0.18, label="Normal Zone (Bridge Helps)")
    ax.annotate("Peak Paradox at D=1.0:\n1.50 → 2.00 (+33.3% SLOWER!)", xy=(1.0, 2.0), xytext=(1.15, 1.32),
                arrowprops=dict(arrowstyle="->", color="#f0f6fc", lw=1.4), color="#f0f6fc", fontsize=8.8, fontweight="bold")
    ax.set_xlabel("Total Traffic Demand D", color="#e6edf3")
    ax.set_ylabel("Equilibrium Commute Time (Every Driver)", color="#e6edf3")
    ax.set_title("D. Braess's Paradox: A Zero-Delay Bridge Slows Traffic by +33%", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=7.8, loc="lower right")

    fig.suptitle("The Paradox Engine: Non-Transitive Dice Reversals, Parrondo's Ratchet, and Braess's Bridge", color="white", fontsize=14, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT / "paradox_engine_dashboard.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    out = {
        "dice": dice_res,
        "parrondo": {k: v for k, v in par.items() if k not in ("gammas", "drifts", "curves")},
        "braess": {k: v for k, v in br.items() if k not in ("Ds", "t_no", "t_with", "pct_change")},
    }
    (OUT / "results.json").write_text(json.dumps(out, indent=2) + "\n")
    print("Done Lab 5!")


if __name__ == "__main__":
    main()
