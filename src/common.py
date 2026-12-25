"""Paths, configuration, seeding, checksums, atomic saves, checkpoints and progress tracking."""
import os, sys, json, random, hashlib, pathlib, platform, datetime as dt
import importlib.metadata as md
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW, INTERIM, PROCESSED, REFERENCE = (ROOT/'data'/d for d in ('raw','interim','processed','reference'))
OUT, MODELS, DOCS, CONFIG = ROOT/'outputs', ROOT/'models', ROOT/'docs', ROOT/'config'
PACKAGES = ['pandas','numpy','duckdb','statsmodels','scikit-learn','xgboost','scipy','joblib','pyarrow','matplotlib','seaborn','pytest']

def load_config(): return json.loads((CONFIG/'project_config.json').read_text())
CFG = load_config()

def set_seeds(seed=None):
    seed = CFG['random_seed'] if seed is None else seed
    random.seed(seed); np.random.seed(seed); os.environ['PYTHONHASHSEED'] = str(seed)
    return seed

def d_to_date(d): return pd.Timestamp(CFG['split']['d1_date']) + pd.Timedelta(days=int(d)-1)

def sha256(path, block=1<<20):
    h = hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda: f.read(block), b''): h.update(b)
    return h.hexdigest()

def save(obj, path):
    """Atomic save: write to a temporary file, then rename. The format follows the extension."""
    path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name('.tmp_'+path.name)
    if path.suffix == '.parquet': obj.to_parquet(tmp, index=False)
    elif path.suffix == '.csv': obj.to_csv(tmp, index=False)
    elif path.suffix == '.json': tmp.write_text(json.dumps(obj, indent=1, default=str))
    else: tmp.write_text(obj)
    os.replace(tmp, path); return path

def checkpoint(path, fn, force=False):
    """Return the saved parquet when present, otherwise compute and save. Reports which of the two happened."""
    path = pathlib.Path(path)
    if path.exists() and not force:
        print(f'[recovered from saved artifact] {path.relative_to(ROOT)}'); return pd.read_parquet(path)
    obj = fn(); save(obj, path); print(f'[freshly computed] {path.relative_to(ROOT)}'); return obj

def record_versions():
    v = {'python': platform.python_version(), 'platform': platform.platform(), 'cpu_count': os.cpu_count(),
         'packages': {p: md.version(p) for p in PACKAGES}}
    save(v, CONFIG/'environment.json')
    save('\n'.join(f'{p}=={x}' for p, x in v['packages'].items())+'\n', ROOT/'requirements.txt'); return v

def log_progress(stage, status, note=''):
    """Update docs/PROJECT_PROGRESS.json and its Markdown view."""
    p = DOCS/'PROJECT_PROGRESS.json'
    d = json.loads(p.read_text()) if p.exists() else {}
    d[stage] = {'status': status, 'note': note, 'updated_utc': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}
    save(d, p)
    rows = '\n'.join(f"| {k} | {v['status']} | {v['note']} | {v['updated_utc']} |" for k, v in sorted(d.items()))
    save('# Project progress\n\n| Stage | Status | Note | Updated (UTC) |\n|---|---|---|---|\n'+rows+'\n', DOCS/'PROJECT_PROGRESS.md')
    return d[stage]
