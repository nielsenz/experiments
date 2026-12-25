"""Seven Hills price trend from Clark County recorded sales (data/seven_hills_county_sales.csv).

The listing-site model (hedonic_model.py) is one summer of sales with no pool field and no time trend. This script uses
county-recorded sales in a cluster of adjacent Seven Hills subdivisions, July 2021 to October 2026, to estimate:
  log(price) = year effect + size + pool + one-story            (OLS, HC1 robust standard errors, 2025 = reference year)
It also checks the listing model against these sales: how far off its Seven Hills estimate is, with and without a pool.

Usage: python seven_hills_trend.py               -> fit, print, write results/seven_hills_*.{csv,json}
       python seven_hills_trend.py 2400 0 2      -> constant-quality price by year for a 2,400 sqft, no-pool, two-story home
"""
import os, sys, json, numpy as np, pandas as pd

B = os.path.join(os.path.dirname(__file__), '..'); R = f'{B}/results'; os.makedirs(R, exist_ok=True)
raw = pd.read_csv(f'{B}/data/seven_hills_county_sales.csv')
d = raw[raw.non_market == 0].copy()           # drops sales judged not arm's-length (far below identical neighbours)
d['year'] = d.sale_month.str[:4].astype(int); d['ppsf'] = d.price / d.sqft
YEARS = sorted(d.year.unique()); REF_YEAR = 2025


def design(df):
    X = pd.DataFrame({'const': 1.0, 'lsqft': np.log(df.sqft / 2000), 'pool': df.pool.astype(float),
                      'one_story': (df.stories == 1).astype(float)}, index=df.index)
    for yr in YEARS:
        if yr != REF_YEAR: X[f'y{yr}'] = (df.year == yr).astype(float)
    return X


X = design(d); y = np.log(d.price.values); V = X.values
b = np.linalg.solve(V.T @ V, V.T @ y); e = y - V @ b; n, k = V.shape
XtXi = np.linalg.inv(V.T @ V); cov = XtXi @ (V.T * e**2) @ V @ XtXi * n / (n - k)   # HC1
coef = pd.Series(b, X.columns); se = pd.Series(np.sqrt(np.diag(cov)), X.columns)
r2 = 1 - np.sum(e**2) / np.sum((y - y.mean())**2)


def constant_quality(sqft=2000, pool=0, stories=2):
    """Model price by sale year for one fixed home."""
    base = coef.const + coef.lsqft * np.log(sqft / 2000) + coef.pool * pool + coef.one_story * (stories == 1)
    return {yr: float(np.exp(base + coef.get(f'y{yr}', 0.0))) for yr in YEARS}


by = d.groupby('year').agg(sales=('price', 'size'), median_price=('price', 'median'), median_sqft=('sqft', 'median'),
                           median_ppsf=('ppsf', 'median'), pool_share=('pool', 'mean'))
by['index_vs_2025_pct'] = [100 * (np.exp(coef.get(f'y{yr}', 0.0)) - 1) for yr in by.index]
by['index_se_pts'] = [100 * se.get(f'y{yr}', 0.0) for yr in by.index]
by['2000sf_two_story_no_pool'] = pd.Series(constant_quality())
by['2000sf_two_story_pool'] = pd.Series(constant_quality(pool=1))
by.round(3).to_csv(f'{R}/seven_hills_year_index.csv')

# Cross-check the listing-site model (results/model.json) on these sales; it has no pool term and no time trend
m = json.load(open(f'{R}/model.json'))['coef']
lp = (m['const'] + m['area_Seven Hills'] + m['lsqft'] * np.log(d.sqft / 2000) + m['beds'] * (d.beds - 3)
      + m['baths'] * (d.baths - 2.5))
d['listing_model_err_pct'] = 100 * (np.exp(lp) / d.price - 1)
recent = d[d.year >= 2026]
check = dict(
    sales_2026=int(len(recent)),
    median_abs_err_pct_2026=float(recent.listing_model_err_pct.abs().median()),
    median_err_pct_2026_pool=float(recent[recent.pool == 1].listing_model_err_pct.median()),
    median_err_pct_2026_no_pool=float(recent[recent.pool == 0].listing_model_err_pct.median()),
    sales_2026_pool=int(recent.pool.sum()),
)

out = dict(n=int(n), n_excluded_non_market=int((raw.non_market == 1).sum()), r2=float(r2), ref_year=REF_YEAR,
           coef=coef.to_dict(), se=se.to_dict(),
           pool_premium_pct=float(100 * (np.exp(coef.pool) - 1)), one_story_premium_pct=float(100 * (np.exp(coef.one_story) - 1)),
           size_elasticity=float(coef.lsqft), listing_model_check=check)
json.dump(out, open(f'{R}/seven_hills_trend.json', 'w'), indent=1)

if len(sys.argv) >= 2:
    sq = float(sys.argv[1]); pl = int(sys.argv[2]) if len(sys.argv) > 2 else 0; st = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    for yr, v in constant_quality(sq, pl, st).items(): print(f'{yr}: ${v:,.0f}')
else:
    pd.set_option('display.width', 200)
    print(f'n={n} (excluded {out["n_excluded_non_market"]} non-market), R2={r2:.3f}')
    print(pd.DataFrame({'coef': coef, 'se': se}).round(3).to_string())
    print(by.round(1).to_string())
    print('pool %+.1f%%, one-story %+.1f%%, +10%% sqft -> %+.1f%% price' % (out['pool_premium_pct'], out['one_story_premium_pct'], 100 * (1.1**coef.lsqft - 1)))
    print('listing model on 2026 county sales:', json.dumps(check, indent=1))
