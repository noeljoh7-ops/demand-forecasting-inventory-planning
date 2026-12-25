# Forecast evaluation report

Error = forecast - actual; positive bias means over-forecasting. WAPE is pooled over all SKU-days and is an error ratio, not an accuracy percentage.

## Rolling-origin validation (4 folds x 28 days, 2016-02-01 to 2016-05-22, 200 SKUs)
| Model | WAPE % | MAE | RMSE | MASE | Mean bias (units) | Aggregate bias % |
|---|---|---|---|---|---|---|
| HistGradientBoosting | 60.46 | 1.440 | 2.690 | 0.876 | -0.040 | -1.68 |
| XGBoost | 60.50 | 1.441 | 2.706 | 0.874 | -0.039 | -1.62 |
| Ensemble_ETS_XGB | 60.72 | 1.447 | 2.721 | 0.877 | -0.015 | -0.61 |
| ETS_HoltWinters | 62.51 | 1.489 | 2.838 | 0.893 | +0.010 | +0.40 |
| MovingAverage28 | 63.54 | 1.514 | 2.812 | 0.905 | -0.003 | -0.13 |
| CrostonSBA | 65.09 | 1.551 | 2.866 | 0.931 | -0.044 | -1.86 |
| SES | 65.33 | 1.556 | 2.976 | 0.915 | +0.110 | +4.63 |
| SeasonalNaive | 76.03 | 1.811 | 3.566 | 1.060 | -0.048 | -2.00 |
| Naive | 87.66 | 2.088 | 4.054 | 1.185 | +0.526 | +22.10 |

**Champion: XGBoost.** HistGradientBoosting had a marginally lower WAPE (60.46). Both were inside the 0.25-point tie band, so the pre-declared tie-break (smaller absolute aggregate bias) decided. The two are practically equivalent.

## Held-out test (28 days, 2016-05-23 to 2016-06-19), forecasts frozen before the file was opened
| Model | WAPE % | MAE | RMSE | MASE | Mean bias (units) | Aggregate bias % |
|---|---|---|---|---|---|---|
| XGBoost | 60.69 | 1.515 | 2.750 | 0.920 | -0.000 | -0.01 |
| ETS_HoltWinters | 62.11 | 1.550 | 2.934 | 0.940 | -0.041 | -1.63 |
| MovingAverage28 | 63.01 | 1.573 | 3.126 | 0.940 | -0.176 | -7.06 |
| SeasonalNaive | 77.85 | 1.943 | 4.124 | 1.125 | -0.128 | -5.13 |
| Naive | 87.44 | 2.182 | 4.306 | 1.201 | +0.504 | +20.20 |

## What the results support
- The champion's test WAPE (60.7%) is close to its validation WAPE (60.5%), so there is no sign of overfitting to the validation period.
- It beats the seasonal naive by 17.2 WAPE points, and is better on 144 of 200 SKUs.
- Its lead over the 28-day moving average is modest: 2.3 points, with a 95% SKU-bootstrap interval of -0.3 to 5.4. The interval includes zero, so this 28-day test alone does not prove an advantage over that simple model.

## Limitations
- Daily SKU-level error is high in absolute terms. Most SKUs are intermittent or lumpy; class C WAPE exceeds 100%.
- Near-zero aggregate bias hides offsetting segment bias: class A -1.6%, class B +14.8%, class C -9.9%; FOODS -1.7%, HOUSEHOLD +2.8%, HOBBIES +10.5%.
- Intervals under-cover: nominal 80% and 95% intervals covered 72.0% and 88.5% of test days. They are not calibrated and are too narrow, most of all for lumpy items.
- Sales understate demand during stockouts. One store and one 28-day test window; no claim beyond that scope.
