"""Lab 2: Prediction Market Agent Ecology — Information Aggregation,
Ergodicity-Breaking Kelly Dynamics, Herding Phase Transitions, and Optimal
Shrinkage Under Edge Estimation Uncertainty.

Uses a clean Logarithmic Market Scoring Rule (LMSR) market maker:
    C(q) = b * ln(exp(q_1 / b) + exp(q_0 / b))
    p(q) = sigmoid((q_1 - q_0) / b)

Four quantitative experiments:
  Exp A: Hayek Information Aggregation & Noise Subsidy — how close does LMSR get to
         the omniscient pooled Bayesian posterior as noise-trader volume varies?
  Exp B: Ergodicity Breaking (Blume-Easley) — Full Kelly vs 0.5x Kelly vs 2.0x
         Overconfident Kelly over 500 sequential binary markets (mean vs median wealth).
  Exp C: Herding Cascade Phase Transition — sweeping the fraction of momentum/chartist
         traders from 0% to 85% and locating the critical collapse point where closing
         Brier score degrades worse than the uninformed 50% prior.
  Exp D: Exact Optimal Kelly Shrinkage under Edge Estimation Error — when a bettor
         observes noisy edge e_hat = e_true + eps with SNR = Var(e_true) / Var(eps),
         verifying the exact shrinkage law f_opt / f_kelly = SNR / (1 + SNR) numerically.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib.pyplot as plt
import numpy as np
from scipy.special import expit, logit

OUT = Path(__file__).resolve().parent


def lmsr_price(q_diff: float, b: float) -> float:
    return float(expit(q_diff / b))


def lmsr_cost(q_diff: float, delta: float, b: float) -> float:
    """Cost to buy `delta` shares of YES (positive) or NO (negative, represented as -YES)."""
    # C(q1, q0) = b * log(e^(q1/b) + e^(q0/b)). Shifting q1 -> q1 + delta:
    # Cost = b * [log(1 + e^((q_diff + delta)/b)) - log(1 + e^(q_diff/b))] - ... wait:
    # Let q0 = 0, q1 = q_diff. Buying delta YES shares increases q1 by delta:
    # cost = b * (logaddexp(0, (q_diff + delta)/b) - logaddexp(0, q_diff/b))
    return float(b * (np.logaddexp(0.0, (q_diff + delta) / b) - np.logaddexp(0.0, q_diff / b)))


def run_single_market(
    rng: np.random.Generator,
    n_informed: int = 12,
    n_noise: int = 12,
    n_herders: int = 0,
    signal_sigma: float = 1.6,
    herd_gain: float = 2.4,
    b: float = 18.0,
    rounds: int = 2,
) -> dict:
    # Draw latent log-odds truth and binary outcome
    theta_logit = float(rng.normal(0.0, 0.8))
    p_true = float(expit(theta_logit))
    y = int(rng.random() < p_true)

    # Informed traders receive private Gaussian signals around theta_logit
    # Posterior log-odds of trader i given prior N(0, 0.8^2) and signal x_i ~ N(theta_logit, signal_sigma^2):
    prior_var = 0.8 ** 2
    sig_var = signal_sigma ** 2
    # Single-signal shrinkage weight
    w_single = prior_var / (prior_var + sig_var)
    signals = rng.normal(theta_logit, signal_sigma, size=n_informed)
    # Omniscient pooled posterior given ALL n_informed signals:
    post_prec = (1.0 / prior_var) + (n_informed / sig_var)
    pooled_logit = float((np.sum(signals) / sig_var) / post_prec)
    p_oracle = float(expit(pooled_logit))

    q_diff = 0.0
    p_path = [0.5]
    informed_pnl = 0.0
    noise_pnl = 0.0
    herder_pnl = 0.0

    # Build randomized arrival sequence each round
    agents = (
        [("inf", i) for i in range(n_informed)]
        + [("noise", i) for i in range(n_noise)]
        + [("herd", i) for i in range(n_herders)]
    )

    for _ in range(rounds):
        order = rng.permutation(len(agents))
        for idx in order:
            kind, aid = agents[idx]
            p_cur = lmsr_price(q_diff, b)
            p_cur_clip = np.clip(p_cur, 0.02, 0.98)

            if kind == "inf":
                # Bayesian trader blends current market log-odds (partially) with private signal
                # Pure private posterior vs market: trade half-way toward private belief
                p_priv = float(expit(w_single * signals[aid]))
                # Combines market info (0.5 weight) + private signal -> target logit
                target_logit = 0.55 * logit(p_cur_clip) + 0.65 * w_single * signals[aid]
                p_bel = float(expit(target_logit))
                edge = p_bel - p_cur
                if abs(edge) < 0.005:
                    continue
                # Trade size proportional to edge / variance (myopic Kelly-like order)
                delta = float(np.clip(8.0 * edge, -3.5, 3.5))
                cost = lmsr_cost(q_diff, delta, b)
                q_diff += delta
                informed_pnl += delta * y - cost

            elif kind == "noise":
                # Noise trader with slight favorite-longshot / random directional tilt
                delta = float(rng.normal(0.0, 1.35))
                cost = lmsr_cost(q_diff, delta, b)
                q_diff += delta
                noise_pnl += delta * y - cost

            elif kind == "herd":
                # Momentum / chartist: extrapolates recent price move aggressively
                if len(p_path) < 3:
                    continue
                mom = p_cur - p_path[max(0, len(p_path) - 5)]
                if abs(mom) < 0.004:
                    continue
                # Extrapolates momentum with noise
                delta = float(np.clip(herd_gain * 18.0 * mom + rng.normal(0, 0.25), -4.0, 4.0))
                cost = lmsr_cost(q_diff, delta, b)
                q_diff += delta
                herder_pnl += delta * y - cost

            p_path.append(lmsr_price(q_diff, b))

    p_close = lmsr_price(q_diff, b)
    return {
        "y": y,
        "p_true": p_true,
        "p_oracle": p_oracle,
        "p_close": p_close,
        "brier_close": (p_close - y) ** 2,
        "brier_oracle": (p_oracle - y) ** 2,
        "brier_prior": (0.5 - y) ** 2,
        "err_vs_oracle": abs(p_close - p_oracle),
        "informed_pnl": informed_pnl / max(1, n_informed),
        "noise_pnl": noise_pnl / max(1, n_noise) if n_noise > 0 else 0.0,
        "herder_pnl": herder_pnl / max(1, n_herders) if n_herders > 0 else 0.0,
        "p_path": p_path,
    }


def exp_a_noise_subsidy(rng: np.random.Generator) -> dict:
    noise_levels = [0, 4, 8, 16, 32, 64]
    out = []
    for nn in noise_levels:
        res = [run_single_market(rng, n_informed=12, n_noise=nn, n_herders=0) for _ in range(350)]
        out.append({
            "n_noise": nn,
            "brier_close": round(float(np.mean([r["brier_close"] for r in res])), 5),
            "brier_oracle": round(float(np.mean([r["brier_oracle"] for r in res])), 5),
            "mae_vs_oracle_pp": round(float(np.mean([r["err_vs_oracle"] for r in res]) * 100), 2),
            "informed_pnl_per_trader": round(float(np.mean([r["informed_pnl"] for r in res])), 4),
            "noise_pnl_per_trader": round(float(np.mean([r["noise_pnl"] for r in res])), 4),
        })
    return {"sweep": out}


def exp_b_ergodicity_kelly(rng: np.random.Generator) -> dict:
    """500 sequential binary bets with true p=0.56 at fair even-money odds (true Kelly f* = 0.12).
    Compare 0.25x, 0.5x, 1.0x (optimal), 1.5x, 2.0x (zero log-growth cliff!), and 2.5x Kelly
    across 10,000 parallel universes to expose mean vs median ergodicity breaking.
    """
    n_paths = 10000
    n_bets = 500
    p = 0.56
    f_star = 2 * p - 1  # 0.12
    mults = [0.25, 0.50, 1.00, 1.50, 2.00, 2.50]
    wins = (rng.random((n_paths, n_bets)) < p).astype(np.float64)

    rows = []
    curves = {}
    for m in mults:
        f = m * f_star
        log_r = np.where(wins == 1, np.log(1.0 + f), np.log(1.0 - f))
        log_w = np.cumsum(log_r, axis=1)
        final_w = np.exp(log_w[:, -1])
        med_curve = np.exp(np.median(log_w, axis=0))
        mean_curve = np.mean(np.exp(log_w), axis=0)
        curves[str(m)] = {"median": med_curve, "mean": mean_curve}
        rows.append({
            "kelly_mult": m,
            "bet_frac_pct": round(f * 100, 2),
            "ensemble_mean_wealth": round(float(final_w.mean()), 2),
            "median_wealth": round(float(np.median(final_w)), 3),
            "p10_wealth": round(float(np.percentile(final_w, 10)), 4),
            "p90_wealth": round(float(np.percentile(final_w, 90)), 2),
            "prob_profit": round(float(np.mean(final_w > 1.0) * 100), 1),
            "prob_ruin_lt_0.1": round(float(np.mean(final_w < 0.1) * 100), 1),
            "prob_beat_1x_kelly": None,  # filled below
        })

    # Compute head-to-head probability of beating 1.0x Kelly in the SAME outcome sequence
    f1 = f_star
    w1 = np.exp(np.sum(np.where(wins == 1, np.log(1.0 + f1), np.log(1.0 - f1)), axis=1))
    for i, m in enumerate(mults):
        f = m * f_star
        wm = np.exp(np.sum(np.where(wins == 1, np.log(1.0 + f), np.log(1.0 - f)), axis=1))
        rows[i]["prob_beat_1x_kelly"] = round(float(np.mean(wm > w1) * 100), 1)
    return {"summary": rows, "curves": curves}


def exp_c_herding_phase_transition(rng: np.random.Generator) -> dict:
    """Fix total population = 30 agents (10 noise + remaining split between informed and herders)."""
    herd_fracs = [0.0, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80]
    out = []
    sample_paths = {}
    for hf in herd_fracs:
        n_herd = int(round(24 * hf))
        n_inf = 24 - n_herd
        res = [run_single_market(rng, n_informed=n_inf, n_noise=8, n_herders=n_herd, herd_gain=2.8, rounds=3) for _ in range(300)]
        b_close = float(np.mean([r["brier_close"] for r in res]))
        b_prior = float(np.mean([r["brier_prior"] for r in res]))
        b_oracle = float(np.mean([r["brier_oracle"] for r in res]))
        extreme_rate = float(np.mean([(r["p_close"] < 0.08) or (r["p_close"] > 0.92) for r in res]))
        out.append({
            "herder_frac": hf,
            "n_informed": n_inf,
            "n_herders": n_herd,
            "brier_close": round(b_close, 5),
            "brier_prior": round(b_prior, 5),
            "brier_oracle": round(b_oracle, 5),
            "info_gain_vs_prior": round(b_prior - b_close, 5),
            "bubble_extreme_pct": round(extreme_rate * 100, 1),
            "herder_pnl": round(float(np.mean([r["herder_pnl"] for r in res])), 4),
            "informed_pnl": round(float(np.mean([r["informed_pnl"] for r in res])), 4),
        })
        if hf in (0.0, 0.50, 0.80):
            sample_paths[str(hf)] = [r["p_path"] for r in res[:6]]
    return {"sweep": out, "sample_paths": sample_paths}


def exp_d_optimal_shrinkage_under_error(rng: np.random.Generator) -> dict:
    """True edge e ~ N(0, sigma_e^2) around fair 0.50 coin; bettor observes e_hat = e + eps,
    eps ~ N(0, sigma_eps^2), with SNR = sigma_e^2 / sigma_eps^2.
    Naive bettor sizes f = c * (2 * e_hat) where c is the Kelly fraction.
    Theoretical exact Bayesian shrinkage: E[e | e_hat] = (SNR / (1 + SNR)) * e_hat,
    so optimal Kelly multiplier is c* = SNR / (1 + SNR)!
    Verify by Monte Carlo across 200,000 bets per SNR level.
    """
    snrs = [0.15, 0.33, 0.50, 1.0, 2.0, 4.0, 10.0]
    sigma_e = 0.04  # typical 4pp true edge SD
    c_grid = np.linspace(0.0, 1.25, 126)
    rows = []
    for snr in snrs:
        sigma_eps = sigma_e / np.sqrt(snr)
        e_true = rng.normal(0.0, sigma_e, size=150000)
        e_hat = e_true + rng.normal(0.0, sigma_eps, size=150000)
        p_true = np.clip(0.5 + e_true, 0.05, 0.95)
        y = (rng.random(150000) < p_true).astype(np.float64)
        # Expected log growth per bet for each multiplier c
        best_c, best_g = 0.0, -1e9
        g_full = None
        for c in c_grid:
            f = np.clip(c * 2.0 * e_hat, -0.45, 0.45)
            # Signed bet: if f > 0 bet YES with stake f; if f < 0 bet NO with stake |f|
            ret = np.where(f >= 0, np.where(y == 1, f, -f), np.where(y == 0, -f, f))
            g = float(np.mean(np.log1p(ret)))
            if g > best_g:
                best_g, best_c = g, float(c)
            if abs(c - 1.0) < 1e-6:
                g_full = g
        theory_c = snr / (1.0 + snr)
        rows.append({
            "snr": snr,
            "theory_kelly_mult": round(theory_c, 3),
            "empirical_opt_mult": round(best_c, 3),
            "opt_growth_bps": round(best_g * 10000, 2),
            "full_kelly_growth_bps": round(g_full * 10000, 2),
        })
    return {"shrinkage_law": rows}


def main():
    rng = np.random.default_rng(2026)
    print("Running Exp A: Noise Subsidy & Information Aggregation...")
    ea = exp_a_noise_subsidy(rng)
    print("Running Exp B: Ergodicity-Breaking Kelly Dynamics...")
    eb = exp_b_ergodicity_kelly(rng)
    print("Running Exp C: Herding Cascade Phase Transition...")
    ec = exp_c_herding_phase_transition(rng)
    print("Running Exp D: Exact Optimal Kelly Shrinkage Under Edge Error...")
    ed = exp_d_optimal_shrinkage_under_error(rng)

    # Save clean JSON
    summary = {
        "exp_a_noise_subsidy": ea["sweep"],
        "exp_b_ergodicity_kelly": eb["summary"],
        "exp_c_herding_transition": ec["sweep"],
        "exp_d_shrinkage_law": ed["shrinkage_law"],
    }
    (OUT / "results.json").write_text(json.dumps(summary, indent=2) + "\n")

    # 4-panel master figure
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 10.5), dpi=160)
    fig.patch.set_facecolor("#0f1117")
    for ax in axes.flat:
        ax.set_facecolor("#161b22")
        ax.tick_params(colors="#c9d1d9", labelsize=9)
        for sp in ax.spines.values():
            sp.set_color("#30363d")

    # Panel A: Noise Subsidy
    ax = axes[0, 0]
    ns = [r["n_noise"] for r in ea["sweep"]]
    pnl_i = [r["informed_pnl_per_trader"] for r in ea["sweep"]]
    mae = [r["mae_vs_oracle_pp"] for r in ea["sweep"]]
    ax2 = ax.twinx()
    ax2.tick_params(colors="#ffa657", labelsize=9)
    l1 = ax.plot(ns, pnl_i, "o-", color="#58a6ff", lw=2.4, label="Informed PnL / trader")
    l2 = ax2.plot(ns, mae, "s--", color="#ffa657", lw=2.2, label="|Close − Oracle| (pp)")
    ax.set_xlabel("Number of Noise Traders", color="#e6edf3")
    ax.set_ylabel("Informed Trader Profit", color="#58a6ff")
    ax2.set_ylabel("Distance from Oracle Posterior (pp)", color="#ffa657")
    ax.set_title("A. Noise Subsidy vs Price Discovery (350 LMSR Markets/pt)", color="#f0f6fc", fontweight="bold")
    lines = l1 + l2
    ax.legend(lines, [l.get_label() for l in lines], facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.5, loc="upper left")

    # Panel B: Ergodicity Breaking (Mean vs Median Wealth)
    ax = axes[0, 1]
    t = np.arange(1, 501)
    colors = {"0.5": "#7ee787", "1.0": "#58a6ff", "2.0": "#f78166", "2.5": "#ff4d6d"}
    for m, col in colors.items():
        ax.semilogy(t, eb["curves"][m]["median"], color=col, lw=2.4, label=f"{m}× Kelly (median)")
    ax.semilogy(t, eb["curves"]["2.0"]["mean"], color="#f78166", lw=1.8, ls="--", label="2.0× Kelly (ENSEMBLE MEAN!)")
    ax.axhline(1.0, color="#8b949e", ls=":", lw=1.2)
    ax.set_xlabel("Sequential Bets (p = 0.56, Even Money)", color="#e6edf3")
    ax.set_ylabel("Wealth (log scale, start = 1.0)", color="#e6edf3")
    ax.set_title("B. Ergodicity Breaking: 2× Kelly Has High Mean, Zero Median Growth", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8, loc="upper left")

    # Panel C: Herding Cascade Phase Transition
    ax = axes[1, 0]
    hfs = [r["herder_frac"] * 100 for r in ec["sweep"]]
    bc = [r["brier_close"] for r in ec["sweep"]]
    bp = [r["brier_prior"] for r in ec["sweep"]]
    bo = [r["brier_oracle"] for r in ec["sweep"]]
    bub = [r["bubble_extreme_pct"] for r in ec["sweep"]]
    ax.plot(hfs, bc, "o-", color="#ff7b72", lw=2.5, label="Market Close Brier")
    ax.plot(hfs, bp, "--", color="#8b949e", lw=1.8, label="Uninformed 50% Prior Brier")
    ax.plot(hfs, bo, ":", color="#7ee787", lw=2.0, label="Oracle Posterior Brier")
    ax.fill_between(hfs, bp, bc, where=np.array(bc) > np.array(bp), color="#ff7b72", alpha=0.22, label="Cascade Collapse (Worse than Coin Flip)")
    ax.set_xlabel("Chartist / Herder Share of Strategic Traders (%)", color="#e6edf3")
    ax.set_ylabel("Closing Brier Score (lower = better)", color="#e6edf3")
    ax.set_title("C. Herding Phase Transition: When Markets Break Down", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8, loc="upper left")

    # Panel D: Exact Optimal Shrinkage Law under Edge Estimation Error
    ax = axes[1, 1]
    snrs = np.array([r["snr"] for r in ed["shrinkage_law"]])
    emp_c = np.array([r["empirical_opt_mult"] for r in ed["shrinkage_law"]])
    snr_dense = np.logspace(-1, 1.1, 200)
    ax.semilogx(snr_dense, snr_dense / (1.0 + snr_dense), "-", color="#58a6ff", lw=2.4, label="Exact Law: c* = SNR / (1 + SNR)")
    ax.semilogx(snrs, emp_c, "o", color="#7ee787", ms=8, label="Monte Carlo Optimal Kelly Mult (150k bets/pt)")
    ax.axhline(0.5, color="#ffa657", ls="--", lw=1.3, label="Half-Kelly (optimal when SNR = 1.0)")
    ax.set_xlabel("Edge Signal-to-Noise Ratio: SNR = Var(e_true) / Var(error)", color="#e6edf3")
    ax.set_ylabel("Optimal Kelly Multiplier c*", color="#e6edf3")
    ax.set_title("D. Why Half-Kelly Works: Exact Shrinkage Under Estimation Error", color="#f0f6fc", fontweight="bold")
    ax.legend(facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.3, loc="lower right")

    fig.suptitle("Prediction Market Ecology & Kelly Dynamics Under Noise, Herding, and Uncertainty", color="white", fontsize=14, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT / "market_ecology_dashboard.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    print("\n--- LAB 2 KEY OUTPUTS ---")
    print("Exp A (noise subsidy):", ea["sweep"][0], "->", ea["sweep"][-1])
    print("Exp B (2.0x vs 1.0x Kelly):", [r for r in eb["summary"] if r["kelly_mult"] in (0.5, 1.0, 2.0, 2.5)])
    print("Exp C (herding collapse):", [(r["herder_frac"], r["brier_close"], r["brier_prior"], r["bubble_extreme_pct"]) for r in ec["sweep"]])
    print("Exp D (shrinkage law):", ed["shrinkage_law"])


if __name__ == "__main__":
    main()
