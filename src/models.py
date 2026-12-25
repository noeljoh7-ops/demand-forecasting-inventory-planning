"""Baseline, statistical and global machine learning forecasters with one interface: forecast(name, Y, o) -> SKU x 28 array."""
import time, warnings, json
import numpy as np, pandas as pd
from joblib import Parallel, delayed
from .common import CFG, CONFIG
from .features import make_features, training_set, CATS, H
M = CFG['models']; SEED = CFG['random_seed']
BASELINES = ['Naive','SeasonalNaive','MovingAverage28']
STATISTICAL = ['SES','ETS_HoltWinters','CrostonSBA']
ML = ['HistGradientBoosting','XGBoost']
ALL_MODELS = BASELINES+STATISTICAL+ML+['Ensemble_ETS_XGB']

# ---- baselines
def naive(y): return np.repeat(y[:, -1:], H, 1)
def seasonal_naive(y, m=M['seasonal_period']): return np.tile(y[:, -m:], (1, H//m+1))[:, :H]
def moving_average(y, w=M['moving_average_days']): return np.repeat(np.nanmean(y[:, -w:], 1, keepdims=True), H, 1)

# ---- statistical, one series at a time
def sba(y, a=M['sba_alpha']):
    """Croston with the Syntetos-Boylan correction: flat forecast (1 - a/2) * size / interval."""
    nz = np.flatnonzero(y > 0)
    if len(nz) < 2: return np.full(H, y.mean() if len(y) else 0.0), 'fallback: fewer than 2 sales, series mean used'
    z, p = y[nz[0]], float(np.diff(nz).mean()); prev = nz[0]
    for i in nz[1:]: z += a*(y[i]-z); p += a*((i-prev)-p); prev = i
    return np.full(H, (1-a/2)*z/max(p, 1.0)), 'ok'

def _stat_one(y, name):
    y = y[~np.isnan(y)][-M['stat_history_days']:]; msg = 'ok'
    try:
        if name == 'CrostonSBA': return sba(y)
        if len(y) < 56 or y.std() == 0: raise ValueError('short or constant series')
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            from statsmodels.tsa.holtwinters import ExponentialSmoothing, SimpleExpSmoothing
            if name == 'SES': fit = SimpleExpSmoothing(y, initialization_method='estimated').fit()
            else: fit = ExponentialSmoothing(y, trend=None, seasonal='add', seasonal_periods=M['seasonal_period'], initialization_method='estimated').fit()
            f = np.asarray(fit.forecast(H), float)
            if any('onverge' in str(x.message) for x in w): msg = 'optimizer convergence warning: forecast kept'
        if not np.isfinite(f).all(): raise ValueError('non-finite forecast')
        return f, msg
    except Exception as e:
        return np.tile(y[-7:], H//7+1)[:H], f'fallback to seasonal naive: {e}'

def statistical(y, name, skus, o, log):
    r = Parallel(n_jobs=-1)(delayed(_stat_one)(y[i], name) for i in range(len(y)))
    log += [dict(model=name, origin_d=o, sku_id=s, event=m) for s, (_, m) in zip(skus, r) if m != 'ok']
    return np.stack([f for f, _ in r])

# ---- global machine learning
def model_config(): return json.loads((CONFIG/'model_config.json').read_text())

def fit_ml(name, Y, P, o, cal, static, params):
    X, y = training_set(Y[:, :o], P[:, :o], o, cal, static, M['ml_origin_step'], M['ml_train_origins'])
    if name == 'XGBoost':
        import xgboost as xgb
        mdl = xgb.XGBRegressor(tree_method='hist', enable_categorical=True, random_state=SEED, n_jobs=-1, **params); return mdl.fit(_cat(X), y)
    from sklearn.ensemble import HistGradientBoostingRegressor
    return HistGradientBoostingRegressor(categorical_features=CATS, random_state=SEED, early_stopping=False, **params).fit(X, y)

_LEVELS = {'sku': 200, 'dept': 7, 'cat': 3, 'dow': 8, 'event_type': 5, 'event_name': 40}
def _cat(X): return X.assign(**{c: pd.Categorical(X[c], categories=range(_LEVELS[c])) for c in CATS})

def predict_ml(name, mdl, Y, P, o, cal, static):
    X = make_features(Y[:, :o], P[:, :o], o, cal, static)
    return mdl.predict(_cat(X) if name == 'XGBoost' else X).reshape(len(Y), H)

class Forecaster:
    """Holds the matrices and fitted models. refit=False keeps previously fitted ML weights and only updates their inputs."""
    def __init__(self, Y, P, cal, static, skus):
        self.Y, self.P, self.cal, self.static, self.skus = Y, P, cal, static, skus; self.ml, self.log, self.times = {}, [], []
    def forecast(self, name, o, ml_origin=None):
        t0 = time.time(); y = self.Y[:, :o]
        if name == 'Naive': f = naive(y)
        elif name == 'SeasonalNaive': f = seasonal_naive(y)
        elif name == 'MovingAverage28': f = moving_average(y)
        elif name in STATISTICAL: f = statistical(y, name, self.skus, o, self.log)
        elif name in ML:
            k = (name, ml_origin or o)
            if k not in self.ml: self.ml[k] = fit_ml(name, self.Y, self.P, k[1], self.cal, self.static, model_config()[name]['params'])
            f = predict_ml(name, self.ml[k], self.Y, self.P, o, self.cal, self.static)
        elif name == 'Ensemble_ETS_XGB': f = np.mean([self.forecast(m, o, ml_origin) for m in M['ensemble']], axis=0)
        else: raise KeyError(name)
        self.times.append(dict(model=name, origin_d=o, seconds=time.time()-t0)); return np.clip(f, 0, None)
