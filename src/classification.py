"""ABC (sales value), XYZ (weekly variability) and Syntetos-Boylan demand-pattern classes. Training data only."""
import numpy as np, pandas as pd
from .common import CFG
K, T = CFG['classification'], CFG['split']['train_end_d']

def classify(fact):
    f = fact[fact.d <= T]
    val = f[f.d > T-K['value_window_days']].groupby('sku_id').agg(train_value_usd=('sales_revenue_usd','sum'), train_units=('units_sold','sum'), avg_price_usd=('sell_price','mean'))
    val = val.sort_values(['train_value_usd'], ascending=False, kind='stable')
    share = val.train_value_usd/val.train_value_usd.sum(); val['cum_share'] = share.cumsum()
    before = val.cum_share-share                       # boundary convention: the SKU that crosses a threshold belongs to the higher class
    a, b = K['abc_cum_share']; val['abc_class'] = np.where(before < a, 'A', np.where(before < b, 'B', 'C'))
    rows = []
    for s, g in f.groupby('sku_id'):
        y = g.sort_values('d').units_sold.to_numpy(float); r = y[-K['xyz_weeks']*7:]
        if len(r) < K['xyz_weeks']*7: x, cv = 'Insufficient history', np.nan
        else:
            w = r.reshape(-1, 7).sum(1); m = w.mean(); cv = w.std(ddof=1)/m if m > 0 else np.nan
            x = 'Zero demand' if m == 0 else 'X' if cv <= K['xyz_cv'][0] else 'Y' if cv <= K['xyz_cv'][1] else 'Z'
        nz = r[r > 0]; adi = len(r)/len(nz) if len(nz) else np.inf
        cv2 = (nz.std(ddof=1)/nz.mean())**2 if len(nz) > 1 else 0.0
        pat = ('Smooth' if cv2 < K['sbc_cv2'] else 'Erratic') if adi < K['sbc_adi'] else ('Intermittent' if cv2 < K['sbc_cv2'] else 'Lumpy')
        rows.append(dict(sku_id=s, weekly_cv=cv, xyz_class=x, adi=adi, cv2_nonzero=cv2, demand_pattern=pat, zero_day_share=(r == 0).mean(), daily_std=r.std(ddof=1), daily_mean=r.mean()))
    o = val.reset_index().merge(pd.DataFrame(rows), on='sku_id', validate='1:1')
    o['abc_xyz'] = o.abc_class+o.xyz_class; return o
