"""Raw loading, SKU scoping, wide-to-long transformation and the analytical data model."""
import numpy as np, pandas as pd
from .common import CFG, RAW, ROOT, d_to_date

S, SP = CFG['scope'], CFG['split']
IDS = ['item_id','dept_id','cat_id','store_id','state_id']

def load_calendar():
    c = pd.read_csv(RAW/'calendar.csv', parse_dates=['date'])
    c.insert(0, 'd', np.arange(1, len(c)+1))
    assert (c['date'] == pd.Timestamp(SP['d1_date']) + pd.to_timedelta(c['d']-1, unit='D')).all()
    return c

def load_dev_sales(): return pd.read_csv(RAW/'sales_train_evaluation.csv')

def load_sealed_test(unlock=False):
    """The held-out file. The caller must unlock it explicitly; only Step 5.5 onward does so."""
    if not unlock: raise PermissionError('Held-out test file is sealed until the forecasting system is frozen')
    return pd.read_csv(RAW/'sales_test_evaluation.csv')

def load_prices(): return pd.read_csv(RAW/'sell_prices.csv')

def seasonal_strength(y, dates):
    """Share of variance in (monthly mean / that year's mean) explained by month of year, using complete calendar years only."""
    s = pd.Series(y, index=dates).groupby([dates.year, dates.month]).agg(['mean','size'])
    s.index.names = ['y','m']; s = s.reset_index()
    s = s[s.groupby('y')['m'].transform('size') == 12]
    if s['y'].nunique() < 2: return np.nan
    s['r'] = s['mean'] / s.groupby('y')['mean'].transform('mean').replace(0, np.nan)
    s = s.dropna(subset=['r'])
    if s['y'].nunique() < 2 or s['r'].var() == 0: return np.nan
    n_y, n_m = s['y'].nunique(), 12
    ssb = n_y*((s.groupby('m')['r'].mean()-s['r'].mean())**2).sum(); sst = ((s['r']-s['r'].mean())**2).sum()
    k, n = n_m-1, len(s)
    return 1-(1-ssb/sst)*(n-1)/(n-k-1)          # adjusted for the number of month groups

def select_skus(sales, prices, calendar):
    """Eligibility and stratified sampling using ONLY d <= train_end_d."""
    T = SP['train_end_d']; cal = calendar[calendar.d <= T]; dates = pd.DatetimeIndex(cal['date'])
    st = sales[sales.store_id == S['store_id']].reset_index(drop=True)
    Y = st[[f'd_{i}' for i in range(1, T+1)]].to_numpy(float)
    wk_first = cal.groupby('wm_yr_wk')['d'].min(); last_wk = cal['wm_yr_wk'].iloc[-1]
    p = prices[(prices.store_id == S['store_id']) & (prices.wm_yr_wk <= last_wk)]
    first_d = p.groupby('item_id')['wm_yr_wk'].min().map(wk_first)
    priced_last = set(p.loc[p.wm_yr_wk == last_wk, 'item_id'])
    rows = []
    for i, it in enumerate(st.item_id):
        f = int(first_d.get(it, T+1)); y = Y[i, f-1:]
        rec = Y[i, T-S['volume_window_days']:]
        rows.append(dict(item_id=it, dept_id=st.dept_id[i], cat_id=st.cat_id[i], first_listed_d=f, listed_days=T-f+1,
            priced_last_week=it in priced_last, units_last_91d=Y[i, T-S['active_window_days']:].sum(),
            mean_daily_units=rec.mean(), zero_share=(rec == 0).mean(),
            seasonal_strength=seasonal_strength(y, dates[f-1:]) if len(y) > 800 else np.nan))
    m = pd.DataFrame(rows)
    m['eligible'] = (m.listed_days >= S['min_listed_days']) & m.priced_last_week & (m.units_last_91d > 0)
    e = m[m.eligible].copy()
    cand = e[e.mean_daily_units >= S['seasonal_min_mean']]
    cut = cand.seasonal_strength.quantile(1-S['seasonal_top_share'])
    e['stratum'] = None
    e.loc[(e.mean_daily_units >= S['seasonal_min_mean']) & (e.seasonal_strength >= cut), 'stratum'] = 'Seasonal'
    e.loc[e.stratum.isna() & (e.zero_share >= S['intermittent_zero_share']), 'stratum'] = 'Intermittent'
    r = e.stratum.isna()
    e.loc[r, 'stratum'] = pd.qcut(e.loc[r,'mean_daily_units'].rank(method='first'), 3, labels=['Low volume','Medium volume','High volume']).astype(str)
    pick = pd.concat([e[e.stratum == s].sort_values('item_id').sample(min(S['per_stratum'], (e.stratum == s).sum()), random_state=CFG['random_seed'])
                      for s in S['strata']]).sort_values('item_id').reset_index(drop=True)
    return m, e, pick

