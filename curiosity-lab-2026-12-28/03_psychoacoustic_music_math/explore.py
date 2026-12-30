"""Lab 3: The Hidden Algebra of Musical Consonance — Diophantine N-EDO Scales,
Plomp-Levelt Psychoacoustic Dissonance Landscapes, and Playable Microtonal Audio.

Explores:
  1. Diophantine tuning scanner across N = 5..72 Equal Divisions of the Octave (N-EDO):
     finds the exact Pareto frontier minimizing 5-limit (3/2, 5/4) and 7-limit (3/2, 5/4, 7/4)
     Just Intonation error — proving mathematically why 12, 19, 22, 31, 41, and 53 stand out.
  2. Plomp-Levelt (Sethares 1993) sensory dissonance curves across frequency ratios [1.0, 3.05]
     for three contrasting timbres:
       (a) Standard harmonic (1, 2, 3, ..., 8) -> recovers Western octave 2:1 & fifth 3:2
       (b) Odd-harmonic / clarinet (1, 3, 5, 7, 9, 11) -> octave vanishes, tritave 3:1 &
           Bohlen-Pierce consonances emerge!
       (c) Stretched bell (k^1.12) -> pseudo-octave 2^1.12 = 2.1735 replaces 2:1!
  3. Synthesizes 3 clean 44.1 kHz WAV audio files so you can hear the math directly:
       - 01_triad_comparison.wav (JI vs 12-EDO vs 19-EDO vs 31-EDO vs cursed 11-EDO)
       - 02_bohlen_pierce_alien_chorale.wav (octave-free 13-step tritave chorale)
       - 03_stretched_timbre_illusion.wav (dissonant 2:1 vs consonant 2^1.12 on bell timbre)
"""
from __future__ import annotations

import json
import os
import wave
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parent
SR = 44100


def cents(ratio: float) -> float:
    return float(1200.0 * np.log2(ratio))


def edo_error(N: int, ratio: float) -> float:
    """Absolute error in cents between N-EDO's closest step and a pure target ratio."""
    c_target = cents(ratio)
    step = 1200.0 / N
    k = round(c_target / step)
    return float(abs(k * step - c_target))


def scan_edos() -> list[dict]:
    rows = []
    for N in range(5, 73):
        e5 = edo_error(N, 3 / 2)
        e3 = edo_error(N, 5 / 4)
        e7 = edo_error(N, 7 / 4)
        rms5 = float(np.sqrt((e5 ** 2 + e3 ** 2) / 2.0))
        rms7 = float(np.sqrt((e5 ** 2 + e3 ** 2 + e7 ** 2) / 3.0))
        rows.append({
            "N": N,
            "err_fifth_c": round(e5, 3),
            "err_maj3_c": round(e3, 3),
            "err_harm7_c": round(e7, 3),
            "rms_5limit_c": round(rms5, 3),
            "rms_7limit_c": round(rms7, 3),
        })
    return rows


def pareto_edos(rows: list[dict], key: str) -> list[dict]:
    best = float("inf")
    front = []
    for r in rows:
        if r[key] < best - 1e-9:
            best = r[key]
            front.append(r)
    return front


def sethares_dissonance(freqs: np.ndarray, amps: np.ndarray) -> float:
    """Exact Sethares (1993) Plomp-Levelt pairwise sensory dissonance."""
    f = np.asarray(freqs, dtype=np.float64)
    a = np.asarray(amps, dtype=np.float64)
    # Pairwise matrix (upper triangle)
    f1 = f[:, None]
    f2 = f[None, :]
    a1 = a[:, None]
    a2 = a[None, :]
    f_min = np.minimum(f1, f2)
    df = np.abs(f2 - f1)
    s = 0.24 / (0.021 * f_min + 19.0)
    a_min = np.minimum(a1, a2)
    d = a_min * (np.exp(-3.5 * s * df) - np.exp(-5.75 * s * df))
    # Sum upper triangle
    return float(np.sum(np.triu(d, k=1)))


def dissonance_curve(partials: np.ndarray, amps: np.ndarray, ratios: np.ndarray, f0: float = 261.63) -> np.ndarray:
    base_f = f0 * partials
    out = np.empty(len(ratios), dtype=np.float64)
    for i, r in enumerate(ratios):
        f_all = np.concatenate([base_f, base_f * r])
        a_all = np.concatenate([amps, amps])
        out[i] = sethares_dissonance(f_all, a_all)
    return out


