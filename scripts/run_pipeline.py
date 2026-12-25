"""End-to-end pipeline: data model, backtests, champion selection, freeze, held-out test, inventory simulation, exports.

    python demo/run_demo.py                          synthetic demonstration (calls this script)
    python scripts/run_pipeline.py --root <folder>   the M5 study, in a folder holding src/, config/ and data/raw/ (see README)

The held-out sales file is opened only after every forecast is written and hashed. The script refuses to run twice in one folder.
"""
import argparse, json, pathlib, sys
import numpy as np, pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument('--root', default=str(pathlib.Path(__file__).resolve().parents[1]))
ap.add_argument('--synthetic', action='store_true', help='label every output as synthetic demonstration data')
args = ap.parse_args()
sys.path.insert(0, str(pathlib.Path(args.root).resolve()))
from src.common import CFG, RAW, INTERIM, PROCESSED, REFERENCE, OUT, MODELS, CONFIG, ROOT, d_to_date, save, set_seeds, sha256
from src import classification as cl, data_pipeline as dp, evaluation as ev, features as ft, inventory as inv, models as mo, policies as pol, powerbi as pb, sql_validation as sv
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from src import viz

SPLIT, LEVELS, H = CFG['split'], CFG['models']['interval_levels'], CFG['split']['horizon']
ORIGIN = SPLIT['validation_folds'][-1][1]                     # last development day
TEST_LO, TEST_HI = SPLIT['test']
SEGMENTS = ['sku_id', 'cat_id', 'abc_class', 'xyz_class', 'abc_xyz', 'demand_pattern']
LABEL = 'SYNTHETIC DEMONSTRATION DATA' if args.synthetic else 'M5 data (restricted: do not redistribute)'
SUMMARY = OUT / 'summary'
for d in ('evaluation', 'simulation', 'summary'): (OUT / d).mkdir(parents=True, exist_ok=True)


def prepare():
    """Select SKUs, build and reconcile the development sales fact, classify products. Training days only for every choice."""
    calendar, sales, prices = dp.load_calendar(), dp.load_dev_sales(), dp.load_prices()
    prices = prices[prices.store_id == CFG['scope']['store_id']]
    skus = dp.select_skus(sales, prices, calendar)[2]; save(skus, REFERENCE / 'selected_skus.csv')
    fact, _ = dp.build_fact(sales, prices, calendar, skus, 1, ORIGIN); save(fact, PROCESSED / 'fact_sales_dev.parquet')
    classes = cl.classify(fact)
    keep = ['sku_id', 'abc_class', 'xyz_class', 'abc_xyz', 'demand_pattern', 'weekly_cv', 'adi', 'cv2_nonzero', 'avg_price_usd']
    product = dp.dim_product(skus).merge(classes[keep], on='sku_id').sort_values('sku_id').reset_index(drop=True)
    if args.synthetic: product['product_description'] = 'Fictional product (synthetic data)'
    dates = dp.dim_date(calendar); save(product, PROCESSED / 'dim_product.parquet'); save(dates, PROCESSED / 'dim_date.parquet')
    check = sv.reconcile(); save(check, OUT / 'data_quality/sql_reconciliation_dev.csv'); assert (check.status == 'PASS').all(), check
    return calendar, prices, skus, fact, product, dates, classes, check


def matrices(fact, product, dates, last_day):
    names = product.sku_id.to_numpy(); Y, P = ft.to_matrices(fact, names, last_day)
    static = pd.DataFrame({'sku': np.arange(len(names)), 'dept': pd.factorize(product.dept_id, sort=True)[0], 'cat': pd.factorize(product.cat_id, sort=True)[0]})
    return Y, P, ft.calendar_arrays(dates), static, names


def extend_calendar(cal, needed):
    """Weekly updates look up to 21 days past the test window. The M5 calendar stops there, so add dates, the SNAP rule and 4 July."""
    if len(cal) >= needed: return cal
    d = pd.date_range(d_to_date(len(cal) + 1), periods=needed - len(cal)); none = cal.loc[cal.event_type == 0, 'event_name'].iloc[0]
    x = pd.DataFrame({'dow': d.dayofweek + 1, 'month': d.month, 'dom': d.day, 'week': d.isocalendar().week.astype(int).to_numpy(), 'snap': (d.day <= 10).astype(int), 'event_type': 0, 'event_name': none})
    known = cal[(cal.month == 7) & (cal.dom == 4)].iloc[0]; x.loc[(x.month == 7) & (x.dom == 4), ['event_type', 'event_name']] = [known.event_type, known.event_name]
    return pd.concat([cal, x[cal.columns]], ignore_index=True)