def build_fact(sales_wide, prices, calendar, skus, d_lo, d_hi):
    """Wide to long for the selected SKUs. Days before a SKU's first listed (priced) week are excluded, not recorded as zero demand."""
    st = sales_wide[(sales_wide.store_id == S['store_id']) & sales_wide.item_id.isin(skus.item_id)]
    f = st.melt(id_vars=['item_id','store_id'], value_vars=[f'd_{i}' for i in range(d_lo, d_hi+1)], var_name='d', value_name='units_sold')
    f['d'] = f['d'].str[2:].astype(int)
    f = f.merge(calendar[['d','date','wm_yr_wk']], on='d', how='left', validate='m:1')
    f = f.merge(prices, on=['store_id','item_id','wm_yr_wk'], how='left', validate='m:1')
    f = f.merge(skus[['item_id','first_listed_d']], on='item_id', how='left', validate='m:1')
    pre = f[f.d < f.first_listed_d]; f = f[f.d >= f.first_listed_d].copy()
    f['price_missing'] = f.sell_price.isna()
    f['sell_price'] = f.sort_values('d').groupby('item_id')['sell_price'].ffill()
    f['sales_revenue_usd'] = f.units_sold*f.sell_price
    f['sku_id'] = f.item_id+'_'+f.store_id
    f['is_zero_sale'] = (f.units_sold == 0)
    cols = ['date','d','sku_id','item_id','store_id','units_sold','sell_price','sales_revenue_usd','is_zero_sale','price_missing']
    return f[cols].sort_values(['sku_id','d']).reset_index(drop=True), dict(prelaunch_rows=len(pre), prelaunch_units=int(pre.units_sold.sum()))

def dim_date(calendar):
    c = calendar.copy(); iso = c.date.dt.isocalendar()
    o = pd.DataFrame({'date_key': c.date.dt.strftime('%Y%m%d').astype(int), 'date': c.date, 'd': c.d, 'year': c.date.dt.year, 'quarter': c.date.dt.quarter,
        'month': c.date.dt.month, 'month_name': c.date.dt.month_name(), 'iso_week': iso.week.astype(int), 'iso_year': iso.year.astype(int),
        'day_of_week': c.date.dt.dayofweek+1, 'day_name': c.date.dt.day_name(), 'is_weekend': c.date.dt.dayofweek >= 5, 'walmart_week': c.wm_yr_wk,
        'event_name_1': c.event_name_1, 'event_type_1': c.event_type_1, 'event_name_2': c.event_name_2, 'event_type_2': c.event_type_2,
        'is_event': c.event_name_1.notna(), 'snap_ca': c.snap_CA.astype(bool)})
    def split(d):
        if d <= SP['train_end_d']: return 'train'
        for i, (a, b) in enumerate(SP['validation_folds'], 1):
            if a <= d <= b: return f'validation_{i}'
        return 'test' if SP['test'][0] <= d <= SP['test'][1] else 'out_of_scope'
    o['data_split'] = o.d.map(split); return o

def dim_product(skus):
    p = skus.copy(); p['sku_id'] = p.item_id+'_'+S['store_id']; p['store_id'] = S['store_id']; p['state_id'] = S['store_id'][:2]
    p['product_description'] = 'Not available (item identifiers are anonymized in M5)'
    p['first_listed_date'] = p.first_listed_d.map(d_to_date)
    return p[['sku_id','item_id','cat_id','dept_id','store_id','state_id','product_description','first_listed_date','first_listed_d','listed_days','stratum','mean_daily_units','zero_share','seasonal_strength']]