def find_local_minima(ratios: np.ndarray, curve: np.ndarray, top_k: int = 8) -> list[dict]:
    mins = []
    for i in range(2, len(curve) - 2):
        if curve[i] < curve[i - 1] and curve[i] < curve[i + 1] and curve[i] < curve[i - 2] and curve[i] < curve[i + 2]:
            # Prominence vs local neighborhood
            left_max = float(np.max(curve[max(0, i - 25) : i]))
            right_max = float(np.max(curve[i + 1 : min(len(curve), i + 26)]))
            prom = min(left_max, right_max) - float(curve[i])
            if prom > 0.03:
                mins.append({"ratio": round(float(ratios[i]), 4), "cents": round(cents(float(ratios[i])), 1), "dissonance": round(float(curve[i]), 4), "prominence": round(prom, 4)})
    mins.sort(key=lambda x: -x["prominence"])
    return mins[:top_k]


def synth_chord(freqs: list[float], partials: np.ndarray, amps: np.ndarray, dur: float = 2.0, sr: int = SR) -> np.ndarray:
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float64) / sr
    sig = np.zeros(n, dtype=np.float64)
    for f in freqs:
        for p, a in zip(partials, amps):
            if f * p < sr * 0.42:
                sig += a * np.sin(2.0 * np.pi * f * p * t)
    # Smooth cosine attack (40ms) and release (220ms)
    att = int(0.04 * sr)
    rel = int(0.22 * sr)
    env = np.ones(n, dtype=np.float64)
    env[:att] = 0.5 * (1.0 - np.cos(np.pi * np.arange(att) / att))
    env[-rel:] = 0.5 * (1.0 + np.cos(np.pi * np.arange(rel) / rel))
    # Gentle exponential decay so it feels musical like an electric piano / organ
    env *= np.exp(-0.55 * t)
    sig *= env
    mx = np.max(np.abs(sig))
    if mx > 0:
        sig = 0.78 * sig / mx
    return sig


