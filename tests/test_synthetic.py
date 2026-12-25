"""Tests that run without private data, on the synthetic generator."""
import json, pathlib, re, sys
import numpy as np, pandas as pd, pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'demo')]
import generate_synthetic_data as gen
from src import data_pipeline as dp, features as ft, inventory as inv, models as mo
from src.common import CFG

T = CFG['split']['train_end_d']


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    raw = tmp_path_factory.mktemp('raw'); gen.generate(raw); mp = pytest.MonkeyPatch()
    mp.setattr(dp, 'RAW', raw); mp.setattr(dp, 'S', dp.S | {'store_id': gen.STORE, 'per_stratum': 10})
    mp.setitem(dp.SP, 'd1_date', str(gen.START.date()))
    cal, sales, prices = dp.load_calendar(), dp.load_dev_sales(), dp.load_prices(); skus = dp.select_skus(sales, prices, cal)[2]
    fact, _ = dp.build_fact(sales, prices, cal, skus, 1, gen.N_DEV); names = np.sort(fact.sku_id.unique())
    Y, P = ft.to_matrices(fact, names, gen.N_DEV); prod = skus.sort_values('item_id')
    static = pd.DataFrame({'sku': np.arange(len(names)), 'dept': pd.factorize(prod.dept_id, sort=True)[0], 'cat': pd.factorize(prod.cat_id, sort=True)[0]})
    yield dict(raw=raw, cal=cal, sales=sales, prices=prices, skus=skus, fact=fact, names=names, Y=Y, P=P, arrays=ft.calendar_arrays(dp.dim_date(cal)), static=static)
    mp.undo()


def corrupt(a, o): b = a.copy(); b[:, o:] = 9999; return b


def test_generator_is_reproducible(demo, tmp_path):
    gen.generate(tmp_path)
    for f in ('calendar.csv', 'sell_prices.csv', 'sales_train_evaluation.csv', 'sales_test_evaluation.csv'): assert (tmp_path / f).read_bytes() == (demo['raw'] / f).read_bytes()


def test_products_are_fictional(demo):
    assert set(demo['sales'].cat_id) == set(gen.CATEGORIES) and set(demo['sales'].store_id) == {'XX_1'}
    assert not demo['sales'].item_id.str.contains('FOODS|HOUSEHOLD|HOBBIES').any()


def test_fact_matches_raw_sales(demo):
    raw = demo['sales'][demo['sales'].item_id.isin(demo['skus'].item_id)].filter(regex=r'^d_\d+$').to_numpy().sum()
    assert demo['fact'].units_sold.sum() == raw and not demo['fact'].duplicated(['sku_id', 'd']).any()


def test_selection_ignores_later_sales(demo):
    s = demo['sales'].copy(); s[[f'd_{i}' for i in range(T + 1, gen.N_DEV + 1)]] = 777
    last = demo['cal'].loc[demo['cal'].d == T, 'wm_yr_wk'].iloc[0]
    assert dp.select_skus(s, demo['prices'][demo['prices'].wm_yr_wk <= last], demo['cal'])[2].item_id.tolist() == demo['skus'].item_id.tolist()


def test_features_ignore_future(demo):
    o = 1857; a, b = (ft.make_features(y, p, o, demo['arrays'], demo['static']) for y, p in ((demo['Y'], demo['P']), (corrupt(demo['Y'], o), corrupt(demo['P'], o))))
    pd.testing.assert_frame_equal(a, b)


@pytest.mark.parametrize('model', mo.BASELINES + mo.STATISTICAL + ['XGBoost'])
def test_forecasts_ignore_future(demo, model):
    o, k = 1857, slice(0, 8)
    a, b = (mo.Forecaster(y[k], p[k], demo['arrays'], demo['static'].iloc[k], demo['names'][k]).forecast(model, o)
            for y, p in ((demo['Y'], demo['P']), (corrupt(demo['Y'], o), corrupt(demo['P'], o))))
    assert np.allclose(a, b) and a.shape == (8, 28) and (a >= 0).all()


def test_simulator_balances(demo):
    Y = demo['Y'][:12]; n = len(Y); L = np.tile([7, 14, 21], 4); mean = np.nanmean(Y[:, -119:-28], 1)
    a = pd.DataFrame({'sku_id': demo['names'][:12], 'sim_lead_time_days': L, 'review_period_days': 7, 'target_service_level': .95, 'sim_order_cost_usd': 1., 'sim_unit_cost_usd': 2., 'selling_price_usd': 3.,
                      'sim_annual_holding_rate': .25, 'sim_pack_size': 3, 'sim_moq_units': 3, 'sim_opening_on_hand': np.ceil(mean * 14).astype(int), 'sim_opening_on_order': 0})
    led, od = inv.simulate(Y[:, -28:].astype(int), {t: np.repeat(mean[:, None], 28, 1) for t in (0, 7, 14, 21)}, np.full(n, 1.), a, 'average')
    assert sum(inv.verify(led, od, a).values()) == 0 and len(led) == n * 28


def test_published_demo_is_labelled_synthetic():
    s = json.loads((ROOT / 'demo/results/summary.json').read_text()); assert s['data'].startswith('SYNTHETIC')
    text = (ROOT / 'demo/results/powerbi/DimProduct.csv').read_text(); assert not re.search(r'(FOODS|HOUSEHOLD|HOBBIES)_\d_\d{3}', text)