def backtest(Y, P, cal, static, names):
    """All nine models on four rolling-origin folds, then the pre-declared selection rule."""
    fc = mo.Forecaster(Y, P, cal, static, names); parts = []
    for k, (a, b) in enumerate(SPLIT['validation_folds'], 1):
        for m in mo.ALL_MODELS:
            parts.append(ev.to_long(fc.forecast(m, a - 1), Y[:, a - 1:b], a - 1, m, k, names).assign(mase_scale=np.repeat(ev.mase_scale(Y, a - 1), H)))
    val = pd.concat(parts, ignore_index=True); save(val, OUT / 'forecasts/validation_predictions.parquet')
    seconds = pd.DataFrame(fc.times).groupby('model', as_index=False).seconds.mean()
    champion, ranked = ev.select_champion(ev.by(val, ['model']), seconds, CFG['selection_rule']['tie_tolerance_pts'])
    return val, champion, ranked.sort_values('WAPE_pct')


def segment_tables(pred, product, prefix, names):
    x = pred.merge(product[SEGMENTS], on='sku_id')
    for key, name in names.items(): save(ev.by(x, ['model', key]), OUT / f'evaluation/{prefix}_by_{name}.csv')


def recommend(F, sigma, a, product):
    position = (a.sim_opening_on_hand + a.sim_opening_on_order).to_numpy(); p = inv.plan(F, sigma, a, position)
    r = a.merge(product[['sku_id', 'dept_id', 'xyz_class', 'abc_xyz', 'demand_pattern']], on='sku_id', validate='1:1')
    r.insert(0, 'forecast_origin', d_to_date(ORIGIN).date()); r['forecast_error_sigma'], r['sim_backorders'], r['inventory_position'] = sigma, 0, position
    for k, v in p.items(): r[k] = np.round(v, 3)
    r['risk_status'] = inv.risk_status(position, p); r = r.rename(columns={'order_qty': 'recommended_order_qty'})
    r['recommended_order_value_usd'] = (r.recommended_order_qty * r.sim_unit_cost_usd).round(2)
    r['projected_receipt_date'] = [d_to_date(ORIGIN + l).date() if q else None for l, q in zip(r.sim_lead_time_days, r.recommended_order_qty)]
    r['days_of_cover'] = (position / np.maximum(p['forecast_daily'], 1e-9)).round(1); below = r.risk_status == 'Below reorder point'
    r['priority'] = np.select([r.recommended_order_qty == 0, below & (r.abc_class == 'A'), below], ['No order', '1 - Critical', '2 - High'], '3 - Normal')
    r['record_type'] = 'Forecast-based recommendation on SIMULATED stock; not an actual purchase order'; return r


def charts(ranked, test_table, champion, scenarios):
    viz.style()
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8))
    for ax, d, t in ((axs[0], ranked, 'Validation WAPE % (four folds)'), (axs[1], test_table, 'Held-out WAPE % (28 days)')):
        viz.hbar(ax, d.model.tolist(), d.WAPE_pct, highlight=champion); ax.set_title(t); ax.set_xlabel('lower is better')
    fig.suptitle(LABEL if args.synthetic else 'M5 study, store CA_1, 200 SKUs', fontsize=9, color=viz.INK2, x=.01, ha='left'); fig.tight_layout(); fig.savefig(SUMMARY / 'model_comparison.png', dpi=150); plt.close(fig)
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.2)); names = {'HistoricalAverage': ('91-day average', viz.AQUA), 'SeasonalNaive': ('Seasonal naive', viz.BLUE), 'Champion': (f'{champion} forecast', viz.ORANGE)}; order = list(inv.icfg()['scenarios'])[::-1]
    for ax, col, t in ((axs[0], 'total_relevant_cost_usd', 'Simulated relevant cost, USD'), (axs[1], 'unit_fill_rate_pct', 'Simulated unit fill rate, %')):
        w = scenarios.pivot(index='scenario', columns='policy', values=col).loc[order]
        for i, (p, (n, c)) in enumerate(names.items()): ax.scatter(w[p], np.arange(len(w)) + (i - 1) * .18, color=c, s=42, label=n, zorder=3)
        ax.set_yticks(range(len(w)), w.index); ax.set_title(t); ax.grid(axis='y', visible=False)
    axs[0].legend(fontsize=8, loc='upper center', bbox_to_anchor=(.5, -.1), ncol=3); axs[1].set_yticklabels([])
    fig.suptitle(LABEL if args.synthetic else 'M5 study: simulated outcomes, not realized savings', fontsize=9, color=viz.INK2, x=.01, ha='left'); fig.tight_layout(); fig.savefig(SUMMARY / 'policy_scenarios.png', dpi=150); plt.close(fig)


