import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd, pytest
from src.common import CFG, PROCESSED, REFERENCE, OUT, MODELS, sha256
from src import features as ft, models as mo, evaluation as ev, inventory as inv, data_pipeline as dp

@pytest.fixture(scope='module')
def data():
    f, p, d = (pd.read_parquet(PROCESSED/x) for x in ('fact_sales_dev.parquet','dim_product.parquet','dim_date.parquet')); p = p.sort_values('sku_id').reset_index(drop=True)
    Y, P = ft.to_matrices(f, p.sku_id.to_numpy(), 1941); st = pd.DataFrame({'sku': np.arange(len(p)), 'dept': pd.factorize(p.dept_id, sort=True)[0], 'cat': pd.factorize(p.cat_id, sort=True)[0]})
    return Y, P, ft.calendar_arrays(d), st, p.sku_id.to_numpy()

def corrupt(Y, P, o):
    Y2, P2 = Y.copy(), P.copy(); Y2[:, o:] = 9999; P2[:, o:] = 9999; return Y2, P2

def test_chronological_split_without_overlap():
    s = CFG['split']; w = s['tuning_folds']+s['validation_folds']+[s['test']]
    assert all(b-a+1 == s['horizon'] for a, b in w) and all(w[i][1] < w[i+1][0] for i in range(len(w)-1)) and s['tuning_folds'][-1][1] == s['train_end_d'] < s['validation_folds'][0][0]

def test_features_ignore_future(data):
    Y, P, cal, st, _ = data; o = 1857; Y2, P2 = corrupt(Y, P, o); pd.testing.assert_frame_equal(ft.make_features(Y, P, o, cal, st), ft.make_features(Y2, P2, o, cal, st))

def test_training_set_ignores_future(data):
    Y, P, cal, st, _ = data; o = 1857; Y2, P2 = corrupt(Y, P, o); a, b = ft.training_set(Y, P, o, cal, st, 7, 3), ft.training_set(Y2, P2, o, cal, st, 7, 3); pd.testing.assert_frame_equal(a[0], b[0]); assert np.array_equal(a[1], b[1])

@pytest.mark.parametrize('m', mo.BASELINES+mo.STATISTICAL)
def test_forecasts_ignore_future(data, m):
    Y, P, cal, st, sk = data; Y2, P2 = corrupt(Y, P, 1857); k = slice(0, 12)
    a, b = (mo.Forecaster(y[k], p[k], cal, st.iloc[k], sk[k]).forecast(m, 1857) for y, p in ((Y, P), (Y2, P2))); assert np.allclose(a, b) and (a >= 0).all() and a.shape == (12, 28)

def test_sku_selection_ignores_post_training_data():
    s, pr, c = dp.load_dev_sales(), dp.load_prices(), dp.load_calendar(); s = s[s.store_id == 'CA_1'].copy(); T = CFG['split']['train_end_d']
    s[[f'd_{i}' for i in range(T+1, 1942)]] = 777; pr = pr[(pr.store_id == 'CA_1') & (pr.wm_yr_wk <= c.loc[c.d == T, 'wm_yr_wk'].iloc[0])]
    assert dp.select_skus(s, pr, c)[2].item_id.tolist() == pd.read_csv(REFERENCE/'selected_skus.csv').item_id.tolist()

def test_metrics_known_values():
    d = pd.DataFrame({'sku_id': ['a','a','b','b'], 'origin_d': 0, 'forecast': [2.,2,0,5], 'actual': [1.,3,0,4]}); m = ev.metrics(d)
    assert m.MAE == .75 and m.WAPE_pct == pytest.approx(37.5) and m.RMSE == pytest.approx(.75**.5) and m.mean_bias_units == .25 and m.aggregate_bias_pct == pytest.approx(12.5)
    assert np.isnan(ev.metrics(d.assign(actual=0.)).WAPE_pct)

def test_equal_model_coverage():
    v = pd.read_parquet(OUT/'forecasts/validation_predictions.parquet'); k = v.groupby('model').apply(lambda x: hash(tuple(map(tuple, x[['sku_id','target_d']].sort_values(['sku_id','target_d']).to_numpy()))), include_groups=False)
    assert k.nunique() == 1 and (v.target_d > v.origin_d).all() and v.target_d.max() == 1941 and not v.duplicated(['model','sku_id','target_d']).any()

def test_inventory_formulas():
    assert inv.safety_stock(1.645, 10, 9) == pytest.approx(49.35) and inv.eoq(1000, 10, 20, .25)[()] == pytest.approx(63.2456, abs=1e-3)
    assert inv.eoq(0, 10, 20, .25)[()] == 0 and np.isnan(inv.eoq(10, 10, 0, .25)[()])
    with pytest.raises(ValueError): inv.eoq(-1, 1, 1, 1)

def test_simulator_known_case():
    a = pd.DataFrame({'sku_id': ['x'], 'sim_lead_time_days': [7], 'review_period_days': [7], 'target_service_level': [.5], 'sim_order_cost_usd': [0.], 'sim_unit_cost_usd': [1.], 'selling_price_usd': [2.], 'sim_annual_holding_rate': [.25], 'sim_pack_size': [1], 'sim_moq_units': [1], 'sim_opening_on_hand': [5], 'sim_opening_on_order': [0]})
    led, od = inv.simulate(np.ones((1, 28), int), {t: np.ones((1, 28)) for t in (0,7,14,21)}, np.zeros(1), a, 'p')
    assert od.iloc[0][['order_day','receipt_day','quantity']].tolist() == [0, 7, 9] and led.lost.sum() == 1 and led.loc[led.lost > 0, 'sim_day'].tolist() == [6] and sum(inv.verify(led, od, a).values()) == 0

def test_demand_scaling(): assert inv.scale_demand(np.full((1, 100), 1), 1.2).sum() == 120

def test_sealed_file_guard():
    with pytest.raises(PermissionError): dp.load_sealed_test()

def test_frozen_manifest_intact():
    p = MODELS/'freeze_manifest.json'
    if not p.exists(): pytest.skip('not frozen yet')
    import json; from src.common import ROOT
    assert [f for f, h in json.loads(p.read_text())['files'].items() if sha256(ROOT/f) != h] == []
