"""Forecast metrics. Sign convention: error = forecast - actual, so positive bias means over-forecasting."""
import numpy as np, pandas as pd
from .common import CFG
from .features import H

def to_long(F, Y_actual, o, model, fold, skus):
    n = len(skus)
    return pd.DataFrame({'model': model, 'fold': fold, 'origin_d': o, 'target_d': np.tile(np.arange(o+1, o+H+1), n), 'horizon': np.tile(np.arange(1, H+1), n),
                         'sku_id': np.repeat(skus, H), 'forecast': F.ravel(), 'actual': Y_actual.ravel()})

def mase_scale(Y, o, m=7):
    """In-sample MAE of the 7-day seasonal naive over each SKU's history up to origin o. NaN when it is zero (MASE undefined)."""
    s = np.nanmean(np.abs(Y[:, m:o]-Y[:, :o-m]), 1); return np.where(s > 0, s, np.nan)

def metrics(d):
    """Pooled metrics for one group of forecasts. WAPE = 100 * sum|F-A| / sum A, never an average of SKU percentages."""
    e = d.forecast.to_numpy()-d.actual.to_numpy(); a = d.actual.sum()
    out = dict(n=len(d), actual_units=a, forecast_units=d.forecast.sum(), MAE=np.abs(e).mean(), RMSE=np.sqrt((e**2).mean()),
               WAPE_pct=100*np.abs(e).sum()/a if a > 0 else np.nan, mean_bias_units=e.mean(), aggregate_bias_pct=100*e.sum()/a if a > 0 else np.nan)
    if 'mase_scale' in d:
        g = pd.DataFrame({'k': d.sku_id.to_numpy(), 'f': d.origin_d.to_numpy(), 'e': np.abs(e), 's': d.mase_scale.to_numpy()}).groupby(['k','f']).agg(e=('e','mean'), s=('s','first'))
        out['MASE'] = (g.e/g.s).mean(); out['mase_undefined'] = int(g.s.isna().sum())
    return pd.Series(out)

def by(d, keys):
    return pd.DataFrame([dict(zip(keys, k)) | metrics(g).to_dict() for k, g in d.groupby(keys, observed=True)])

# ---- empirical prediction intervals
def residual_quantiles(d, levels):
    """Per-SKU residual (actual - forecast) quantiles, with the sample size used."""
    r = (d.actual-d.forecast).groupby(d.sku_id); out = {'n_residuals': r.size()}
    for L in levels: out[f'q_lo_{int(L*100)}'] = r.quantile((1-L)/2); out[f'q_hi_{int(L*100)}'] = r.quantile((1+L)/2)
    return pd.DataFrame(out).reset_index()

def add_intervals(d, q, levels):
    d = d.merge(q, on='sku_id', validate='m:1')
    for L in levels:
        k = int(L*100); d[f'lower_{k}'] = (d.forecast+d[f'q_lo_{k}']).clip(lower=0); d[f'upper_{k}'] = (d.forecast+d[f'q_hi_{k}']).clip(lower=0)
        d[f'covered_{k}'] = d.actual.between(d[f'lower_{k}']-1e-9, d[f'upper_{k}']+1e-9)
    return d.drop(columns=[c for c in d if c.startswith('q_')])

def select_champion(summary, runtimes, tol):
    """Pre-declared rule: contenders within tol WAPE points of the best, then smallest |aggregate bias|, then runtime."""
    s = summary.merge(runtimes, on='model'); best = s.WAPE_pct.min(); s['contender'] = s.WAPE_pct <= best+tol; s['abs_bias'] = s.aggregate_bias_pct.abs()
    s = s.sort_values(['contender','abs_bias','seconds'], ascending=[False,True,True]); return s.iloc[0].model, s
