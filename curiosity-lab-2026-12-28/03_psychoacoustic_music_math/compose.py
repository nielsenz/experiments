"""Lab 3 Extension: Generative Microtonal Compositions + Acoustic Spectrogram Proofs.

Creates:
  1. 04_31edo_harmonic_seventh_ambient.wav:
     A lush 4-chord ambient progression built on the 'forbidden' 4:5:6:7 harmonic seventh
     chord (which Western 12-tone pianos miss by 31 cents, forcing it to sound tense!).
     First plays the full 4-chord phrase in silky 31-EDO (only 1.1 cents off pure 7:4!),
     then immediately replays the exact same chords in standard 12-EDO so your ears hear
     the harmonic seventh suddenly wobble and turn tense!
  2. 05_shepard_infinite_ascent.wav:
     The Shepard-Risset acoustic illusion: 12 smooth steps climbing upward endlessly in a
     seamless loop that never actually gets higher in pitch!
  3. acoustic_illusions_spectrogram.png:
     Visual proof of TWO auditory phenomena side by side:
       - Left: Acoustic beating waveform of a 12-EDO major third (beating at ~13.7 Hz!) vs
         a near-pure 31-EDO / Just Intonation major third (smooth silk, ~0 Hz wobble).
       - Right: Spectrogram of the Shepard-Risset infinite staircase showing octave-spaced
         harmonics rising continuously inside a fixed bell-shaped loudness window!
"""
from __future__ import annotations

import os
import wave
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

OUT = Path(__file__).resolve().parent
SR = 44100


