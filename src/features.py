"""Leakage-safe features for direct multi-horizon forecasting. Day numbers are 1-based; origin o is the last observed day."""
import warnings
import numpy as np, pandas as pd
from .common import CFG
H = CFG['split']['horizon']

def to_matrices(fact, skus, n_days):
    """SKU x day matrices of units and prices. NaN marks pre-launch days."""
    ix = {s: i for i, s in enumerate(skus)}
    Y = np.full((len(skus), n_days), np.nan); P = Y.copy()
    r, c = fact.sku_id.map(ix).to_numpy(), fact.d.to_numpy()-1
    Y[r, c] = fact.units_sold; P[r, c] = fact.sell_price
    return Y, P

def calendar_arrays(dd):
    dd = dd.sort_values('d')
    return pd.DataFrame({'dow': dd.day_of_week, 'month': dd.month, 'dom': dd.date.dt.day, 'week': dd.iso_week, 'snap': dd.snap_ca.astype(int),
        'event_type': dd.event_type_1.fillna('None').map({'None':0,'Cultural':1,'National':2,'Religious':3,'Sporting':4}).astype(int),
        'event_name': pd.factorize(dd.event_name_1.fillna('None'), sort=True)[0]}).reset_index(drop=True)

CATS = ['sku','dept','cat','dow','event_type','event_name']

def make_features(Y, P, o, cal, static, H=H):
    """Rows = SKU x horizon for origin o. Only Y[:, :o] and P[:, :o] are ever read."""
    y, p = Y[:, :o], P[:, :o]; n = len(y); h = np.arange(1, H+1); t = o+h                  # t: 1-based target days
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        base = {f'mean_{w}': np.nanmean(y[:, -w:], 1) for w in (7,14,28,56,91,182,364)}
        base |= {f'std_{w}': np.nanstd(y[:, -w:], 1) for w in (28,91)}
        base |= {f'zero_share_{w}': np.nanmean(y[:, -w:] == 0, 1) for w in (28,91)}
        base['max_28'] = np.nanmax(y[:, -28:], 1); base['last'] = y[:, -1]
        pos = y > 0; base['days_since_sale'] = np.where(pos.any(1), np.argmax(pos[:, ::-1], 1), o)
        base['price'] = p[:, -1]; base['price_vs_year'] = p[:, -1]/np.nanmean(p[:, -364:], 1); base['price_vs_28d'] = p[:, -1]/p[:, -29]
        base['trend_28_91'] = (base['mean_28']+.05)/(base['mean_91']+.05)
        X = {k: np.repeat(v, H) for k, v in base.items()}
        latest = t-7*np.ceil(h/7).astype(int)                                              # most recent same weekday, always <= o
        same = np.stack([y[:, latest-7*k-1] for k in range(13)])
        for k in range(4): X[f'same_dow_lag{k+1}'] = same[k].ravel()
        for w in (4,8,13): X[f'same_dow_mean{w}'] = np.nanmean(same[:w], 0).ravel()
        X['same_period_last_year'] = np.nanmean(np.stack([y[:, t-364+j-1] for j in range(-3,4)]), 0).ravel()   # t-361 <= o for h <= 28
    X['h'] = np.tile(h, n); cc = cal.iloc[t-1]
    for c in cal.columns: X[c] = np.tile(cc[c].to_numpy(), n)
    for c in ('sku','dept','cat'): X[c] = np.repeat(static[c].to_numpy(), H)
    return pd.DataFrame(X).astype({c: 'int32' for c in CATS})

def training_set(Y, P, o, cal, static, step, n_origins):
    """Past origins whose complete 28-day label window ends at or before o."""
    Xs, ys = [], []
    for j in range(n_origins):
        q = o-H-step*j
        if q < 400: break
        assert q+H <= o
        Xs.append(make_features(Y, P, q, cal, static)); ys.append(Y[:, q:q+H].ravel())
    X, y = pd.concat(Xs, ignore_index=True), np.concatenate(ys); ok = ~np.isnan(y); return X[ok], y[ok]
