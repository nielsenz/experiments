# Curiosity Lab — Five Non-Hockey Computational Explorations (Dec 28–29, 2026)

> **Quickest way to explore everything (live GIFs + clickable audio players + plain-English explainers):**
> ```sh
> open /Users/znielsen/projects/python/experiments/curiosity-lab-2026-12-28/index.html
> ```

A self-contained, zero-impact sandbox of five mathematical, physical, musical, and game-theoretic explorations — every script runs locally in Python (`numpy`, `scipy`, `matplotlib`, `PIL`, stdlib `wave`) and produces reproducible JSON data, publication-grade visualizations, animated GIFs, and playable audio.

---

## Lab 1: Gray-Scott Reaction-Diffusion — Topological Phase Space & Self-Replication
**Folder:** [`01_gray_scott_emergence/`](01_gray_scott_emergence/) · **Scripts:** [`simulate.py`](01_gray_scott_emergence/simulate.py), [`animate.py`](01_gray_scott_emergence/animate.py) · **Data:** [`results.json`](01_gray_scott_emergence/results.json)  
**Visuals & GIFs:** [`living_phase_map.png`](01_gray_scott_emergence/living_phase_map.png) · [`mitosis_growth.gif`](01_gray_scott_emergence/mitosis_growth.gif) · [`spiral_chaos.gif`](01_gray_scott_emergence/spiral_chaos.gif) · [`phase_diagram.png`](01_gray_scott_emergence/phase_diagram.png) · [`morphogenesis_zoo.png`](01_gray_scott_emergence/morphogenesis_zoo.png) · [`mitosis_timelapse.png`](01_gray_scott_emergence/mitosis_timelapse.png)

Scanned 121 points of the `(F, k)` feed/kill parameter plane of the 2D Gray-Scott PDE (`∂u/∂t = D_u∇²u − uv² + F(1−u)`, `∂v/∂t = D_v∇²v + uv² − (F+k)v`) using a 9-point isotropic Laplacian, measuring spatial Shannon entropy, temporal activity `|Δv|`, dominant 2D FFT wavelength, and the **topological Euler characteristic** `χ = #components − #holes`:

- **Topological symmetry breaking:** Plotting `χ` across `(F, k)` reveals a razor-sharp **blue ribbon of negative Euler characteristic** (inverted dark holes punched into a bright sheet, reaching `χ = −99` at `F=0.050, k=0.060` and `χ = −87` at `F=0.032, k=0.056` on 144×144) running immediately parallel to a **crimson ribbon of positive `χ`** (discrete self-replicating mitosis spots, `χ = +113` to `+132`), with the zero-`χ` Turing labyrinth spine threading cleanly down the boundary between them.
- **Emergent mitosis from a single seed (`F=0.030, k=0.062`):** Starting from one central square perturbation, spots autonomously elongate, pinch in half, and proliferate radially: **`4` cells (`t=200`) → `8` (`t=800`) → `16` (`t=1600`) → `42` (`t=2800`) → `104` cells (`t=7000`)**.

---

## Lab 2: Prediction Market Ecology, Ergodicity Breaking & Kelly Shrinkage
**Folder:** [`02_prediction_market_ecology/`](02_prediction_market_ecology/) · **Script:** [`simulate.py`](02_prediction_market_ecology/simulate.py) · **Data:** [`results.json`](02_prediction_market_ecology/results.json)  
**Visual:** [`market_ecology_dashboard.png`](02_prediction_market_ecology/market_ecology_dashboard.png)

Built an agent-based Logarithmic Market Scoring Rule (LMSR) market simulator plus 10,000-universe sequential betting and 150,000-bet Bayesian shrinkage Monte Carlos:

- **Noise Subsidy vs Price Discovery (Panel A):** As noise traders scale from `0 → 64`, informed-trader profit quadruples (`+0.030 → +0.123`/trader) paid directly by noise flow, while market closing distance from the omniscient pooled posterior widens from `9.74pp → 13.84pp`.
- **Ergodicity Breaking (Panel B — 500 bets at `p = 0.56`, even money, `f* = 12%`):**
  - `0.5× Kelly`: median wealth **`14.9×`**, **`97.9%` profit**, **`0.0%` ruin (`<0.1×`)**.
  - `1.0× Kelly`: median **`36.9×`**, mean `1,547×`, `90.2%` profit, `1.4%` ruin.
  - **`2.0× Kelly`**: ensemble mean explodes to **`713,343×`**, yet **median wealth is `0.865×` (a loss!)** with **`34.6%` ruin**!
  - **`2.5× Kelly`**: ensemble mean hits **`1,738,020×`**, while **median wealth collapses to `0.007×` (`99.3%` wiped out!)** with **`65.1%` ruin**!