def export_power_bi():
    if args.synthetic:                                        # the frozen exporter names the M5 store and dates; relabel them for the demo
        build = pb.build
        def demo_build():
            T = build(); T['DimLocation'] = pd.DataFrame({'location_id': [CFG['scope']['store_id']], 'store_name': ['Fictional demo store'], 'state_code': ['XX'], 'country': ['Fictional']}); return T
        pb.build = demo_build; last, origin = str(d_to_date(TEST_HI).date()), str(d_to_date(ORIGIN).date())
        pb.GRAIN = {k: v.replace('2016-06-19', last).replace('2016-05-22', origin) for k, v in pb.GRAIN.items()}
        pb.DEF['snap_ca'] = 'Fictional benefit day (name kept for schema compatibility)'; pb.O_ = 'Synthetic'
    _, check = pb.export(); save(check, OUT / 'powerbi/export_verification.csv'); assert check.violations.sum() == 0, check


def main():
    manifest = MODELS / 'freeze_manifest.json'
    if manifest.exists(): sys.exit('This folder is already frozen. Use a new folder for a full rebuild.')
    set_seeds(); calendar, prices, skus, fact, product, dates, classes, sql_dev = prepare(); n = len(product)
    Y, P, cal, static, names = matrices(fact, product, dates, ORIGIN)
    val, champion, ranked = backtest(Y, P, cal, static, names); save(ranked, OUT / 'evaluation/validation_summary.csv')
    segment_tables(val, product, 'validation', {'cat_id': 'category', 'abc_class': 'abc', 'xyz_class': 'xyz', 'demand_pattern': 'demand_pattern', 'horizon': 'horizon', 'fold': 'fold'})
    own = val[val.model == champion]; quantiles = ev.residual_quantiles(own, LEVELS); save(quantiles, MODELS / 'champion_interval_quantiles.parquet')
    save({'champion': champion, 'selection_rule': CFG['selection_rule'], 'contenders': ranked[ranked.contender].model.tolist()}, MODELS / 'champion_profile.json')

    # Final fit, forecasts and assumptions, all written and hashed before the held-out file is opened
    fc = mo.Forecaster(Y, P, cal, static, names); models = list(dict.fromkeys([champion, 'ETS_HoltWinters', 'MovingAverage28', 'SeasonalNaive', 'Naive']))
    frozen = pd.concat([ev.to_long(fc.forecast(m, ORIGIN), np.full((n, H), np.nan), ORIGIN, m, 0, names).drop(columns=['actual', 'fold']) for m in models], ignore_index=True); save(frozen, OUT / 'forecasts/test_forecasts_frozen.parquet')
    assumptions = inv.build_assumptions(product, pol.avg91(Y, ORIGIN), P[:, ORIGIN - 1]); save(assumptions, OUT / 'inventory/inventory_assumptions_by_sku.csv')
    files = sorted([*ROOT.glob('src/*.py'), *CONFIG.glob('*.json'), *PROCESSED.glob('*.parquet'), MODELS / 'champion_profile.json', MODELS / 'champion_interval_quantiles.parquet', OUT / 'forecasts/test_forecasts_frozen.parquet', OUT / 'inventory/inventory_assumptions_by_sku.csv'])
    save({'champion': champion, 'files': {str(f.relative_to(ROOT)): sha256(f) for f in files}}, manifest)

    # Held-out test
    fact_test, _ = dp.build_fact(dp.load_sealed_test(unlock=True), prices, calendar, skus, TEST_LO, TEST_HI); save(fact_test, PROCESSED / 'fact_sales_test.parquet')
    full = pd.concat([fact, fact_test], ignore_index=True); save(full, PROCESSED / 'fact_sales_full.parquet')
    sql_test = sv.reconcile('fact_sales_test.parquet', 'sales_test_evaluation.csv'); save(sql_test, OUT / 'data_quality/sql_reconciliation_test.csv'); assert (sql_test.status == 'PASS').all(), sql_test
    test = frozen.merge(fact_test[['sku_id', 'd', 'units_sold']].rename(columns={'d': 'target_d', 'units_sold': 'actual'}), on=['sku_id', 'target_d'], validate='m:1'); assert len(test) == len(frozen)
    test['mase_scale'] = test.sku_id.map(dict(zip(names, ev.mase_scale(Y, ORIGIN))))
    test = pd.concat([ev.add_intervals(test[test.model == champion], quantiles, LEVELS), test[test.model != champion]], ignore_index=True); save(test, OUT / 'forecasts/test_predictions_vs_actuals.parquet')
    table = ev.by(test, ['model']).sort_values('WAPE_pct'); save(table, OUT / 'evaluation/test_summary.csv'); segment_tables(test, product, 'test', {k: k for k in SEGMENTS + ['horizon']})
    coverage = test[test.model == champion][['covered_80', 'covered_95']].astype(float).mean()
    err = test.assign(ae=(test.forecast - test.actual).abs()).pivot_table(index='sku_id', columns='model', values='ae', aggfunc='sum').loc[names]; actual = fact_test.groupby('sku_id').units_sold.sum().loc[names].to_numpy()
    ix = np.random.default_rng(42).integers(0, n, (4000, n)); diff = (err['MovingAverage28'] - err[champion]).to_numpy(); draws = 100 * diff[ix].sum(1) / actual[ix].sum(1)

    # Recommendations and simulation
    F0 = frozen[frozen.model == champion].sort_values(['sku_id', 'horizon']).forecast.to_numpy().reshape(n, H); rec = recommend(F0, pol.daily_rmse(own, names), assumptions, product); save(rec, OUT / 'inventory/replenishment_recommendations.csv')
    Yf, Pf = ft.to_matrices(full, names, TEST_HI); live = mo.Forecaster(Yf, Pf, extend_calendar(cal, TEST_HI + H), static, names); live.ml = fc.ml     # same fitted weights, newer inputs
    F, sigma, a = pol.setup(live, champion, ORIGIN, TEST_HI - ORIGIN, val, product, Pf[:, ORIGIN - 1]); assert np.allclose(F['Champion'][0], F0, atol=1e-3)
    ledger, orders, perf, scen, broken = pol.compare(Yf[:, ORIGIN:TEST_HI].astype(int), F, sigma, a, inv.icfg()['scenarios'], ORIGIN); assert broken.violations.sum() == 0
    for x, f in ((ledger, 'daily_ledger.parquet'), (perf, 'policy_performance_by_sku.csv'), (scen, 'scenario_summary.csv'), (broken, 'simulation_verification.csv')): save(x, OUT / 'simulation' / f)
    base = perf[perf.scenario == 'Base']; boot = {q: pol.bootstrap_diff(base, 'Champion', q) for q in ('HistoricalAverage', 'SeasonalNaive')}
    export_power_bi(); charts(ranked, table, champion, scen)

    # Aggregate results only; no SKU appears in this folder
    cols = ['model', 'WAPE_pct', 'MAE', 'RMSE', 'MASE', 'aggregate_bias_pct']; save(ranked[cols + ['contender']].round(4), SUMMARY / 'validation_metrics.csv'); save(table[cols].round(4), SUMMARY / 'held_out_metrics.csv'); save(scen.round(4), SUMMARY / 'scenario_summary.csv')
    save(pd.crosstab(product.abc_class, product.xyz_class).reset_index(), SUMMARY / 'abc_xyz_counts.csv')
    save({'data': LABEL, 'skus': n, 'sku_days': len(full), 'first_date': str(d_to_date(1).date()), 'last_date': str(d_to_date(TEST_HI).date()), 'champion': champion, 'contenders': ranked[ranked.contender].model.tolist(),
          'held_out_wape_pct': table.set_index('model').WAPE_pct.round(2).to_dict(), 'champion_bias_pct': round(float(table.set_index('model').loc[champion].aggregate_bias_pct), 2),
          'wape_points_better_than_28_day_average': {'difference': round(100 * diff.sum() / actual.sum(), 2), 'ci95': np.quantile(draws, [.025, .975]).round(2).tolist()}, 'interval_coverage_pct': (100 * coverage).round(1).to_dict(),
          'demand_patterns': product.demand_pattern.value_counts().to_dict(), 'orders_recommended': int((rec.recommended_order_qty > 0).sum()), 'units_recommended': int(rec.recommended_order_qty.sum()), 'recommended_value_usd_simulated': round(float(rec.recommended_order_value_usd.sum()), 2),
          'base_scenario_simulated': scen[scen.scenario == 'Base'].set_index('policy')[['unit_fill_rate_pct', 'cycle_service_level_pct', 'lost_units', 'avg_inventory_capital_usd', 'total_relevant_cost_usd']].round(2).to_dict('index'),
          'cost_difference_champion_minus_usd': {k: {a: round(b, 2) for a, b in v.items()} for k, v in boot.items()}, 'sql_checks_passed': int((sql_dev.status == 'PASS').sum() + (sql_test.status == 'PASS').sum()), 'simulation_violations': int(broken.violations.sum())}, SUMMARY / 'summary.json')
    print((SUMMARY / 'summary.json').read_text())


if __name__ == '__main__': main()
