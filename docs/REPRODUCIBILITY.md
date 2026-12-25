# Reproducibility

Python 3.12. Exact package versions are in `requirements.txt`; the random seed is 42 (2026 for the synthetic generator).

## Synthetic demonstration (no data needed)
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest tests        # tests that need M5 data are skipped with a reason
python demo/run_demo.py       # about 90 seconds on 16 cores; longer on a laptop
```
Results go to `demo/results`. A rerun on a second Linux machine with Python 3.13 and 2 cores gave exactly the same summary. Python 3.13 prints joblib clean-up warnings ("unknown resource type"); they do not affect the results. macOS and Windows were not tested.

## The M5 study
1. Read and accept the [M5 rules](https://www.kaggle.com/competitions/m5-forecasting-accuracy/rules). The data may not be redistributed.
2. `python scripts/download_data.py` fetches the files to `data/raw` (about 360 MB) and records checksums. Compare them with [DATA_PROVENANCE.md](DATA_PROVENANCE.md).
3. `python scripts/run_pipeline.py` rebuilds everything in `data/`, `models/` and `outputs/`, all of which Git ignores.

**Checked:** The equivalent script, scripts/run_pipeline.py, was run from the raw M5 files in a clean folder on 2026-12-25 and reproduced the champion, all held-out WAPE values, the recommendations and the simulated costs. The original research notebook has not been run end to end with Run All.

## Freeze
Before the held-out file was opened, 31 files (inputs, code, configuration, model, forecasts, assumptions) were hashed. [FREEZE_MANIFEST_HASHES.json](FREEZE_MANIFEST_HASHES.json) lists them. The modules in `src/` and the files in `config/` here are byte-identical to the frozen ones, so anyone can check:
```bash
sha256sum src/*.py config/*.json
```
