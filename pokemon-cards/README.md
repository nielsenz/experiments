# pokemon-cards

How often did TCGplayer listings for a Pokémon set sit far enough under "fair value"
that buying the cheapest copy and reselling it on eBay would have made money after
sales tax, fees and shipping?

This is a backtest on public daily price snapshots from [TCGCSV](https://tcgcsv.com),
run here on **Scarlet & Violet 151** (TCGplayer group 23237). It reads snapshots only.
It does not sign in, bid or buy anywhere.

## Run it

```sh
pip install -r requirements.txt        # 7-Zip on PATH (7z/7zz) makes extraction ~4x faster
python fetch_tcgcsv.py                 # downloads data/ (about 3 GB of archives for 151)
python backtest.py                     # writes results/sv-scarlet-violet-151/
python backtest.py --sealed-only       # sealed products only, results/sv-scarlet-violet-151-sealed/
```

`fetch_tcgcsv.py --group <id>` or `--name "<set name>"` picks another set, and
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
