# Power BI semantic model

Built privately in the Power BI Service. Import mode, 12 exported tables plus a calculated Insights table.
Definition: [model.tmdl](model.tmdl). Measures: [MEASURES.dax](MEASURES.dax) (63). Validation query: [VALIDATION_QUERY.dax](VALIDATION_QUERY.dax).

## Relationships (all many-to-one, single direction)
| From | To | Status |
|---|---|---|
| DimProduct.location_id | DimLocation.location_id | Active |
| FactHistoricalSales.date_key | DimDate.date_key | Active |
| FactHistoricalSales.sku_id | DimProduct.sku_id | Active |
| FactHistoricalSales.location_id | DimLocation.location_id | Inactive (USERELATIONSHIP) |
| FactForecast.target_date_key | DimDate.date_key | Active |
| FactForecast.forecast_origin_date_key | DimDate.date_key | Inactive (USERELATIONSHIP) |
| FactForecast.sku_id | DimProduct.sku_id | Active |
| FactForecast.model_id | DimModel.model_id | Active |
| FactForecastEvaluation.model_id | DimModel.model_id | Active |
| FactInventoryRecommendation.sku_id | DimProduct.sku_id | Active |
| FactInventoryRecommendation.forecast_origin_date_key | DimDate.date_key | Inactive (USERELATIONSHIP) |
| FactInventoryRecommendation.projected_receipt_date_key | DimDate.date_key | Inactive (USERELATIONSHIP) |
| FactInventorySimulation.date_key | DimDate.date_key | Active |
| FactInventorySimulation.sku_id | DimProduct.sku_id | Active |
| FactInventorySimulation.scenario_id | DimScenario.scenario_id | Active |
| FactInventorySimulation.policy_id | DimPolicy.policy_id | Active |
| FactScenarioPerformance.sku_id | DimProduct.sku_id | Active |
| FactScenarioPerformance.scenario_id | DimScenario.scenario_id | Active |
| FactScenarioPerformance.policy_id | DimPolicy.policy_id | Active |

```mermaid
erDiagram
  DimLocation ||--o{ DimProduct : "location_id"
  DimDate ||--o{ FactHistoricalSales : "date_key"
  DimProduct ||--o{ FactHistoricalSales : "sku_id"
  DimLocation ||--o{ FactHistoricalSales : "location_id (inactive)"
  DimDate ||--o{ FactForecast : "target_date_key"
  DimDate ||--o{ FactForecast : "forecast_origin_date_key (inactive)"
  DimProduct ||--o{ FactForecast : "sku_id"
  DimModel ||--o{ FactForecast : "model_id"
  DimModel ||--o{ FactForecastEvaluation : "model_id"
  DimProduct ||--o{ FactInventoryRecommendation : "sku_id"
  DimDate ||--o{ FactInventoryRecommendation : "forecast_origin_date_key (inactive)"
  DimDate ||--o{ FactInventoryRecommendation : "projected_receipt_date_key (inactive)"
  DimDate ||--o{ FactInventorySimulation : "date_key"
  DimProduct ||--o{ FactInventorySimulation : "sku_id"
  DimScenario ||--o{ FactInventorySimulation : "scenario_id"
  DimPolicy ||--o{ FactInventorySimulation : "policy_id"
  DimProduct ||--o{ FactScenarioPerformance : "sku_id"
  DimScenario ||--o{ FactScenarioPerformance : "scenario_id"
  DimPolicy ||--o{ FactScenarioPerformance : "policy_id"
```

## Date roles
| Role | Column | Relationship |
|---|---|---|
| Actual sales date | FactHistoricalSales.date_key | Active |
| Forecast target date | FactForecast.target_date_key | Active |
| Forecast origin date | FactForecast.forecast_origin_date_key | Inactive |
| Simulation date | FactInventorySimulation.date_key | Active |
| Recommendation snapshot date | FactInventoryRecommendation.forecast_origin_date_key | Inactive |
| Projected receipt date | FactInventoryRecommendation.projected_receipt_date_key | Inactive |

## Rules
- Ratios are total over total. Actual units in FactForecast repeat per model, so the model counts them once.
- Simulation measures need one policy in context and otherwise return blank. With no scenario chosen they use Base.
- FactForecast is stored to 4 decimals. Three of 427 checked values differ from the originals only through that rounding: two WAPE values by 0.0003 points, and 95% coverage by one test day in 5,600.
- The private model embeds restricted data. The published definition holds no data and leaves out the Insights table, whose text describes the M5 results.