- **Herding Cascade Phase Transition (Panel C):** Replacing informed Bayesian traders with momentum/chartist herders triggers a sharp collapse around `50–60%` herders: closing Brier degrades from `0.227` (`0%` herders) past the `0.250` uninformed coin-flip line to **`0.304` (`70–80%` herders)** as `13%` of markets blow out into fake `>92% / <8%` bubbles.
- **Why Half-Kelly Works — Exact Shrinkage Law (Panel D):** When true edge `e` is observed with estimation error (`e_hat = e + ε`, `SNR = Var(e)/Var(ε)`), Monte Carlo optimal sizing matches **`c* = SNR / (1 + SNR)`** across two orders of magnitude (`SNR=0.15 → 0.12`, `SNR=0.33 → 0.24`, `SNR=0.50 → 0.34`, **`SNR=1.00 → 0.49` vs theory `0.500`**). At `SNR = 1.0`, Half-Kelly earns `+15.2 bps/bet` while Full Kelly *loses* **`−1.7 bps/bet`**!

---

## Lab 3: The Hidden Algebra of Musical Consonance + Playable Microtonal Audio
**Folder:** [`03_psychoacoustic_music_math/`](03_psychoacoustic_music_math/) · **Scripts:** [`explore.py`](03_psychoacoustic_music_math/explore.py), [`compose.py`](03_psychoacoustic_music_math/compose.py) · **Data:** [`results.json`](03_psychoacoustic_music_math/results.json)  
**Visuals:** [`edo_diophantine_frontier.png`](03_psychoacoustic_music_math/edo_diophantine_frontier.png) · [`dissonance_landscapes.png`](03_psychoacoustic_music_math/dissonance_landscapes.png) · [`acoustic_illusions_spectrogram.png`](03_psychoacoustic_music_math/acoustic_illusions_spectrogram.png)  
**Playable WAVs (44.1 kHz, 16-bit PCM):**
- [`01_triad_comparison.wav`](03_psychoacoustic_music_math/01_triad_comparison.wav) — C-major triad played sequentially in **Just Intonation (4:5:6) → 12-EDO → 19-EDO → 31-EDO → cursed 11-EDO**
- [`02_bohlen_pierce_alien_chorale.wav`](03_psychoacoustic_music_math/02_bohlen_pierce_alien_chorale.wav) — Octave-free 5-chord chorale in **13-step Bohlen-Pierce (`3^(k/13)`)** on matched odd-harmonic timbre
- [`03_stretched_timbre_illusion.wav`](03_psychoacoustic_music_math/03_stretched_timbre_illusion.wav) — Standard `1 : 1.25 : 1.5 : 2` chord on stretched bell partials (`k^1.12`, eerie beating) alternating with the **matched stretched chord (`k^1.12`)** that snaps into pure shimmering consonance!
- [`04_31edo_harmonic_seventh_ambient.wav`](03_psychoacoustic_music_math/04_31edo_harmonic_seventh_ambient.wav) — 5-chord ambient `4:5:6:7` harmonic-seventh progression in **silky 31-EDO** (`1.1¢` error), then replayed A/B on a **12-EDO piano** (`31¢` sharp!)
- [`05_shepard_infinite_ascent.wav`](03_psychoacoustic_music_math/05_shepard_infinite_ascent.wav) — Continuous **Shepard-Risset infinite ascent** (3 seamless loops rising forever)

Key findings:
- **Diophantine Pareto Frontier (`N = 5..72`):** For 5-limit harmony (`3/2, 5/4`), **`12-EDO` (`9.78¢` RMS)** is the first major breakthrough, followed by **`19-EDO` (`7.29¢`)**, **`22-EDO` (`5.96¢`)**, **`31-EDO` (`3.71¢`, below the ~5¢ human pitch JND!)**, and **`53-EDO` (`1.00¢`)**. Add the harmonic seventh (`7/4`), and `12-EDO` drops off the Pareto frontier entirely while **`31-EDO` (`3.09¢`)** dominates!
- **Timbre dictates harmony (Plomp-Levelt / Sethares):**
  - Standard harmonic partials (`1..8`) generate local dissonance minima at `2:1, 3:2, 4:3, 5:4, 5:3` — Western harmony from physics.
  - Odd-harmonic clarinet partials (`1, 3, 5, 7, 9, 11`) **erase the `2:1` octave well completely**, replacing it with the **`3:1` tritave** and Bohlen-Pierce ratios (`7:5, 5:3, 9:7, 11:9, 7:3`).
  - Stretched bell partials (`k^1.12`) make the `2:1` octave **dissonant** and open a deep consonance canyon at `2^1.12 = 2.1735`, cutting triad sensory dissonance by **`73.7%` (`0.965 → 0.253`)** when retuned to match the timbre!

