"""Full session recovery: rebuild every in-memory object used by Stages 4 to 6 from saved artifacts, without retraining or re-running earlier stages."""
import json
import numpy as np, pandas as pd
from .common import PROCESSED, OUT, MODELS, CONFIG
from . import features as ft

def load_state():
    s = {'fact_dev': pd.read_parquet(PROCESSED/'fact_sales_dev.parquet'), 'dimdate': pd.read_parquet(PROCESSED/'dim_date.parquet'), 'classes': pd.read_parquet(PROCESSED/'abc_xyz_classification.parquet')}
    s['dimprod'] = pd.read_parquet(PROCESSED/'dim_product.parquet').sort_values('sku_id').reset_index(drop=True); s['SKUS'] = s['dimprod'].sku_id.to_numpy()
    s['Y'], s['P'] = ft.to_matrices(s['fact_dev'], s['SKUS'], 1941); s['cal'] = ft.calendar_arrays(s['dimdate'])
    s['static'] = pd.DataFrame({'sku': np.arange(len(s['SKUS'])), 'dept': pd.factorize(s['dimprod'].dept_id, sort=True)[0], 'cat': pd.factorize(s['dimprod'].cat_id, sort=True)[0]})
    if (p := OUT/'forecasts/validation_predictions.parquet').exists(): s['val'] = pd.read_parquet(p)
    if (p := MODELS/'champion_profile.json').exists(): s['profile'] = json.loads(p.read_text()); s['champion'] = s['profile']['champion']
    if (p := OUT/'evaluation/validation_summary.csv').exists(): s['ranked'] = pd.read_csv(p)
    if (p := CONFIG/'inventory_config.json').exists(): s['inv_config'] = json.loads(p.read_text())
    return s
