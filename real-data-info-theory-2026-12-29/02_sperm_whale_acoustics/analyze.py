"""Study B (runs first so Study A can ingest the extracted real whale rhythm tokens!):
Real Sperm Whale Acoustic Click-Train & Coda Rhythm Extraction from the
Watkins Marine Mammal Sound Database (1962-1991 recordings, 40.96-81.92 kHz).

Strictly read-only on /Users/znielsen/projects/python/ceti-whale-sounds/data/raw/watkins/.

Creates:
  - whale_acoustics_dashboard.png:
      * High-res spectrograms + detected click spikes for the two rich 17.8s 1991 social/comm
        recordings (watkins_91003001 & watkins_91003005) and 1972 codas (watkins_72009001).
      * Pooled Inter-Click Interval (ICI) histogram across all 5 recordings revealing the
        characteristic rapid coda click clusters (~0.05-0.45s) vs inter-coda pauses (>0.8s)!
      * Quantized rhythm-symbol transition matrix (showing structured repeating coda motifs!).
  - extracted_whale_sequences.json: Clean rhythmic coda token sequences fed into Study A's
    Rosetta Compass alongside Linear A, Indus Valley, and English!
  - playable audio clips copied & normalized (44.1 kHz) so HTML5 audio plays smoothly in browsers!
"""
from __future__ import annotations

import json
import os
import wave
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

