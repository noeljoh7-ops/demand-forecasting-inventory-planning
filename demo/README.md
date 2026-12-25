# Synthetic demonstration

**Everything here is invented.** `generate_synthetic_data.py` draws 120 fictional products from a probability model with a fixed seed: steady, seasonal, intermittent and lumpy demand, weekend effects, promotions, holidays and staggered launches. It never reads M5 and was not fitted to it. File and column names follow the M5 layout only so that the unmodified pipeline can run.

```bash
python demo/run_demo.py
```

The script builds `demo/workspace`, runs the full pipeline and writes `demo/results`:

| File | Content |
|---|---|
| summary.json | Main results and check counts |
| validation_metrics.csv, held_out_metrics.csv | Model comparison |
| scenario_summary.csv, policy_scenarios.png | Simulated policies in eight scenarios |
| abc_xyz_counts.csv | Segment counts |
| powerbi/ | Star-schema tables for the Power BI rebuild |

## Results on synthetic data

| Model | Held-out WAPE |
|---|---:|
| Ensemble_ETS_XGB | 52.47% |
| ETS_HoltWinters | 53.46% |
| MovingAverage28 | 54.74% |
| SeasonalNaive | 70.32% |
| Naive | 75.07% |

| Policy, base scenario | Fill rate | Lost units | Relevant cost (simulated) |
|---|---:|---:|---:|
| 91-day average | 97.52% | 113 | 485.38 |
| Seasonal naive | 97.63% | 108 | 513.72 |
| Champion (ensemble) | 97.26% | 125 | 488.53 |

These numbers show that the pipeline works. They are not evidence about Walmart, and they do not reproduce the M5 study.
