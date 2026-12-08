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

# Japanese out-of-sample check: every Pokemon Japan set, same archives, same rule
python fetch_tcgcsv.py --category 85 --all-groups      # also saves data/jp-groups.json
for d in data/jp-*/; do n=$(basename $d)
  python backtest.py --set-dir $d --max-stuck-days 14 --out results/jp-sets/$n-unstuck14
done                                                    # results/jp-sets/ is gitignored
python report.py results/jp-sets/*-unstuck14 --out results/pooled-jp-unstuck14
python jp_diagnostics.py

# checks on the six-set signals (both read results/pooled-unstuck14/signals.csv)
python tide_check.py                   # discount vs. market movement
python sold_check.py                   # resale at real sold prices; needs POKEINVEST_API_KEY in .env
python sold_check.py --signals results/pooled-jp-unstuck14/signals.csv --since 2026-07-01 \
    --sample 650 --out results/sold-check-jp   # the same for a random sample of Japanese products
```

`fetch_tcgcsv.py --group <id> [<id> ...]` or `--name "<set name>" [...]` picks other sets
(several sets are extracted in one pass over each archive), and
`--start/--end` set the date range. `--category 85 --all-groups` takes every Japanese set. `backtest.py --set-dir data/<set-slug>` runs it.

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
with about 460 sets. That is tested below as an out-of-sample check.

## Japanese sets: out-of-sample check

The same rule, unchanged, on every **Pokemon Japan** set (TCGCSV category 85) in the archives
already downloaded:

- same fair-value model
- same thresholds (30–40%, 40–50% and 50–70% under fair value)
- both exits (7–30 days and about 6 months)
- same stuck-listing filter (`--max-stuck-days 14`)

Nothing was tuned on the Japanese data. Results are in `results/pooled-jp-unstuck14/`, plus
`diagnostics.csv` from `jp_diagnostics.py`.

**Coverage.** 463 Japanese sets are in the archives. 445 have usable prices, 344 have at least
one eligible card (3,139 cards in all), and 287 produced signals (8,110 in all). The Japanese
price files only start carrying prices in mid-December 2024, so the history covers about
January 2025 to December 2026.

**Two changes, both to labelling, not to the rule:**

- **Telling sealed from singles.** "No rarity" doesn't work for Japanese sets. Many modern
  Japanese singles have no rarity, vintage ones (1996–2000) have no card number, and some
  promos and energies have neither. Sealed now means no rarity, no card number, and a
  sealed-product word in the name (booster, box, deck, collection, starter, set and so on; see
  `backtest.is_sealed`). It picks out exactly the same products in the six English sets, and
  their results are unchanged.
- **Japanese singles with no rarity get their own price-index group** ("Unrated single")
  instead of sharing one with sealed products. No English single lacks a rarity, so English
  sets are unaffected.

**Flags.**

- *Likely mislistings:* 452 signals 70% or more under fair value, with a median low of $7,
  are left out, as for the English sets. Example: a Poké Ball Pattern Conkeldurr listed at
  $0.01 against a $32 fair value. They're listed in `junk_signals.csv`.
- *Possible played copies:* 268 singles with a fair value of $150 or more, bought 40%+
  under. This flag was defined from the English Evolving Skies results before looking at the
  Japanese data. The "-unflagged" rows below leave them out.

### Pooled Japanese results

| | gap | 7–30 day exit: trades | won | median | 6-month exit: trades | won | median |
|---|---|---:|---:|---:|---:|---:|---:|
| Singles | 30–40% | 3,117 | 40% | −6% | 1,685 | 53% | +4% |
| Singles | 40–50% | 1,898 | 67% | +10% | 1,075 | 66% | +19% |
| Singles | 50–70% | 1,776 | 89% | +37% | 1,021 | 74% | +43% |
| Singles, unflagged | 40–50% | 1,784 | 65% | +8% | 1,024 | 65% | +18% |
| Singles, unflagged | 50–70% | 1,668 | 88% | +35% | 972 | 74% | +42% |
| Sealed | 30–40% | 24 | 17% | −17% | 17 | 24% | −24% |
| Sealed | 40–50% | 6 | 67% | +5% | 3 | 67% | +59% |
| Sealed | 50–70% | 3 | 67% | +23% | 1 | — | — |

For comparison, buying the low on every eligible day had a median per set of 7% won and −34%
at the 7–30 day exit, and 13% won and −26% at 6 months.

Japanese sealed products almost never meet the eligibility rule at these gaps: 33 trades in
all, too few to say anything. The Japanese result is about singles. Those trades are spread
widely: 3,683 trades at 40–70% under, across 232 sets and 1,059 products, with the top 10 sets
making up 38%. The biggest are vintage: Expansion Pack, the three Vending Machine series,
CoroCoro promos, Mystery of the Fossils and Pokémon VS. The pattern holds whenever TCGplayer
listed the set:

| singles at 50–70% under | 7–30 day trades | won | median | 6-month trades | won | median |
|---|---:|---:|---:|---:|---:|---:|
| sets listed 2010 or before | 1,133 | 90% | +34% | 682 | 74% | +39% |
| sets listed 2011–2019 | 225 | 91% | +46% | 109 | 68% | +44% |
| sets listed 2020+ | 418 | 85% | +39% | 230 | 78% | +51% |

### Why this doesn't confirm the edge

On the surface the Japanese data agrees, and more strongly than the English. Return rises
with the gap at both exits: 30–40% loses or barely breaks even, 40–50% is positive, and 50–70%
wins nearly 9 times in 10. Taking out possible played copies barely changes it.

But the Japanese prices behave very differently:

- **The market price is nearly frozen.** It changes from one day to the next on 1.6% of
  eligible card-days in Japanese sets (40 sampled), against 54% in the English sets. A
  typical Japanese market price holds the same value for about six weeks. The low price
  changes on 6% of days, against 31% for English.
- **The backtest mostly "resells" at that frozen number.** For 72% of Japanese singles
  signals at 40–70% under, the resale price is within 2% of the market price on the day of
  the buy. For English singles it is 16%. In those trades the market price never moved, and
  the "profit" is just the gap between the low and a stale number. The backtest cannot tell
  whether anyone would have paid that price.
- **Where the market price did move, returns are lower but still positive.** At 50–70% under
  that's 418 trades, 77% won, median +25%, against 92% and +40% where it stayed frozen. But
  this is still TCGplayer's market price for thinly traded cards, not a sale you could make.

**Verdict:** the Japanese check shows the same shape as the English one: a bigger gap means a
higher return, 30–40% under doesn't pay, and played-copy flags don't explain it away. But it
doesn't confirm the edge. Japanese market prices update too rarely to show what a resale would
actually fetch. A real test would need actual sold prices for these cards, from eBay or the
Japanese marketplaces. That test is [below](#japanese-sets-at-real-sold-prices), and the
edge does not survive it.

## Rising tide and real sold prices

Two checks on the signals (30–70% under fair value, stuck listings filtered out): the six
English sets, then a sample of the Japanese ones. Short answer: the model does not look
profitable, in English or Japanese. A rising market is only part of the reason. The
bigger one is the resale price. English cheap listings don't look like copies that resell
at the going price, and the Japanese "going price" is far above what copies sell for.

### Is it the model or the market? (`tide_check.py`)

For each signal, "flat" is the ROI the same buy would have made had the product's market
price stayed where it was on the signal day. The gap between flat and actual is price
movement, not the model. Medians:

| | gap | 7–30 day exit: flat | actual | 6-month exit: flat | actual |
|---|---|---:|---:|---:|---:|
| Sealed | 30–40% | −15% | −19% | −15% | −2% |
| Sealed | 40–50% | −6% | −9% | −7% | +19% |
| Sealed | 50–70% | +13% | +12% | +11% | +50% |
| Singles | 30–40% | −14% | −17% | −14% | −12% |
| Singles | 40–50% | +9% | +2% | +11% | −4% |
| Singles | 50–70% | +29% | +16% | +25% | 0% |

- **7–30 day exit: no tide.** Market prices drifted down 2–3% after signals in every
  bucket. Any profit there is the discount alone.
- **Sealed at 6 months: mostly tide.** The strongest result above (sealed products held
  about 6 months) comes from sealed prices rising, not from the model. The market price
  of the signalled sealed products rose a median 12–23% over the next six months, and
  11–46% in four of the five half-years (−2% for signals in the first half of 2025).
- **Singles at 6 months:** prices fell and ate the discount.

A set-wide index was not subtracted trade by trade. That needs the daily price files in
`data/`, and this check was run from `signals.csv` alone.

### Resale at real sold prices (`sold_check.py`)

Each signal keeps its buy (the TCGplayer low). The resale price is replaced with the
median of the raw (ungraded) completed sales [PokeInvest](https://www.pokeinvest.io)
recorded for that product in the same window, mostly eBay. A window needs at least 3
sales. Output is in `results/sold-check/`. 7–30 day exit:

| gap | trades covered | won at TCGplayer market | won at sold prices | median ROI: market → sold |
|---|---:|---:|---:|---|
| 30–40% | 83 | 14 | 0 | −18% → −28% |
| 40–50% | 11 | 7 | 2 | +2% → −12% |
| 50–70% | 9 | 5 | 6 | +27% → +12% |

- **Real sales run about 11% under TCGplayer's market price** (median; middle half 4–16%
  under). That alone turns the 30–40% and 40–50% buckets into clear losers.
- **The 50–70% wins are four expensive chase cards** (fair value $380 or more): Umbreon
  VMAX Alternate Art at $800 against a $1,769 sold median, Umbreon ex 161/131, Mew ex
  232/091 and Umbreon V Alternate Full Art. The other five trades won 2 of 5, median −5%.
- **Almost nobody sold a copy that cheap.** For trades 40%+ under, a median 2% of the
  raw sales within 30 days of the signal went for the buy price or less, and none did in
  12 of 25 trades. Raw sales include played copies, so a listing below nearly all of them
  is probably damaged, mislisted or not buyable. This backs the first caveat below.

**Limits of this check:**

- PokeInvest's raw sales mostly start in mid-2026. Only 103 of 968 signals could be
  scored: 94 are from July–November 2026, and 39 are Evolving Skies. That is one stretch
  of one market, not a random sample.
- Sealed is effectively untested: 5 trades at the 7–30 day exit and 10 at 6 months.
  36 of the 75 sealed products have no raw sales in PokeInvest.
- The sold median still mixes conditions and, for singles, printings.
- One API call per product, 221 in all. The free key allows 1,000 a month.

### Japanese sets at real sold prices

The same check on the Japanese signals (`results/sold-check-jp/`). 916 products had a
signal on or after 2026-07-01, where PokeInvest's raw sales begin. 650 of them were drawn
at random (seed 0) before any sold price was seen, to fit the monthly call limit.
7–30 day exit:

| gap | trades covered | won at TCGplayer market | won at sold prices | median ROI: market → sold | sold price vs market |
|---|---:|---:|---:|---|---:|
| 30–40% | 315 | 39% | 10% | −6% → −38% | 25% under |
| 40–50% | 132 | 82% | 13% | +14% → −31% | 35% under |
| 50–70% | 86 | 85% | 26% | +40% → −34% | 44% under |

- **The Japanese result does not survive.** At 50–70% under, the bucket that won nearly 9
  times in 10 on TCGplayer's market price won 26% at sold prices, with a median loss of
  34%. Counting each product once gives the same answer: 27% of products won, median −32%.
- **TCGplayer's Japanese market price is far above real sales.** Sold prices ran a median
  30% under it, against 11% for the English sets, and the shortfall grows with the gap.
- **The cheap listing is the normal price.** For trades 40%+ under, a median 29% of the
  raw sales within 30 days went for the buy price or less (2% for English). The English
  lows looked unbuyable. The Japanese lows look like ordinary copies at ordinary prices,
  measured against a market number that is too high.
- **It isn't only frozen prices.** Trades where the market price moved by 2% or more
  before the resale do as badly: at 50–70% under, 34 trades, 21% won, median −33%.

**Limits:**

- 533 of the 1,394 sampled signals with a 7–30 day result had 3 or more sales in the
  window: 233 products across 100 sets. 192 of the 650 sampled products have no raw
  sales in PokeInvest. Windows are thin, with a median of 10 sales.
- Signals from July to early November 2026 only.
- The sold median includes played copies, which are common for vintage Japanese cards,
  so it understates what a clean copy fetches. The buy is also the cheapest copy of any
  condition, so the comparison is like for like.
- Sealed products (3 trades covered) and the 6-month exit are untested.

Prices by [PokeInvest](https://www.pokeinvest.io).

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