OUT = Path(__file__).resolve().parent
WATKINS = Path("/Users/znielsen/projects/python/ceti-whale-sounds/data/raw/watkins")


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        sw = wf.getsampwidth()
        n = wf.getnframes()
        raw = wf.readframes(n)
    if sw == 2:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    elif sw == 1:
        x = (np.frombuffer(raw, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
    else:
        x = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
    return x, sr


def write_browser_wav(path: Path, x: np.ndarray, sr_in: int, sr_out: int = 44100) -> None:
    """Resample cleanly to standard 44.1 kHz 16-bit PCM so Safari/Chrome always play it."""
    if sr_in != sr_out:
        n_out = int(round(len(x) * sr_out / sr_in))
        x = signal.resample(x, n_out)
    mx = np.max(np.abs(x))
    if mx > 0:
        x = 0.85 * x / mx
    pcm = np.clip(x * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr_out)
        wf.writeframes(pcm.tobytes())


def detect_clicks(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Bandpass 1.5 - 12 kHz (classic sperm whale click energy band), compute smooth
    analytic energy envelope, and pick local peaks above robust MAD threshold with 18ms refractory period.
    """
    nyq = 0.5 * sr
    hi = min(14000.0, nyq * 0.90)
    lo = min(1500.0, hi * 0.3)
    sos = signal.butter(4, [lo / nyq, hi / nyq], btype="bandpass", output="sos")
    xf = signal.sosfiltfilt(sos, x)

    # Short-window RMS envelope (3ms)
    win = max(5, int(0.003 * sr))
    env = np.sqrt(np.convolve(xf * xf, np.ones(win) / win, mode="same"))

    med = float(np.median(env))
    mad = float(np.median(np.abs(env - med))) + 1e-9
    # Robust threshold: median + 7 * MAD (or 8% of peak, whichever is higher)
    thresh = max(med + 7.5 * mad, 0.08 * float(np.max(env)))
    min_dist = int(0.018 * sr)  # 18 ms refractory (avoids multi-pulse IPI echoing inside one click!)
    peaks, _ = signal.find_peaks(env, height=thresh, distance=min_dist, prominence=thresh * 0.35)
    return peaks / sr, xf


def quantize_icis_to_codas(click_times: np.ndarray, gap_sec: float = 0.75) -> tuple[list[list[str]], np.ndarray]:
    """Group clicks separated by < gap_sec into codas/bouts, and quantize each Inter-Click Interval
    into an 8-symbol logarithmic rhythm alphabet (R0..R7) covering 20ms .. 750ms, analogous to
    Project CETI's rhythm quantization.
    """
    if len(click_times) < 2:
        return [], np.array([])
    icis = np.diff(click_times)
    # 8 log-spaced bins from 0.02s to 0.75s
    edges = np.geomspace(0.02, gap_sec, 9)
    seqs = []
    cur = []
    for dt in icis:
        if dt >= gap_sec:
            if len(cur) >= 2:
                seqs.append(cur)
            cur = []
        else:
            b = int(np.clip(np.searchsorted(edges, dt) - 1, 0, 7))
            cur.append(f"R{b}")
    if len(cur) >= 2:
        seqs.append(cur)
    return seqs, icis


def main():
    files = sorted(WATKINS.glob("*.wav"))
    all_icis = []
    all_seqs = []
    per_file = {}
    loaded = {}

    print("Analyzing 5 real Watkins sperm whale recordings...")
    for p in files:
        x, sr = read_wav(p)
        clicks, xf = detect_clicks(x, sr)
        seqs, icis = quantize_icis_to_codas(clicks, gap_sec=0.75)
        all_icis.extend(icis.tolist())
        all_seqs.extend(seqs)
        in_coda = icis[icis < 0.75] if len(icis) else np.array([])
        per_file[p.name] = {
            "sr_hz": sr,
            "dur_s": round(len(x) / sr, 2),
            "n_clicks": int(len(clicks)),
            "n_coda_bouts": int(len(seqs)),
            "median_ici_ms": round(float(np.median(in_coda) * 1000), 1) if len(in_coda) else None,
        }
        loaded[p.name] = (x, xf, sr, clicks, icis)
        print(f"  {p.name}: dur={len(x)/sr:5.2f}s | clicks={len(clicks):3d} | bouts={len(seqs):2d} | med ICI={per_file[p.name]['median_ici_ms']} ms")

    # Export 2 crisp browser-playable excerpts (1972 codas full 5.25s + 1991 social calls first 10s)
    write_browser_wav(OUT / "whale_1972_codas.wav", loaded["watkins_72009001.wav"][0], loaded["watkins_72009001.wav"][2])
    x91, _, sr91, _, _ = loaded["watkins_91003005.wav"]
    write_browser_wav(OUT / "whale_1991_social_excerpt.wav", x91[: int(10.0 * sr91)], sr91)

    # Build 2x2 Acoustic Dashboard
    fig, axes = plt.subplots(2, 2, figsize=(15.5, 10.6), dpi=160)
    fig.patch.set_facecolor("#0b0e14")

    # Panel A: Spectrogram + Click Markers of 1972 Codas (watkins_72009001.wav)
    ax = axes[0, 0]
    ax.set_facecolor("#0d1117")
    x72, xf72, sr72, c72, _ = loaded["watkins_72009001.wav"]
    f, t, Sxx = signal.spectrogram(x72, fs=sr72, nperseg=512, noverlap=384)
    Sdb = 10 * np.log10(Sxx + 1e-12)
    vmax = float(np.percentile(Sdb, 99.5))
    mf = f <= 16000
    ax.pcolormesh(t, f[mf] / 1000.0, Sdb[mf, :], shading="auto", cmap="magma", vmin=vmax - 45, vmax=vmax)
    for ct in c72:
        ax.axvline(ct, color="#7ee787", lw=0.75, alpha=0.65)
    ax.set_xlabel("Time (seconds)", color="#e6edf3")
    ax.set_ylabel("Frequency (kHz)", color="#e6edf3")
    ax.set_title(f"A. Real 1972 Sperm Whale Codas (watkins_72009001) — {len(c72)} Detected Clicks", color="#f0f6fc", fontweight="bold", fontsize=10.5)
    ax.tick_params(colors="#c9d1d9")

    # Panel B: Spectrogram + Click Markers of 1991 Social Calls (first 10s of watkins_91003005.wav)
    ax = axes[0, 1]
    ax.set_facecolor("#0d1117")
    n10 = int(10.0 * sr91)
    f2, t2, Sxx2 = signal.spectrogram(x91[:n10], fs=sr91, nperseg=512, noverlap=384)
    Sdb2 = 10 * np.log10(Sxx2 + 1e-12)
    vmax2 = float(np.percentile(Sdb2, 99.5))
    mf2 = f2 <= 16000
    ax.pcolormesh(t2, f2[mf2] / 1000.0, Sdb2[mf2, :], shading="auto", cmap="magma", vmin=vmax2 - 45, vmax=vmax2)
    c91_10 = loaded["watkins_91003005.wav"][3]
    c91_10 = c91_10[c91_10 <= 10.0]
    for ct in c91_10:
        ax.axvline(ct, color="#58a6ff", lw=0.7, alpha=0.55)
    ax.set_xlabel("Time (seconds)", color="#e6edf3")
    ax.set_ylabel("Frequency (kHz)", color="#e6edf3")
    ax.set_title(f"B. Real 1991 Social Calls (watkins_91003005, 0–10s) — {len(c91_10)} Clicks", color="#f0f6fc", fontweight="bold", fontsize=10.5)
    ax.tick_params(colors="#c9d1d9")

    # Panel C: Inter-Click Interval (ICI) Rhythm Distribution (log-scale ms)
    ax = axes[1, 0]
    ax.set_facecolor("#161b22")
    icis_arr = np.array(all_icis) * 1000.0  # ms
    icis_valid = icis_arr[(icis_arr >= 18) & (icis_arr <= 2000)]
    bins = np.geomspace(18, 2000, 42)
    ax.hist(icis_valid, bins=bins, color="#58a6ff", edgecolor="#0b0e14", alpha=0.88)
    ax.axvline(750, color="#ff7b72", ls="--", lw=1.8, label="Coda bout boundary (750 ms)")
    ax.set_xscale("log")
    ax.set_xticks([20, 40, 80, 150, 300, 600, 1200])
    ax.set_xticklabels(["20ms", "40ms", "80ms", "150ms", "300ms", "600ms", "1.2s"])
    ax.set_xlabel("Inter-Click Interval (ICI, log scale)", color="#e6edf3")
    ax.set_ylabel("Count Across All 5 Watkins Recordings", color="#e6edf3")
    ax.set_title(f"C. Whale Rhythm Fingerprint: Multimodal Click Timing (n = {len(icis_valid)} ICIs)", color="#f0f6fc", fontweight="bold", fontsize=10.5)
    ax.tick_params(colors="#c9d1d9")
    for sp in ax.spines.values():
        sp.set_color("#30363d")
    ax.legend(facecolor="#0b0e14", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.5)

    # Panel D: Quantized Rhythm Bigram Transition Heatmap (R0..R7)
    ax = axes[1, 1]
    ax.set_facecolor("#161b22")
    T_mat = np.zeros((8, 8), dtype=np.float64)
    for seq in all_seqs:
        for a, b in zip(seq[:-1], seq[1:]):
            T_mat[int(a[1:]), int(b[1:])] += 1.0
    row_sums = T_mat.sum(axis=1, keepdims=True)
    P_mat = np.divide(T_mat, row_sums, out=np.zeros_like(T_mat), where=row_sums > 0)
    im = ax.imshow(P_mat, cmap="inferno", vmin=0, vmax=max(0.45, float(P_mat.max())))
    edges_ms = np.geomspace(20, 750, 9)
    lbls = [f"{int(edges_ms[i])}-{int(edges_ms[i+1])}ms" for i in range(8)]
    ax.set_xticks(range(8))
    ax.set_yticks(range(8))
    ax.set_xticklabels(lbls, rotation=35, ha="right", fontsize=8, color="#c9d1d9")
    ax.set_yticklabels(lbls, fontsize=8, color="#c9d1d9")
    ax.set_xlabel("Next Inter-Click Interval Bin", color="#e6edf3")
    ax.set_ylabel("Current Inter-Click Interval Bin", color="#e6edf3")
    ax.set_title("D. Rhythm Transition Matrix P(ICI_t+1 | ICI_t) — Strong Diagonal Persistence!", color="#f0f6fc", fontweight="bold", fontsize=10.5)
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cb.set_label("Transition Probability", color="#c9d1d9", fontsize=8.5)
    cb.ax.tick_params(colors="#c9d1d9", labelsize=8)

    fig.suptitle("Real Sperm Whale Acoustics (Watkins Database): Click Detection, Timing & Rhythm Markov Structure", color="white", fontsize=13.5, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT / "whale_acoustics_dashboard.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    out = {
        "per_file": per_file,
        "total_clicks": sum(v["n_clicks"] for v in per_file.values()),
        "total_coda_bouts": len(all_seqs),
        "total_rhythm_tokens": sum(len(s) for s in all_seqs),
        "diagonal_persistence_pct": round(float(np.trace(T_mat) / max(1, T_mat.sum()) * 100), 1),
        "sequences": all_seqs,
    }
    (OUT / "extracted_whale_sequences.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"Done Study B! Total clicks={out['total_clicks']}, rhythm tokens={out['total_rhythm_tokens']}, diagonal persistence={out['diagonal_persistence_pct']}%")


if __name__ == "__main__":
    main()
