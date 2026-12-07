# pokemon-cards

How often did TCGplayer listings for a Pokémon set sit far enough under "fair value"
that buying the cheapest copy and reselling it on eBay would have made money after
sales tax, fees and shipping?

This is a backtest on public daily price snapshots from [TCGCSV](https://tcgcsv.com).
It started with **Scarlet & Violet 151** (TCGplayer group 23237) and now also covers
Prismatic Evolutions, Surging Sparks, Paldean Fates, Obsidian Flames and Evolving Skies
(see [Six sets](#six-sets-two-exits)). It reads snapshots only.
It does not sign in, bid or buy anywhere.

## Run it

```sh
pip install -r requirements.txt        # 7-Zip on PATH (7z/7zz) makes extraction ~4x faster
python fetch_tcgcsv.py                 # downloads data/ (about 3 GB of archives for 151)
python backtest.py                     # writes results/sv-scarlet-violet-151/
python backtest.py --sealed-only       # sealed products only, results/sv-scarlet-violet-151-sealed/
python backtest.py --max-stuck-days 14 # drop lows stuck at one value >14 days (combine with --sealed-only)

# the six-set run: extract five more sets from the same archives, backtest each, pool
python fetch_tcgcsv.py --group 23821 23651 23353 23228 2848
for s in sv-scarlet-violet-151 sv-prismatic-evolutions sv08-surging-sparks \
         sv-paldean-fates sv03-obsidian-flames swsh07-evolving-skies; do
  python backtest.py --set-dir data/$s --max-stuck-days 14
done
python report.py results/{sv-scarlet-violet-151,sv-prismatic-evolutions,sv08-surging-sparks,sv-paldean-fates,sv03-obsidian-flames,swsh07-evolving-skies}-unstuck14
```

`fetch_tcgcsv.py --group <id> [<id> ...]` or `--name "<set name>" [...]` picks other sets
(several sets are extracted in one pass over each archive), and
`--start/--end` set the date range. `backtest.py --set-dir data/<set-slug>` runs it.

### fetch_tcgcsv.py

1. Finds the set in the category 3 (Pokémon) groups list.
2. Saves its products (`productId`, name, rarity, number) to `data/<set-slug>/products.json`.
3. Downloads each daily archive `archive/tcgplayer/prices-YYYY-MM-DD.ppmd.7z`, starting
   2024-02-08, into `data/archive/`. It sends its own User-Agent, pauses 0.25 s between
   requests, and never downloads an archive that is already on disk.
4. Extracts only `<date>/3/<groupId>/prices` to `data/<set-slug>/prices/<date>.json`.

`data/` is gitignored.

### backtest.py

- **Prices.** `marketPrice` and `lowPrice` are pivoted by day and card, where a card is a
  `productId|subTypeName` pair (Normal, Holofoil and Reverse Holofoil are separate cards).
- **Group index.** Chain-linked median daily log change of market price, computed per
  rarity. A rarity with fewer than 5 cards uses the whole-set index instead.
- **Card level.** EMA, with a 7-day half-life, of log market price minus the group index.
- **Fair value** on day *t* = exp(level + index), taken as of *t*−1, so it never uses
  day *t*'s prices.
- **Eligible card-days.** Fair value is at least $20, and the card has a market price on
  at least 20 of the previous 30 days.
- **Gap** = 1 − lowPrice / fair value.
- **Signal.** Gap of 30% or more. At most one signal per card per 14 days.
- **Outcome.**
  - Buy at the low price, plus 8.375% sales tax and $3 shipping in.
  - Resell at the median market price over days 7–30 after the buy, minus the 13.25%
    eBay fee, $0.40 and $5 shipping out.
  - ROI = proceeds / cost − 1. Days within 30 days of the end of the data have no outcome.
  - **Second exit, about 6 months:** the same costs, reselling at the median market price
    over days 166–194 after the buy (`roi_6m`). Signals less than 194 days before the
    end of the data have no 6-month result. They are left out of that column, not
    counted as losses.
- **Baselines.** Buy at market on every eligible card-day, and buy the low on every
  eligible card-day.
- **Gap buckets** (<0, 0–10, 10–20, 20–25, 25–30, 30–40, 40–50, 50%+) report:
  - card-days
  - win rate
  - median and mean ROI
  - share of card-days where the next day's low was still at or below that day's low,
    a rough check of whether the listing would still have been there to buy.

Outputs in `results/<set-slug>/`:

- `summary.json`: the date range, signal results and both baselines.
- `by_gap.csv`: one row per gap bucket.
- `signals.csv`: every signal with its fair value, low price, resale price and ROI.

## Results: Scarlet & Violet 151, 2024-02-08 to 2026-12-05

1,032 daily snapshots and 403 cards (counting each printing separately). 59 cards
were ever eligible (fair value at least $20), giving 43,041 eligible card-days.

| | trades | win rate | median ROI | mean ROI |
|---|---:|---:|---:|---:|
| Signals (low ≥30% under fair, 14-day cooldown) | 239 | 27% | −14% | −4% |
| Baseline: buy the low every eligible day | 41,547 | 2.8% | −27% | −28% |
| Baseline: buy at market every eligible day | 41,536 | 1.0% | −29% | −30% |

The costs add up to about 30% of the price: tax and shipping in, plus the eBay fee and
shipping out. A listing has to be roughly 40% under fair value before the typical
trade breaks even:

| gap | card-days | win rate | median ROI | next day's low still there |
|---|---:|---:|---:|---:|
| <0% | 14,027 | 0.4% | −35% | 89% |
| 0–10% | 10,858 | 1.6% | −24% | 84% |
| 10–20% | 12,691 | 2.8% | −25% | 76% |
| 20–25% | 3,103 | 4.3% | −25% | 71% |
| 25–30% | 1,231 | 5.2% | −25% | 68% |
| 30–40% | 572 | 9.3% | −21% | 62% |
| 40–50% | 335 | 74% | +35% | 85% |
| 50%+ | 224 | 62% | +7% | 86% |

A gap that big is rare: 2.6% of eligible card-days were 30% or more under fair value,
and only 1.3% were 40% or more. Most of the 40%+ wins come from a handful of sealed
products. Blooming Waters Premium Collection and the 151 Binder Collection account for
26 of the 72 signals at 40%+. Sealed products won 83% of their 40%+ signals; single
cards won 47%, with a median ROI of about 0%. A single card listed at half of fair
value is usually a played copy (see Caveats).

### Sealed products only

`python backtest.py --sealed-only` keeps only the products TCGplayer lists with no
rarity. For 151 those are 34 sealed products: booster products, tins, collections and
cases. Their fair values are the same as in the full run, because sealed products
already form their own index group. Output is in `results/sv-scarlet-violet-151-sealed/`.

33 sealed products were eligible, over 26,209 card-days. 2.2% of those card-days were
30% or more under fair value.

| | trades | win rate | median ROI |
|---|---:|---:|---:|
| All sealed signals (≥30% under) | 78 | 45% | −8% |
| 30–40% under | 42 | 12% | −20% |
| 40–50% under | 24 | 75% | +32% |
| 50%+ under | 12 | 100% | +34% |
| Baseline: buy the low every eligible day | 25,285 | 1.9% | −29% |
| Baseline: buy at market every eligible day | 25,274 | 0.5% | −23% |

Two products account for 24 of the 36 trades at 40%+ under, and all 24 won:

- **Blooming Waters Premium Collection: 13 trades, 13 wins, median +40%.** The low
  price was exactly $181.98 every day from April to December 2026, while the market
  price stayed between $315 and $376. That is one listing that nobody bought for eight
  months, even though it sat 42–52% under market. That points to a listing you couldn't
  actually buy at that price, or one that wasn't for the product as described. It
  doesn't look like a bargain that kept coming back.
- **151 Binder Collection: 11 trades, 11 wins, median +22%.** The low sat around $19–23
  against a market price of $38–45 from March to August 2024, then closed in as prices
  rose. That is again persistent rather than fleeting, so treat it with the same
  suspicion.

The other 12 trades at 40%+ under won 6 times, with a median ROI of −5%. At 40–50%
under, 1 of 7 won (median −20%). At 50%+ under, all 5 won, but each is a single trade
in a different product. One is a Sam's Club bundle listed at $40 against a $220 fair
value, which returned +310% and looks like a mislisting.

**In short:** the sealed-product "edge" comes almost entirely from two products whose
cheap listings stayed up for months. A real bargain would have sold, so those listings
probably couldn't be bought at that price. Without them, sealed products look like
singles: profitable only by luck at a gap of 40% or more.

### Stuck listings filtered out

A low price that sits at exactly the same value for weeks, while the card is supposedly
30–50% under fair value, probably isn't buyable. A real bargain would sell. Blooming
Waters at $181.98 from April to December 2026 is the clearest case.

`--max-stuck-days N` drops every eligible card-day whose low price had been exactly
unchanged for more than N days. Up to 3 missing snapshot days in a row don't reset the
count. Signals are then picked from what's left, so the 14-day cooldown isn't used up
by a stuck day. Each signal row now records `low_unchanged_days`. Most signals (181 of
244) came on a day the low had just changed. Every Blooming Waters signal came after its
low had been stuck for 21 to 217 days.

Results with N = 14 (`results/sv-scarlet-violet-151-unstuck14/` and `-sealed-unstuck14/`):

| | gap | trades | win rate | median ROI | unfiltered |
|---|---|---:|---:|---:|---|
| All products | 40–50% | 30 | 47% | −8% | 42 trades, 62%, +19% |
| All products | 50%+ | 25 | 72% | +18% | 30 trades, 70%, +18% |
| Sealed only | 40–50% | 13 | 46% | −11% | 24 trades, 75%, +32% |
| Sealed only | 50%+ | 10 | 100% | +28% | 12 trades, 100%, +34% |

The cutoff barely matters. With N = 7, 40–50% gaps win 44% (median −11%) for all
products and 36% (median −18%) for sealed. With N = 30 they win 50% (−3%) and 57%
(+7%). In every case 50%+ stays at 69–73% for all products and 100% for sealed.

**What's left driving the results:**

- **Blooming Waters drops out entirely.**
- **151 Binder Collection, early 2024: 10 trades, all won.** It accounts for 5 of the 13
  sealed trades at 40–50% and 5 of the 10 at 50%+. Its low price moved often (about
  $19–23), so the filter doesn't catch it. It is still a single product in one stretch of
  months, not a repeatable pattern.
- **The rest of 50%+ sealed is three one-off trades at extreme gaps:**
  - 151 Mini Tin Display Case at $750 against a $1,967 fair value
  - 151 Poster Collection Case at $171 against $444
  - Sam's Club bundle at $40 against $220

  All three won big, and all look more like mislistings or partial lots than buyable
  bargains.
- **Singles at 50%+ include junk listings.** For example, Pikachu 173/165 at $1 against
  a $29 fair value (+399%). Leaving out the Binder Collection and gaps over 60%, the 50%+
  bucket for all products is 15 trades, 8 won, median +1%.

**Does the edge hold?** At 40–50% under fair value, no. Once stuck listings are removed,
fewer than half the trades make money and the median trade loses 8–11%, for sealed
products and for all products. At 50%+ under, the win rates stay high on paper. But the
sample is tiny (10 sealed trades, 25 overall), and it rests on one product's 2024
stretch plus a few extreme gaps that probably weren't buyable at that price. Without
those, it's a coin flip with a median of about +1% before any of the caveats below. That
isn't an edge you could rely on.

## Six sets, two exits

The 151 backtest, run on five more sets from the same daily archives, with the stuck-listing
filter on (`--max-stuck-days 14`) and a second exit at about 6 months. Pooled tables are in
`results/pooled-unstuck14/`:

- `by_set_kind_gap.csv`: every set, singles / sealed / all, and each gap bucket, for both exits.
- `drivers_40pct_plus.csv`: the products behind the trades at 40%+ under.
- `baselines.csv`: buy the low on every eligible day, for each set and both exits.
- `junk_signals.csv`: signals left out of the table, explained below.

| set | history | eligible cards | signals |
|---|---|---:|---:|
| Scarlet & Violet 151 | 2024-02-08 to 2026-12-05 | 58 | 222 |
| Prismatic Evolutions | 2024-11-06 to 2026-12-05 | 91 | 239 |
| Surging Sparks | 2024-08-28 to 2026-12-05 | 37 | 51 |
| Paldean Fates | 2024-02-08 to 2026-12-05 | 57 | 116 |
| Obsidian Flames | 2024-02-08 to 2026-12-05 | 28 | 73 |
| Evolving Skies | 2024-02-08 to 2026-12-05 | 71 | 278 |

All six have enough history. Prismatic Evolutions is the shortest, at 25 months; TCGplayer
listed it before its January 2025 release. Evolving Skies (2021) only goes back to 2024-02-08,
where the daily archives start.

**Junk prices are left out.** All 11 signals 70% or more under fair value are placeholder
listings: an Elite Trainer Box at $1, a Super-Premium Collection at $2, a Rayquaza V Alternate
Full Art at $1. So the "50%+" bucket below means 50–70%. `report.py --max-gap` changes the cutoff.

### Pooled ROI by gap

Win rate and median ROI, with trade counts. Trades with no result yet for an exit are left out
of that exit.

| | gap | trades | 7–30 day exit | | 6-month exit trades | 6-month exit | |
|---|---|---:|---:|---:|---:|---:|---:|
| | | | **won** | **median** | | **won** | **median** |
| All | 30–40% | 753 | 20% | −18% | 608 | 41% | −8% |
| All | 40–50% | 131 | 49% | −2% | 100 | 56% | +10% |
| All | 50%+ | 60 | 72% | +14% | 42 | 69% | +24% |
| Singles | 30–40% | 561 | 24% | −17% | 427 | 38% | −12% |
| Singles | 40–50% | 84 | 57% | +2% | 55 | 45% | −4% |
| Singles | 50%+ | 39 | 62% | +16% | 23 | 52% | 0% |
| Sealed | 30–40% | 192 | 9% | −19% | 181 | 49% | −2% |
| Sealed | 40–50% | 47 | 34% | −9% | 45 | 69% | +19% |
| Sealed | 50%+ | 21 | 90% | +12% | 19 | 89% | +50% |

For comparison, buying the low on every eligible day won only 1–5% of the time at the
7–30 day exit (median −25% to −30%), and 15–44% at the 6-month exit (median −6% to −33%).
Sealed products alone, bought every day and held 6 months, won 20–45% of the time
(median −5% to −22%).

### By set (all products, 7–30 day exit)

| set | 30–40% | 40–50% | 50%+ |
|---|---|---|---|
| 151 | 164 trades, 10% won, −21% | 30, 47%, −8% | 23, 70%, +17% |
| Prismatic Evolutions | 191, 10%, −20% | 28, 32%, −10% | 4, 75%, +62% |
| Surging Sparks | 43, 0%, −19% | 5, 0%, −9% | 3, 100%, +3% |
| Paldean Fates | 84, 14%, −24% | 19, 47%, −2% | 8, 62%, +12% |
| Obsidian Flames | 57, 16%, −17% | 9, 33%, −6% | 2, 50%, −17% |
| Evolving Skies | 214, 44%, −5% | 40, 72%, +16% | 20, 75%, +30% |

The 6-month exit and the singles/sealed split for each set are in `by_set_kind_gap.csv`.

### What it shows

- **A bigger gap does mean a higher return.** Pooled, the median goes from −18% at 30–40% under,
  to −2% at 40–50%, to +14% at 50–70% (7–30 day exit). It rises at the 6-month exit too:
  −8%, +10%, +24%. Each set shows the same order wherever there are more than a few trades.
  Obsidian Flames at 50%+ has only 2 trades.
- **30–40% under loses everywhere.** That bucket has 753 trades, the most by far. No set makes
  money there at the 7–30 day exit.
- **Evolving Skies singles carry the 40–50% bucket.** They won 74% of the time there (39 trades,
  median +18%). The other five sets together won 38% at 40–50%, median −6%. Those Evolving
  Skies wins are all expensive chase cards: singles with a fair value over $150 won 20 of 20 at
  40%+ under, while those under $50 won 38% (median −6%). The main ones are Umbreon VMAX
  Alternate Art (6 of 6), Umbreon V Alternate Full Art (4 of 4), Rayquaza VMAX Alternate Art
  (3 of 3) and Sylveon V Alternate Full Art (3 of 3). This is where the first caveat bites
  hardest. A played copy of a $1,500 Umbreon VMAX is normally priced 40%+ below Near Mint.
  The backtest then "sells" it at the Near Mint market price, which a played copy won't fetch.
- **Sealed products at the 6-month exit look the strongest, and broader than before.** At
  40%+ under: 64 trades, 75% won. 151 Binder Collection is again the biggest single driver,
  with 10 trades, all won, median +134%. Without it there are 54 trades, 70% won, median +18%,
  spread across:
  - Prismatic Evolutions Poster Collection (6 of 8 won)
  - 151 Poster Collection (5 of 5)
  - Surging Sparks 3-pack blisters (7 of 7)
  - several mini tins

  That's well above the sealed buy-every-day baseline at 6 months. But it is still under 70
  trades over three years, and it assumes those listings were really sealed and buyable.
  With condition not recorded, that is not guaranteed.

**Does the edge hold?** Not at 30–40% under, and not reliably at 40–50%: the median trade loses
outside Evolving Skies chase cards, and those are probably played copies. A gap of 50–70% under
fair value, or sealed products held about 6 months, is where the backtest makes money. That rests
on 60 and 64 trades across six sets, and on the caveats below. It is worth checking against real
sold prices before acting on it.

**Other TCGCSV categories:** the same daily archives also hold **Pokemon Japan** (category 85),
with 100 sets by October 2024 and about 460 by December 2026, which could be tested from the
archives already downloaded.

## Caveats

- **`lowPrice` covers every condition.** The cheapest listing is often a Moderately
  Played, Heavily Played or Damaged copy. Many "bargains" are just worse cards, and they
  won't resell at a Near Mint market price.
- **`marketPrice` is not sold comps.** It is TCGplayer's own estimate of recent sales,
  mostly raw Near Mint. It is not an eBay sold price and says nothing about graded
  copies. The resale leg assumes you can sell on eBay at TCGplayer's market price, which
  is optimistic.
- **Daily snapshots miss most listings.** A listing that appeared and sold within a day
  never shows up. A low that persists in the snapshots may be one a buyer would avoid.
- **TCGCSV discourages using its data for live profit tools.** This project is a
  historical backtest only. Don't turn it into a live sniping bot against their service.
