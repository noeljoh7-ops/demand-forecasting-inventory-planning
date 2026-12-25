"""Run the full pipeline on synthetic data: python demo/run_demo.py

Builds an isolated workspace (demo/workspace), copies the unmodified src/ package next to the demo configuration, generates
the data, runs scripts/run_pipeline.py and copies the results to demo/results. Demo results say nothing about the M5 study.
"""
import json, pathlib, shutil, subprocess, sys

DEMO = pathlib.Path(__file__).resolve().parent
REPO = DEMO.parent
sys.path.insert(0, str(DEMO))
from generate_synthetic_data import generate


def main(workspace=DEMO / 'workspace', results=DEMO / 'results'):
    workspace = pathlib.Path(workspace)
    if workspace.exists(): shutil.rmtree(workspace)
    shutil.copytree(REPO / 'src', workspace / 'src', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(DEMO / 'config', workspace / 'config')
    print('Generated', generate(workspace / 'data/raw'))
    subprocess.run([sys.executable, str(REPO / 'scripts/run_pipeline.py'), '--root', str(workspace), '--synthetic'], check=True)
    if results:
        results = pathlib.Path(results)
        if results.exists(): shutil.rmtree(results)
        shutil.copytree(workspace / 'outputs/summary', results)
        shutil.copytree(workspace / 'outputs/powerbi', results / 'powerbi')
        for f in (results / 'powerbi').glob('*.csv'):       # large tables ship as Parquet only
            if f.stat().st_size > 400_000: f.unlink()
        for f in (results / 'powerbi').glob('*.parquet'):   # small tables ship as CSV only
            if f.with_suffix('.csv').exists(): f.unlink()
    return json.loads((workspace / 'outputs/summary/summary.json').read_text())


if __name__ == '__main__': print(json.dumps(main(), indent=1))