def write_wav(path: Path, audio: np.ndarray, sr: int = SR) -> None:
    pcm = np.clip(audio * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def main():
    print("1. Scanning N-EDO Diophantine tuning errors (N = 5..72)...")
    edo_rows = scan_edos()
    p5 = pareto_edos(edo_rows, "rms_5limit_c")
    p7 = pareto_edos(edo_rows, "rms_7limit_c")
    print("   5-limit Pareto EDOs:", [(r["N"], r["rms_5limit_c"]) for r in p5])
    print("   7-limit Pareto EDOs:", [(r["N"], r["rms_7limit_c"]) for r in p7])

    print("2. Computing Plomp-Levelt dissonance landscapes across 3 timbres...")
    ratios = np.linspace(1.0, 3.05, 1600)
    harm_p = np.arange(1, 9, dtype=np.float64)
    harm_a = 0.88 ** np.arange(len(harm_p))

    odd_p = np.array([1, 3, 5, 7, 9, 11], dtype=np.float64)
    odd_a = 0.84 ** np.arange(len(odd_p))

    stretch_alpha = 1.12
    bell_p = np.arange(1, 8, dtype=np.float64) ** stretch_alpha
    bell_a = 0.86 ** np.arange(len(bell_p))

    d_harm = dissonance_curve(harm_p, harm_a, ratios)
    d_odd = dissonance_curve(odd_p, odd_a, ratios)
    d_bell = dissonance_curve(bell_p, bell_a, ratios)

    mins_harm = find_local_minima(ratios, d_harm, 9)
    mins_odd = find_local_minima(ratios, d_odd, 9)
    mins_bell = find_local_minima(ratios, d_bell, 9)

    print("   Harmonic top consonance wells:", [m["ratio"] for m in mins_harm[:6]])
    print("   Odd-harmonic (BP) top wells:  ", [m["ratio"] for m in mins_odd[:6]])
    print("   Stretched bell top wells:     ", [m["ratio"] for m in mins_bell[:6]])

    # Plot 1: N-EDO Diophantine Magic Numbers
    fig, axes = plt.subplots(1, 2, figsize=(15, 5.2), dpi=160)
    fig.patch.set_facecolor("#0f1117")
    Ns = np.array([r["N"] for r in edo_rows])
    r5 = np.array([r["rms_5limit_c"] for r in edo_rows])
    r7 = np.array([r["rms_7limit_c"] for r in edo_rows])

    for ax, vals, front, title, col in [
        (axes[0], r5, p5, "5-Limit Tuning Error (Pure 3/2 Fifth + 5/4 Major Third)", "#58a6ff"),
        (axes[1], r7, p7, "7-Limit Tuning Error (Adding Harmonic Seventh 7/4)", "#d2a8ff"),
    ]:
        ax.set_facecolor("#161b22")
        ax.semilogy(Ns, vals, "o-", color="#484f58", ms=4, lw=1.0, alpha=0.8, label="All N-EDOs (5..72)")
        fn = [r["N"] for r in front]
        fv = [r["rms_5limit_c" if "5-Limit" in title else "rms_7limit_c"] for r in front]
        ax.semilogy(fn, fv, "o-", color=col, ms=7.5, lw=2.2, label="Diophantine Pareto Frontier")
        for x, y in zip(fn, fv):
            if x in (5, 7, 12, 19, 22, 31, 41, 53, 72):
                ax.annotate(f"{x}-EDO\n({y:.1f}¢)", (x, y), textcoords="offset points", xytext=(4, -18 if x != 19 else 10), color="#f0f6fc", fontsize=8.3, fontweight="bold")
        ax.axhline(5.0, color="#7ee787", ls="--", lw=1.1, alpha=0.7, label="~5¢ human pitch-JND threshold")
        ax.set_xlabel("Equal Divisions of the Octave (N-EDO)", color="#e6edf3", fontsize=10)
        ax.set_ylabel("RMS Error from Just Intonation [cents, log]", color="#e6edf3", fontsize=10)
        ax.set_title(title, color="#f0f6fc", fontweight="bold", fontsize=10.5)
        ax.tick_params(colors="#c9d1d9")
        for sp in ax.spines.values():
            sp.set_color("#30363d")
        ax.legend(facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.5, loc="upper right")
    fig.suptitle("Why 12-Tone Music Exists — And Why 19, 31, and 53 Are Even Deeper Diophantine Resonances", color="white", fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(OUT / "edo_diophantine_frontier.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    # Plot 2: Plomp-Levelt Dissonance Landscapes across 3 timbres
    fig, axes = plt.subplots(3, 1, figsize=(14.5, 9.8), dpi=160, sharex=True)
    fig.patch.set_facecolor("#0f1117")
    configs = [
        (axes[0], d_harm, "#58a6ff", "A. Standard Harmonic Timbre (1, 2, 3, ..., 8) — Classic Western Intervals & Octave 2:1",
         [(6/5, "6:5\nm3"), (5/4, "5:4\nM3"), (4/3, "4:3\nP4"), (3/2, "3:2\nP5"), (5/3, "5:3\nM6"), (2.0, "2:1\nOctave"), (3.0, "3:1")]),
        (axes[1], d_odd, "#7ee787", "B. Odd-Harmonic Timbre (1, 3, 5, 7, 9, 11) — Octave 2:1 Vanishes! Bohlen-Pierce 3:1 Tritave Emerges",
         [(7/5, "7:5"), (5/3, "5:3"), (9/5, "9:5"), (2.0, "2:1\n(NO WELL!)"), (7/3, "7:3"), (3.0, "3:1\nTritave")]),
        (axes[2], d_bell, "#ffa657", f"C. Stretched Inharmonic Bell Timbre (k^{stretch_alpha}) — Octave Warps from 2.00 to 2^{stretch_alpha} = {2**stretch_alpha:.3f}!",
         [(1.5**stretch_alpha, f"1.5^{stretch_alpha}\n({1.5**stretch_alpha:.2f})"), (2.0, "2:1\n(DISSONANT!)"), (2.0**stretch_alpha, f"2^{stretch_alpha}\n({2**stretch_alpha:.2f})"), (3.0**stretch_alpha, f"3^{stretch_alpha}")]),
    ]
    for ax, curve, col, title, marks in configs:
        ax.set_facecolor("#161b22")
        ax.plot(ratios, curve, color=col, lw=2.0)
        ax.fill_between(ratios, curve.min(), curve, color=col, alpha=0.12)
        for rx, lbl in marks:
            if rx <= ratios[-1]:
                yv = float(np.interp(rx, ratios, curve))
                is_warn = "NO WELL" in lbl or "DISSONANT" in lbl
                mc = "#ff7b72" if is_warn else "#f0f6fc"
                ax.axvline(rx, color=mc, ls=":" if not is_warn else "--", lw=1.1, alpha=0.7)
                ax.scatter([rx], [yv], color=mc, s=36, zorder=5)
                ax.annotate(lbl, (rx, yv), textcoords="offset points", xytext=(4, 14 if is_warn else -26), color=mc, fontsize=8.3, fontweight="bold")
        ax.set_ylabel("Sensory Dissonance", color="#e6edf3", fontsize=9.5)
        ax.set_title(title, color="#f0f6fc", fontweight="bold", fontsize=10.5, loc="left")
        ax.tick_params(colors="#c9d1d9")
        for sp in ax.spines.values():
            sp.set_color("#30363d")
    axes[-1].set_xlabel("Frequency Ratio (f₂ / f₁) across Octave & Tritave [1.0 → 3.05]", color="#e6edf3", fontsize=10.5)
    fig.suptitle("Timbre Dictates Harmony: Plomp-Levelt Dissonance Curves Generate Western, Bohlen-Pierce, and Alien Scales", color="white", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT / "dissonance_landscapes.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    # 3. Synthesize real playable WAV audio files!
    print("3. Synthesizing playable 44.1 kHz WAV demonstrations...")
    f0 = 261.6256  # Middle C4
    gap = np.zeros(int(0.45 * SR), dtype=np.float64)

    # Audio 1: Major triad tuning comparison (JI -> 12-EDO -> 19-EDO -> 31-EDO -> 11-EDO)
    triads = [
        ("Just Intonation (4:5:6)", [1.0, 5 / 4, 3 / 2, 2.0]),
        ("12-EDO (Standard Piano)", [1.0, 2 ** (4 / 12), 2 ** (7 / 12), 2.0]),
        ("19-EDO", [1.0, 2 ** (6 / 19), 2 ** (11 / 19), 2.0]),
        ("31-EDO (Near-Pure Meantone)", [1.0, 2 ** (10 / 31), 2 ** (18 / 31), 2.0]),
        ("11-EDO (Cursed Non-Magic)", [1.0, 2 ** (4 / 11), 2 ** (6 / 11), 2.0]),
    ]
    a1_chunks = []
    for _, rs in triads:
        a1_chunks.append(synth_chord([f0 * r for r in rs], harm_p, harm_a, dur=2.1))
        a1_chunks.append(gap)
    write_wav(OUT / "01_triad_comparison.wav", np.concatenate(a1_chunks))

    # Audio 2: Bohlen-Pierce 13-step tritave chorale on matched odd-harmonic timbre (no octaves!)
    # BP step k -> 3^(k/13). Classic BP "lambda" consonant chords: {0, 6, 10, 13}, {2, 6, 9, 13}, {3, 7, 10, 15}, {0, 6, 10, 13}
    bp_prog = [[0, 6, 10, 13], [2, 6, 9, 13], [3, 7, 10, 15], [4, 7, 11, 16], [0, 6, 10, 13]]
    a2_chunks = []
    for chord_steps in bp_prog:
        fs = [220.0 * (3.0 ** (k / 13.0)) for k in chord_steps]
        a2_chunks.append(synth_chord(fs, odd_p, odd_a, dur=2.2))
        a2_chunks.append(np.zeros(int(0.18 * SR)))
    write_wav(OUT / "02_bohlen_pierce_alien_chorale.wav", np.concatenate(a2_chunks))

    # Audio 3: Stretched timbre illusion — standard 2:1 triad on bell timbre (beating!) vs matched k^1.12 triad (locks in!)
    std_on_bell = synth_chord([f0 * 1.0, f0 * 1.25, f0 * 1.5, f0 * 2.0], bell_p, bell_a, dur=2.6)
    matched_on_bell = synth_chord([f0 * 1.0, f0 * (1.25 ** stretch_alpha), f0 * (1.5 ** stretch_alpha), f0 * (2.0 ** stretch_alpha)], bell_p, bell_a, dur=2.6)
    write_wav(OUT / "03_stretched_timbre_illusion.wav", np.concatenate([std_on_bell, gap, matched_on_bell, gap, std_on_bell, gap, matched_on_bell]))

    # Compare dissonance score of standard 2:1 chord vs stretched chord on bell timbre
    d_std_bell = sethares_dissonance(
        np.concatenate([f0 * r * bell_p for r in [1.0, 1.5, 2.0]]),
        np.concatenate([bell_a for _ in range(3)]),
    )
    d_match_bell = sethares_dissonance(
        np.concatenate([f0 * (r ** stretch_alpha) * bell_p for r in [1.0, 1.5, 2.0]]),
        np.concatenate([bell_a for _ in range(3)]),
    )

    res = {
        "pareto_5limit_edos": p5,
        "pareto_7limit_edos": p7,
        "key_edos": {str(r["N"]): r for r in edo_rows if r["N"] in (11, 12, 19, 22, 31, 41, 53)},
        "dissonance_minima": {"harmonic": mins_harm, "odd_harmonic_bp": mins_odd, "stretched_bell": mins_bell},
        "bell_illusion_dissonance": {
            "standard_1_1.5_2_on_bell": round(d_std_bell, 4),
            "matched_stretched_on_bell": round(d_match_bell, 4),
            "reduction_pct": round((1.0 - d_match_bell / d_std_bell) * 100, 1),
        },
        "audio_files": [
            "01_triad_comparison.wav",
            "02_bohlen_pierce_alien_chorale.wav",
            "03_stretched_timbre_illusion.wav",
        ],
    }
    (OUT / "results.json").write_text(json.dumps(res, indent=2) + "\n")
    print(f"Done Lab 3! Bell illusion dissonance drop: {d_std_bell:.3f} -> {d_match_bell:.3f} ({res['bell_illusion_dissonance']['reduction_pct']}%)")


if __name__ == "__main__":
    main()
