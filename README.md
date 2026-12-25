# Demand Forecasting & Inventory Planning

End-to-end retail demand forecasting and inventory planning pipeline using Python, XGBoost, time-series backtesting, inventory simulation and Power BI.

**Author:** Noel John Thomas · **Version:** 1.0.0 · **Code licence:** MIT · **Data:** M5 is restricted and not included; a synthetic demo runs without it

> Educational portfolio project. It is not a Walmart deployment, and every inventory and cost figure is **simulated**, not a realized saving.

## 1. Executive overview

The project forecasts daily demand for 200 products at one store, 28 days ahead, then tests whether better forecasts lead to better replenishment decisions.

| Question | Answer from the frozen 28-day held-out test |
|---|---|
| Which model had the lowest error? | XGBoost, WAPE 60.69%, against 77.85% for the seasonal naive (17.16 points lower, a 22.04% relative reduction) |
| Does it clearly beat a simple average? | No. The 28-day average scored 63.01%. The 2.3-point gap has a 95% interval of -0.3 to 5.4 |
| Did it improve simulated inventory results? | Against a seasonal-naive policy, yes: 10.4% lower relevant cost and 20.5% fewer lost units |
| Against a 91-day average policy? | No. The average cost slightly less (USD 1,255 against 1,273) with almost the same fill rate |
| What would I recommend? | Keep the 91-day average as the default policy and test XGBoost over a longer window before switching |

WAPE is an **error** measure (lower is better). It is not an accuracy percentage.

![Model comparison on validation and held-out data](results/m5_aggregate/model_comparison.png)

## 2. Business problem

Retailers lose sales when they hold too little stock and tie up cash when they hold too much. Planners must decide, for each product, how much to order and when, with uncertain demand and supplier delays. A more complex forecast is worth its upkeep only if it improves those decisions.

## 3. Project objectives

- Build a traceable data model from raw daily sales.
- Compare nine forecasting models fairly, without leaking future data.
- Turn forecasts into safety stock, reorder points and order quantities.
- Simulate competing policies on identical demand, stock, lead times and costs.
- Report the results in Power BI, including the unfavourable ones.

## 4. Key features

- Nine models: naive, seasonal naive, 28-day average, SES, Holt-Winters, Croston-SBA, histogram gradient boosting, XGBoost, and a Holt-Winters + XGBoost ensemble.
- Four rolling-origin validation folds and one sealed held-out test, with a SHA-256 freeze before the test file was opened.
- DuckDB SQL checks that reconcile every processed table with the raw files.
- ABC-XYZ and demand-pattern classification.
- A lost-sales inventory simulator: 3 policies, 8 scenarios, 11 reconciliation checks per run.
- A star schema for Power BI: 6 dimensions, 6 facts, 63 DAX measures.
- A synthetic demo that runs the same code from start to finish.

## 5. Technology stack

Python 3.12, pandas, NumPy, DuckDB (SQL), statsmodels, scikit-learn, XGBoost, SciPy, Matplotlib, pytest, Power BI (DAX, TMDL, Power Query).

## 6. System architecture

```mermaid
flowchart TD
    A[Sales, prices, calendar] --> B[Data model and SKU sampling]
    B --> C{DuckDB checks}
    C --> D[ABC-XYZ classes]
    C --> E[Leakage-safe features]
    E --> F[Rolling-origin backtests]
    F --> G[Champion selection]
    G --> H[SHA-256 freeze]
    H --> I[Held-out test]
    H --> J[Replenishment plan]
    J --> K[Inventory simulation]
    D --> J
    I --> L[Star-schema exports]
    K --> L
    L --> M[Power BI report]
```

## 7. Data engineering methodology

- Wide daily sales are reshaped to one row per product and day: 366,710 SKU-days.
- Days before a product's first listed price are excluded instead of being counted as zero demand.
- Prices and calendar events are joined by retail week and date.
- Fifteen SQL checks compare totals, keys, dates and every SKU-day with the raw files. All 15 passed on development data, and all 15 again on held-out data.

See [docs/DATA_QUALITY_REPORT.md](docs/DATA_QUALITY_REPORT.md).

## 8. Dataset provenance and usage restrictions