def write_wav(path: Path, audio: np.ndarray, sr: int = SR) -> None:
    mx = np.max(np.abs(audio))
    if mx > 0:
        audio = 0.80 * audio / mx
    pcm = np.clip(audio * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def warm_pad_chord(freqs: list[float], dur: float = 3.0) -> np.ndarray:
    """Warm organ/glass-pad timbre (rich harmonic spectrum with gentle lowpass rolloff + subtle chorus)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.zeros(n, dtype=np.float64)
    partials = np.arange(1, 9, dtype=np.float64)
    amps = np.array([1.0, 0.55, 0.38, 0.25, 0.18, 0.12, 0.08, 0.05])
    for f in freqs:
        for p, a in zip(partials, amps):
            if f * p < SR * 0.40:
                sig += a * np.sin(2.0 * np.pi * f * p * t)
    # Soft swell attack (160ms) and lush release (450ms)
    att = int(0.16 * SR)
    rel = int(0.45 * SR)
    env = np.ones(n, dtype=np.float64)
    env[:att] = 0.5 * (1.0 - np.cos(np.pi * np.arange(att) / att))
    env[-rel:] = 0.5 * (1.0 + np.cos(np.pi * np.arange(rel) / rel))
    env *= np.exp(-0.22 * t)
    return sig * env


def compose_31edo_vs_12edo() -> None:
    print("1. Composing 04_31edo_harmonic_seventh_ambient.wav (31-EDO vs 12-EDO 4:5:6:7 chords)...")
    # In 31-EDO: root=0, M3=10 (+387.1c vs 386.3c), P5=18 (+696.8c vs 702.0c), H7=25 (+967.7c vs 968.8c!)
    # Progression of roots in 31-EDO steps: I (0) -> IV (13) -> bVII (25) -> V (18) -> I (0)
    f_base = 196.0  # G3 (warm mid-low register where 4:5:6:7 blooms!)
    roots_31 = [0, 13, 25, 18, 0]
    chord_31 = [0, 10, 18, 25, 31]

    # Exact matching roots & dominant-7th voicing in 12-EDO: I (0) -> IV (5) -> bVII (10) -> V (7) -> I (0)
    roots_12 = [0, 5, 10, 7, 0]
    chord_12 = [0, 4, 7, 10, 12]

    chunks = []
    # Part 1: 31-EDO (silky pure 4:5:6:7 chords!)
    for r in roots_31:
        fs = [f_base * (2.0 ** ((r + s) / 31.0)) for s in chord_31]
        chunks.append(warm_pad_chord(fs, dur=2.6))
    # Clear 1.0s silence gap before A/B replay in 12-EDO
    chunks.append(np.zeros(int(1.0 * SR)))
    # Part 2: 12-EDO (exact same chords, now with 31-cent-sharp 7th & 14-cent-sharp 3rd!)
    for r in roots_12:
        fs = [f_base * (2.0 ** ((r + s) / 12.0)) for s in chord_12]
        chunks.append(warm_pad_chord(fs, dur=2.6))

    write_wav(OUT / "04_31edo_harmonic_seventh_ambient.wav", np.concatenate(chunks))
    print("   Saved 04_31edo_harmonic_seventh_ambient.wav")


def compose_shepard_risset() -> np.ndarray:
    print("2. Synthesizing 05_shepard_infinite_ascent.wav (continuous Shepard-Risset glissando)...")
    # Smooth continuous upward glissando looping seamlessly every 6.0 seconds (3 full cycles = 18s)
    cycle_dur = 6.0
    n_cycles = 3
    dur = cycle_dur * n_cycles
    t = np.arange(int(dur * SR), dtype=np.float64) / SR

    # 8 octave-spaced voices sliding upward at 1 octave per cycle_dur, wrapped modulo 8 octaves
    # Gaussian spectral envelope centered at log2(f_center = 440 Hz), width sigma = 1.35 octaves
    log2_fc = np.log2(440.0)
    sigma = 1.35
    sig = np.zeros_like(t)
    # Use continuous phase integration for click-free smooth pitch glide!
    # At time t, voice k has log2_f(t) = log2_fmin + ((k + t/cycle_dur) mod 8)
    # Even cleaner: discrete voices that glide from f_min (27.5 Hz) to f_max (27.5 * 2^8 = 7040 Hz)
    # and wrap when Gaussian weight is ~0 (at +/- 4 octaves, exp(-0.5*(4/1.35)^2) = 0.012 -> zero click!)
    f_min = 27.5
    rate = 1.0 / cycle_dur  # octaves per second
    for k in range(8):
        # Position in octaves above f_min, wrapped in [0, 8)
        u = (k + rate * t) % 8.0
        f = f_min * (2.0 ** u)
        # Integrate instantaneous frequency to phase cleanly
        phase = 2.0 * np.pi * np.cumsum(f) / SR
        # Smooth bell envelope in log-frequency space
        w = np.exp(-0.5 * ((np.log2(f) - log2_fc) / sigma) ** 2)
        # Extra smooth cosine taper at wrap edges u near 0 and 8 so zero click
        edge = np.sin(np.pi * u / 8.0) ** 2
        sig += w * edge * np.sin(phase)

    # Gentle fade in/out at very start and end of the 18s clip
    fade = int(0.3 * SR)
    sig[:fade] *= np.linspace(0, 1, fade)
    sig[-fade:] *= np.linspace(1, 0, fade)
    write_wav(OUT / "05_shepard_infinite_ascent.wav", sig)
    print("   Saved 05_shepard_infinite_ascent.wav")
    return sig


def plot_acoustic_proofs(shep_sig: np.ndarray) -> None:
    print("3. Rendering acoustic_illusions_spectrogram.png (beating waveform + Shepard spiral)...")
    fig, axes = plt.subplots(1, 2, figsize=(15.2, 5.6), dpi=160)
    fig.patch.set_facecolor("#0f1117")

    # Left Panel: Acoustic beating in a Major Third (4th partial of C4 vs 5th partial of E4!)
    # Actually: 5th partial of C4 (5 * 261.63 = 1308.15 Hz) beats against 4th partial of E4!
    # In Just Intonation: E4 = 1.25 * 261.63 -> 4 * E4 = 1308.15 Hz (0.0 Hz beating!)
    # In 31-EDO: E4 = 2^(10/31) * 261.63 -> 4 * E4 = 1308.73 Hz (0.6 Hz gentle shimmer!)
    # In 12-EDO: E4 = 2^(4/12) * 261.63 -> 4 * E4 = 1318.51 Hz (10.4 Hz audible roughness!)
    ax = axes[0]
    ax.set_facecolor("#161b22")
    f_c = 261.6256
    t_ms = np.linspace(0, 0.35, 4000)  # 350 ms window
    # Look at the interfering upper partials (5*C + 4*E) so the beating envelope is crystal clear
    w_ji = np.sin(2 * np.pi * (5 * f_c) * t_ms) + np.sin(2 * np.pi * (4 * f_c * 1.25) * t_ms)
    w_31 = np.sin(2 * np.pi * (5 * f_c) * t_ms) + np.sin(2 * np.pi * (4 * f_c * (2 ** (10 / 31))) * t_ms)
    w_12 = np.sin(2 * np.pi * (5 * f_c) * t_ms) + np.sin(2 * np.pi * (4 * f_c * (2 ** (4 / 12))) * t_ms)

    # Extract smooth Hilbert amplitude envelopes
    env_ji = np.abs(signal.hilbert(w_ji))
    env_31 = np.abs(signal.hilbert(w_31))
    env_12 = np.abs(signal.hilbert(w_12))

    ax.plot(t_ms * 1000, env_ji, color="#7ee787", lw=2.6, label="Just Intonation 5:4 — 0.0 Hz beat (pure silk)")
    ax.plot(t_ms * 1000, env_31, color="#58a6ff", lw=2.4, ls="--", label="31-EDO Major 3rd — 0.6 Hz gentle shimmer")
    ax.plot(t_ms * 1000, env_12, color="#ff7b72", lw=2.4, label="12-EDO Piano Major 3rd — 10.4 Hz rough beating!")
    ax.fill_between(t_ms * 1000, 0, env_12, color="#ff7b72", alpha=0.14)
    ax.set_xlabel("Time (milliseconds)", color="#e6edf3", fontsize=10)
    ax.set_ylabel("Overlapping Overtone Amplitude (5×C4 + 4×E4)", color="#e6edf3", fontsize=10)
    ax.set_title("A. Why 31-EDO Sounds Cleaner Than a Piano: Overtone Beating", color="#f0f6fc", fontweight="bold", fontsize=10.5)
    ax.set_ylim(0, 2.35)
    ax.tick_params(colors="#c9d1d9")
    for sp in ax.spines.values():
        sp.set_color("#30363d")
    ax.legend(facecolor="#0f1117", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=8.5, loc="lower left")

    # Right Panel: Spectrogram of the Shepard-Risset Infinite Ascent
    ax = axes[1]
    ax.set_facecolor("#161b22")
    f_spec, t_spec, Sxx = signal.spectrogram(shep_sig, fs=SR, nperseg=4096, noverlap=3584)
    Sxx_db = 10.0 * np.log10(Sxx + 1e-12)
    vmax = float(np.percentile(Sxx_db, 99.5))
    mask_f = (f_spec >= 50) & (f_spec <= 3600)
    im = ax.pcolormesh(t_spec, f_spec[mask_f], Sxx_db[mask_f, :], shading="auto", cmap="magma", vmin=vmax - 48, vmax=vmax)
    ax.set_yscale("log")
    ax.set_yticks([65, 130, 262, 440, 880, 1760, 3520])
    ax.set_yticklabels(["65 Hz", "130 Hz", "262 (C4)", "440 (A4)", "880 Hz", "1.76 kHz", "3.52 kHz"])
    ax.set_xlabel("Time (seconds) — 3 Identical Loops", color="#e6edf3", fontsize=10)
    ax.set_ylabel("Frequency (log scale)", color="#e6edf3", fontsize=10)
    ax.set_title("B. Shepard-Risset Illusion: Endless Rising Barber-Pole Spectrogram", color="#f0f6fc", fontweight="bold", fontsize=10.5)
    ax.tick_params(colors="#c9d1d9")
    for sp in ax.spines.values():
        sp.set_color("#30363d")
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cb.set_label("Power (dB)", color="#c9d1d9", fontsize=8.5)
    cb.ax.tick_params(colors="#c9d1d9", labelsize=8)

    fig.suptitle("Psychoacoustic Proofs: Overtone Beating & The Infinite Shepard Staircase", color="white", fontsize=13.5, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(OUT / "acoustic_illusions_spectrogram.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    print("   Saved acoustic_illusions_spectrogram.png")


if __name__ == "__main__":
    compose_31edo_vs_12edo()
    shep = compose_shepard_risset()
    plot_acoustic_proofs(shep)
    print("Done Lab 3 Extension!")
