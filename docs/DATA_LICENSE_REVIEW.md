# Dataset licence and redistribution review

Reviewed on 2026-12-25 against the official [M5 Forecasting - Accuracy rules](https://www.kaggle.com/competitions/m5-forecasting-accuracy/rules). This is a good-faith reading, not legal advice.

| Question | What the rules say | Decision |
|---|---|---|
| Permitted use | Non-commercial purposes, including academic research and education (7A) | This is a non-commercial educational portfolio project |
| Redistribution | Publishing, redistributing or otherwise providing the data to non-participants is forbidden (7B) | No M5 file, extract or row-level derivative is published |
| Safeguards | Reasonable measures must keep the data from people who have not accepted the rules (7B) | Data, trained model and the Power BI report stay private |
| Own code | Public sharing of competition code is allowed; participants who share are asked to post it on Kaggle too (8B). The competition closed in 2020 and this project made no submission | Published under MIT |
| Aggregate findings | Not addressed directly | Portfolio-level metrics are published as research findings. They do not reveal any product's or day's sales |
| Trained models, SKU-level forecasts and simulations | Not addressed directly | Treated as restricted and withheld |

## Not in this repository
Raw M5 files; processed or row-level sales and prices; SKU lists and SKU-level metrics; SKU-level forecasts; trained models; replenishment and simulation tables; Power BI exports, import scripts with embedded data, report files and report screenshots; the research notebook, whose outputs show M5 records.

## Published instead
Source code, configuration, tests, SHA-256 hashes of the frozen artifacts, aggregate results, and a demonstration on independently generated synthetic data.