The study uses the M5 Forecasting dataset (30,490 item-store series, 29 January 2011 to 19 June 2016), limited to store CA_1 and 200 sampled products. Its [rules](https://www.kaggle.com/competitions/m5-forecasting-accuracy/rules) allow non-commercial, academic and educational use and **forbid redistribution**. This repository therefore holds no M5 records, no product-level results, no trained model and no report screenshots.

See [docs/DATA_PROVENANCE.md](docs/DATA_PROVENANCE.md) and [docs/DATA_LICENSE_REVIEW.md](docs/DATA_LICENSE_REVIEW.md).

## 9. Time-series validation design

```mermaid
flowchart LR
    T["Training<br/>to 31 Jan 2016"] --> F1["Fold 1<br/>28 days"] --> F2["Fold 2<br/>28 days"] --> F3["Fold 3<br/>28 days"] --> F4["Fold 4<br/>28 days"] --> Z["Freeze"] --> H["Held-out test<br/>23 May to 19 Jun 2016"]
```

Each fold trains only on days before it. Product sampling, ABC-XYZ classes and hyperparameters use only the training period.

## 10. Forecasting model comparison

| Family | Models | Why included |
|---|---|---|
| Baselines | Naive, seasonal naive, 28-day average | The bar any complex model must clear |
| Statistical | SES, Holt-Winters, Croston-SBA | Level, weekly pattern and intermittent demand |
| Machine learning | Histogram gradient boosting, XGBoost (Tweedie) | One global model across products, with price and calendar features |
| Combination | Holt-Winters + XGBoost | Tests whether averaging helps |

## 11. Data leakage prevention

- Every feature for forecast origin *o* reads only days up to *o*. The model predicts all 28 days directly, so no later actuals are fed back.
- Tests overwrite all later sales and prices with nonsense values and confirm that features, forecasts and product selection do not change.
- The held-out file sits behind a guard that raises an error unless it is explicitly unlocked.
- Forecasts for the test were written and hashed before that file was opened.

## 12. Forecast model selection

The rule was fixed in advance: take the lowest pooled validation WAPE. Models within 0.25 points of the best count as tied; among them choose the smallest absolute bias, then the shortest runtime.

Histogram gradient boosting had the lowest validation WAPE (60.46%) and XGBoost was just behind (60.50%), inside the tie band. XGBoost had the smaller absolute bias (1.62% against 1.68%), so the rule chose it. The two are practically equivalent.

## 13. Evaluation methodology

- **WAPE** = sum of absolute errors / sum of actual units, pooled over all SKU-days. It is never an average of product percentages.
- **Bias** = sum of (forecast - actual) / sum of actual units. Positive means over-forecasting.
- MAE, RMSE and MASE are reported as well. Uncertainty comes from bootstrapping products.

## 14. Forecasting results

Held-out test, 200 products, 28 days:

| Model | WAPE | Bias |
|---|---:|---:|
| **XGBoost** | **60.69%** | -0.01% |
| Holt-Winters | 62.11% | -1.63% |
| 28-day moving average | 63.01% | -7.06% |
| Seasonal naive | 77.85% | -5.13% |
| Naive | 87.44% | +20.20% |

- Near-zero total bias hides offsetting errors: class B products were over-forecast by 14.8% and class C under-forecast by 9.9%.
- Error depends heavily on volume: 48.8% for class A products and 111.3% for class C.
- Prediction intervals were too narrow. The nominal 80% band covered 72.0% of days and the 95% band 88.5%.

Full tables: [docs/FORECAST_EVALUATION_REPORT.md](docs/FORECAST_EVALUATION_REPORT.md).

## 15. Inventory optimization methodology

Stock is reviewed weekly. When the inventory position falls to the review-adjusted reorder point, an order raises it to the order-up-to level, rounded to pack size. Unmet demand is lost. M5 contains no stock, lead-time or cost data, so these inputs are documented assumptions in [config/inventory_config.json](config/inventory_config.json).

## 16. ABC-XYZ segmentation

ABC ranks products by sales value (80% and 95% cut-offs). XYZ ranks them by weekly variability (coefficient of variation of 0.5 and 1.0).

| | X: stable | Y: variable | Z: erratic | Total |
|---|---:|---:|---:|---:|
| **A** | 62 | 23 | 8 | 93 |
| **B** | 18 | 32 | 7 | 57 |
| **C** | 3 | 30 | 17 | 50 |

Service targets follow the ABC class: 98%, 95% and 90%.

## 17. Safety stock and reorder point calculations

With lead time *L*, review period *R* = 7 days, service factor *z* and daily forecast error σ:

| Quantity | Formula |
|---|---|
| Safety stock over lead time | z × σ × √L |
| Reorder point | forecast demand over L + z × σ × √L |
| Review-adjusted reorder point (order trigger) | forecast demand over L + R + z × σ × √(L + R) |
| Order-up-to level | order trigger + economic order quantity, capped at 28 days of demand |
| Economic order quantity | √(2 × annual demand × order cost / annual holding cost per unit) |

## 18. Inventory simulation

All three policies face the same demand, opening stock, lead times and costs over the held-out 28 days.

| Simulated, base scenario | XGBoost | 91-day average | Seasonal naive |
|---|---:|---:|---:|
| Unit fill rate | 93.65% | 93.60% | 92.02% |
| Cycle service level | 90.8% | 91.2% | 90.5% |
| Lost units | 887 | 894 | 1,116 |
| Average inventory capital (USD) | 22,855 | 22,062 | 24,648 |
| Total relevant cost (USD) | 1,273 | 1,255 | 1,420 |
| Stock and open orders at the end (USD) | 34,741 | 32,374 | 43,710 |

The XGBoost cost difference is USD -147 against the seasonal naive (95% interval -273 to -69) and USD +18 against the 91-day average (-13 to 63). The ending position is not part of relevant cost. XGBoost finished with more money committed than the 91-day average, which weakens its case further.

![Simulated cost and fill rate in eight scenarios](results/m5_aggregate/policy_scenarios.png)

At the forecast origin the XGBoost plan recommends orders for 140 products: 11,433 units, about USD 20,617 at assumed procurement cost. These are recommendations on simulated stock, not purchase orders.

## 19. Business findings

1. **The simple average is a competitive operating choice.** It matched XGBoost on service and cost, and it is easier to run and explain.
2. **A better forecast is not automatically a better policy:**
   - An order covers two to four weeks, so daily over- and under-forecasts largely cancel out.
   - Pack sizes, minimum orders and weekly reviews round away small forecast gains.
   - Safety stock already absorbs moderate forecast error.
   - Opening stock and lead time set many early outcomes before any forecast can act.
3. **Lead time matters more than the policy here.** Seven extra days raised simulated cost by 68% to 78%, depending on the policy, far more than any difference between policies.
4. **A poor forecast still hurts.** The seasonal naive policy held more stock, lost more sales and cost more.

## 20. Power BI report architecture

A private five-page report was built in the Power BI Service: overview, forecasting, inventory health, ABC-XYZ and scenarios. It stays private because it contains M5 records. Of 427 measure values compared with the Python results, 424 matched exactly and 3 differed only through export rounding.

```mermaid
erDiagram
    DimDate ||--o{ FactHistoricalSales : date
    DimProduct ||--o{ FactHistoricalSales : sku
    DimLocation ||--o{ DimProduct : store
    DimDate ||--o{ FactForecast : target_date
    DimProduct ||--o{ FactForecast : sku
    DimModel ||--o{ FactForecast : model
    DimModel ||--o{ FactForecastEvaluation : model
    DimProduct ||--o{ FactInventoryRecommendation : sku
    DimDate ||--o{ FactInventorySimulation : date
    DimProduct ||--o{ FactInventorySimulation : sku
    DimScenario ||--o{ FactInventorySimulation : scenario
    DimPolicy ||--o{ FactInventorySimulation : policy
    DimProduct ||--o{ FactScenarioPerformance : sku
    DimScenario ||--o{ FactScenarioPerformance : scenario
    DimPolicy ||--o{ FactScenarioPerformance : policy
```

The [powerbi/](powerbi) folder has the measures, model definition, page design and steps to rebuild the model on synthetic data.

## 21. Synthetic demonstration

```bash
pip install -r requirements.txt
python demo/run_demo.py
```

The generator invents 120 fictional products from a fixed seed and never reads M5. The pipeline then samples 50 of them. **Demo results are separate from the study and do not reproduce or predict it.** In the demo the ensemble is chosen as champion, and in the base scenario the 91-day average policy is again slightly cheaper than the champion. Details: [demo/README.md](demo/README.md).

## 22. Reproducibility

`python -m pytest tests` runs without private data. The modules in `src/` and files in `config/` are byte-identical to the frozen versions and can be checked against [the published hashes](docs/FREEZE_MANIFEST_HASHES.json). To rerun the M5 study with your own copy of the data, see [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

## 23. Repository structure

```text
config/      frozen study configuration
src/         pipeline modules (data, SQL checks, features, models, evaluation, inventory, exports)
scripts/     M5 download and end-to-end pipeline
demo/        synthetic data generator, demo configuration and demo results
tests/       automated tests; those needing M5 data are skipped without it
results/     aggregate M5 findings only
powerbi/     DAX measures, TMDL model, report design, rebuild guide
docs/        reports, provenance, licence review, limitations, hashes
```

## 24. Known limitations

- One store, one 28-day test window, and lead times of up to 21 days.
- Sales can hide stockouts, so true demand is probably understated.
- Prediction intervals under-cover and were not recalibrated.
- Stock, lead times and costs are assumptions.
- The calendar was extended after the freeze and left out one event; a sensitivity run shows no change in cost or lost units.
- The Power BI data is static, and mobile layout and accessibility were not tested.

The full list is in [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## 25. Future improvements

- Test over several held-out periods and more stores.
- Calibrate intervals with conformal prediction on development data.
- Forecast demand over the lead time directly, since that is what an order depends on.
- Model uncertain lead times and supplier failures.
- Use real stock and cost records where a partner can supply them.

## 26. Author and licensing

Noel John Thomas, [github.com/noeljoh7-ops](https://github.com/noeljoh7-ops).

The code is released under the [MIT Licence](LICENSE). It does not cover the M5 data or third-party software; see [NOTICE.md](NOTICE.md).
