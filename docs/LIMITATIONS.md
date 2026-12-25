# Known limitations

**Data**
- Sales stand in for demand. M5 has no stockout flag, so a zero may mean no demand or no stock. True demand is probably understated.
- One store, 200 established products. The results do not generalize to the chain, to new items or to other retailers.

**Forecast evaluation**
- One 28-day held-out window. XGBoost's lead over the 28-day average is 2.3 WAPE points with a 95% interval of -0.3 to 5.4, so it is not conclusive.
- Prediction intervals are too narrow: nominal 80% and 95% bands covered 72.0% and 88.5% of held-out days. They were not recalibrated, because doing so with held-out results would invalidate the test.
- WAPE is about 61% at daily SKU level. Low-volume items are worse still.

**Inventory simulation**
- Stock, lead times and costs are assumptions. Every cost figure is simulated USD, not a saving at Walmart.
- 28 days is short against lead times of 7 to 21 days. Many early lost sales come from the assumed opening stock, which no policy could change.
- Relevant cost leaves out stock and open orders at the end. XGBoost ended with USD 34,741 committed against USD 32,374 for the 91-day average, which weakens its case further.
- Achieved cycle service (about 91%) is below the 90 to 98% class targets. Lead times are constant and suppliers never fail.

**Changes after the freeze**
- The M5 calendar ends on the last test day, but the last weekly replenishment decisions look up to 21 days further. Calendar inputs were extended after the freeze with facts known in advance: dates, the SNAP schedule and 4 July. No code, weight or policy changed, and no forecast for a day inside the test window is affected.
- That extension left out Eid al-Fitr (July 2016), which M5 flags as an event. In a sensitivity run that adds it, simulated cost (USD 1,273.17) and lost units (887) do not change; units ordered move from 19,228 to 19,225. The frozen results remain the primary results.

**Engineering**
- The original research notebook was never re-run top to bottom with Run All. It stops at the freeze cell by design. The equivalent script, scripts/run_pipeline.py, was run from the raw M5 files in a clean folder on 2026-12-25 and reproduced the champion, all held-out WAPE values, the recommendations and the simulated costs.
- The private Power BI report uses static data with no scheduled refresh. Not every slicer was tested one by one. Mobile layout and accessibility were not tested. No report file is published.
- The written findings in the report are portfolio-wide statements that do not respond to slicers.