---

## Lab 4: Zero-Determinant Extortion, Generosity & Spatial Evolutionary Chaos
**Folder:** [`04_evolutionary_game_theory/`](04_evolutionary_game_theory/) · **Scripts:** [`simulate.py`](04_evolutionary_game_theory/simulate.py), [`spatial_ecosystem.py`](04_evolutionary_game_theory/spatial_ecosystem.py) · **Data:** [`results.json`](04_evolutionary_game_theory/results.json)  
**Visuals & GIF:** [`evolutionary_games_dashboard.png`](04_evolutionary_game_theory/evolutionary_games_dashboard.png) · [`spatial_zd_ecosystem.png`](04_evolutionary_game_theory/spatial_zd_ecosystem.png) · [`nowak_may_kaleidoscope.gif`](04_evolutionary_game_theory/nowak_may_kaleidoscope.gif)

- **Press-Dyson (2012) Linear Payoff Pinning:** Verified across 200 random memory-1 opponents to machine precision (`2.22e-15` max error for `ZD-Extortion χ=3` enforcing `S_X − 1 = 3(S_Y − 1)`; `1.33e-15` for `Generous-ZD χ=2` enforcing `3 − S_X = 2(3 − S_Y)`).
- **Noisy Replicator Dynamics (1% tremor, 7 strategies):** `ZD-Extortion` goes strictly extinct (`0.0%`) in both hostile and uniform starts because extortioners starve each other. Remarkably, the system is **bistable by initial condition**: from a hostile `55% All-D` world, `TFT` sparks the breakout and **`Generous-ZD (χ=2)` sweeps to `88.7%`** (coexisting with `10.6% All-C`), whereas from a uniform start **`Pavlov (WSLS)` sweeps to `99.6%`**.
- **Nowak-May (1992) Spatial Kaleidoscope & Small-World Collapse:** On a `99×99` Moore lattice at temptation `b = 1.85`, pure `All-C` vs `All-D` self-organizes into a living fractal kaleidoscope (`31.9%` steady cooperator share across `b ∈ [1.82, 1.95]`, collapsing abruptly to `0.2%` at `b ≥ 2.02`). Adding Watts-Strogatz long-range rewiring at `b = 1.85` steadily erodes spatial clustering, cutting equilibrium cooperation nearly in half (`26.3%` at `0%` rewiring → `14.0%` at `25%` rewiring).

---

## Lab 5: The Paradox Engine — Non-Transitive Dice Reversals, Parrondo's Ratchet & Braess's Bridge
**Folder:** [`05_paradox_engine/`](05_paradox_engine/) · **Script:** [`explore.py`](05_paradox_engine/explore.py) · **Data:** [`results.json`](05_paradox_engine/results.json)  
**Visual:** [`paradox_engine_dashboard.png`](05_paradox_engine/paradox_engine_dashboard.png)

- **Non-Transitive Dice & Double-Roll Reversal:** Simulated annealing hit the discrete 6-sided 3-cycle optimum `21/36 = 58.33%` (approaching the continuous golden-ratio bound `1/φ = 61.80%`) and discovered a fresh reversal triple `A = [3,4,4,4,4,9]`, `B = [0,1,1,7,8,9]`, `C = [0,3,5,5,6,7]` where **`A > B (56.9%) > C (55.6%) > A (56.9%)`** on 1 roll, yet rolling **two identical dice and summing** reverses all three matchups simultaneously (`47.7%`, `48.1%`, `46.8%`, i.e., `B > A`, `C > B`, `A > C`)!
- **Parrondo's Paradox (Exact Markov Proof + 800-path MC):** Game A loses (`−0.01000/play`, MC `−4.64` over 600 plays) and Game B loses (`−0.00870/play`, MC `−6.70`), yet switching randomly 50/50 turns them into a steady winner (**`+0.01570/play`, MC `+9.73`**; optimal `41%` Game A yields `+0.01664/play`, periodic `AABB` yields `+8.28`).
- **Braess's Paradox:** Solved exact Wardrop/Nash equilibria across traffic demand `D ∈ [0.05, 2.30]`, pinpointing the exact paradox window `D ∈ (2/3, 2)` where opening a **0-minute teleportation bridge** makes EVERY commuter strictly worse off — peaking at **`+33.3%` slower (`1.50 → 2.00`)** at `D = 1.0`.
