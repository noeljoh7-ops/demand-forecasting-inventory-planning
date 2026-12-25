"""Rolling forecasts and policy comparison. The same code runs the development rehearsal and the held-out simulation."""
import numpy as np, pandas as pd
from . import inventory as inv, models as mo
from .features import H

def avg91(Y, o): return np.nanmean(Y[:, o-91:o], 1)

def rolling(fc, model, o0, T, step=7):
    """Forecasts at o0, o0+7, ... using only days up to each origin. ML weights stay as fitted at o0."""
    out = {}
    for t in range(0, T, step):
        out[t] = np.repeat(avg91(fc.Y, o0+t)[:, None], H, 1) if model == 'HistoricalAverage' else fc.forecast(model, o0+t, ml_origin=o0)
    return out

def daily_rmse(pred, skus):
    e2 = (pred.forecast-pred.actual)**2; return np.sqrt(e2.groupby(pred.sku_id).mean()).reindex(skus).to_numpy()

def setup(fc, champion, o0, T, history_pred, prod, price):
    """Policy forecasts, sigmas and assumptions, all fixed at origin o0. history_pred: backtest predictions made before o0."""
    skus = fc.skus; F = {'HistoricalAverage': rolling(fc, 'HistoricalAverage', o0, T), 'SeasonalNaive': rolling(fc, 'SeasonalNaive', o0, T), 'Champion': rolling(fc, champion, o0, T)}
    sg = {'HistoricalAverage': np.nanstd(fc.Y[:, o0-364:o0], 1, ddof=1), 'SeasonalNaive': daily_rmse(history_pred[history_pred.model == 'SeasonalNaive'], skus), 'Champion': daily_rmse(history_pred[history_pred.model == champion], skus)}
    return F, sg, inv.build_assumptions(prod, avg91(fc.Y, o0), price)

def compare(D, F, sg, a, scenarios, o0):
    """Run every policy under every scenario with identical stock, demand, lead times and costs."""
    leds, ods, perf, viol = [], [], [], []
    for sname, sc in scenarios.items():
        a2, D2 = inv.apply_scenario(a, D, sc)
        for pol in F:
            led, od = inv.simulate(D2, F[pol], sg[pol], a2, pol, sname, o0); leds.append(led); ods.append(od); perf.append(inv.sku_performance(led, od, a2).assign(target_service_level=a2.target_service_level.to_numpy()))
            viol += [dict(scenario=sname, policy=pol, check=k, violations=v) for k, v in inv.verify(led, od, a2).items()]
    perf = pd.concat(perf, ignore_index=True); s = perf.groupby(['scenario','policy'], sort=False).apply(inv.summarize, include_groups=False).reset_index()
    return pd.concat(leds, ignore_index=True), pd.concat(ods, ignore_index=True), perf, s, pd.DataFrame(viol)

def bootstrap_diff(perf, a, b, col='total_cost', n=4000, seed=42):
    """Paired SKU bootstrap of the portfolio difference (policy a minus policy b)."""
    w = perf.pivot(index='sku_id', columns='policy', values=col); d = (w[a]-w[b]).to_numpy(); rng = np.random.default_rng(seed)
    s = d[rng.integers(0, len(d), (n, len(d)))].sum(1); return dict(difference=float(d.sum()), ci95_low=float(np.quantile(s, .025)), ci95_high=float(np.quantile(s, .975)))
