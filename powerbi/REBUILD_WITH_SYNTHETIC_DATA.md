# Rebuild the model on synthetic data

No public Power BI file is provided. These steps rebuild the model from `demo/results/powerbi`, which contains only fictional data.

1. In Power BI Desktop, choose **Get data > Text/CSV** for each CSV and **Get data > Parquet** for FactForecast, FactHistoricalSales and FactInventorySimulation. Name each query after its file. Leave out PowerBI_DataDictionary and export_verification.
2. Set the columns ending in `date` to Date and the keys ending in `_key` or `_id` to Whole number, except `sku_id` and `location_id`, which are Text.
3. Delete any relationships that Power BI detects by itself.
4. Open **TMDL view**, paste [model.tmdl](model.tmdl) and select **Apply**. This adds 19 relationships, calculated columns, formats and 63 measures.
5. Compare a few measures with `demo/results/summary.json`, or run [VALIDATION_QUERY.dax](VALIDATION_QUERY.dax) in DAX query view.
6. Lay out the pages from [REPORT_DESIGN.md](REPORT_DESIGN.md).

**Status:** the model definition was applied successfully in the Power BI Service with the private data. These steps have **not** been run end to end with the synthetic files.

Column names such as `m5_day_number` and `walmart_week` are kept so that the measures work unchanged. In the demo they hold fictional values. `DimPolicy[Policy]` labels the champion policy "XGBoost forecast"; the demo champion is the ensemble, so relabel it.
