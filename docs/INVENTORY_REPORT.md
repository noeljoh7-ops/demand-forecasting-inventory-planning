# Inventory planning and simulation report

**All stock, lead-time and cost figures are SIMULATED. Nothing here is a realized saving.** Assumptions: [ASSUMPTIONS_REGISTER.csv](ASSUMPTIONS_REGISTER.csv) and [config/inventory_config.json](../config/inventory_config.json).

## Recommendations at forecast origin 2016-05-22
140 of 200 SKUs get an order: 11,433 units, USD 20,617 at assumed cost. Status counts: {'Below reorder point': 82, 'At risk': 58, 'Healthy': 58, 'Excess': 2}. These counts mostly reflect the randomly assigned opening stock.

## Primary result: Base scenario, held-out 28 days
| Measure | HistoricalAverage | SeasonalNaive | Champion |
|---|---|---|---|
| unit_fill_rate_pct | 93.60 | 92.02 | 93.65 |
| fill_rate_after_lead_time_pct | 99.25 | 96.29 | 99.35 |
| cycle_service_level_pct | 91.21 | 90.45 | 90.82 |
| lost_units | 894.00 | 1,116.00 | 887.00 |
| stockout_sku_days | 128.00 | 147.00 | 125.00 |
| avg_inventory_capital_usd | 22,062.33 | 24,648.12 | 22,854.64 |
| ending_inventory_value_usd | 26,901.27 | 35,842.82 | 28,297.38 |
| on_order_value_usd | 5,472.64 | 7,867.14 | 6,443.67 |
| inventory_turnover_annualized | 14.30 | 12.68 | 13.81 |
| days_of_cover | 27.72 | 35.86 | 30.09 |
| orders | 233.00 | 260.00 | 228.00 |
| units_ordered | 17,694.00 | 23,668.00 | 19,228.00 |
| ordering_cost_usd | 233.00 | 260.00 | 228.00 |
| holding_cost_usd | 423.11 | 472.70 | 438.31 |
| shortage_cost_usd | 598.71 | 687.71 | 606.87 |
| total_relevant_cost_usd | 1,254.82 | 1,420.41 | 1,273.17 |

- Champion against seasonal naive: cost -10.4%, lost units -20.5%, average inventory capital -7.3%. Cost difference USD -147 (95% SKU-bootstrap -273 to -69).
- Champion against the 91-day historical average: cost +1.5%, lost units -0.8%, inventory capital +3.6%. Cost difference USD 18 (95% -13 to 63). **No demonstrated improvement.**

## Development rehearsal, 112 days (optimistic: this period also selected the champion)
| Measure | HistoricalAverage | SeasonalNaive | Champion |
|---|---|---|---|
| unit_fill_rate_pct | 97.68 | 98.02 | 98.05 |
| fill_rate_after_lead_time_pct | 98.98 | 99.37 | 99.41 |
| cycle_service_level_pct | 91.30 | 91.74 | 92.01 |
| lost_units | 1,238.00 | 1,058.00 | 1,040.00 |
| stockout_sku_days | 331.00 | 277.00 | 277.00 |
| avg_inventory_capital_usd | 22,246.00 | 30,792.22 | 22,420.30 |
| ending_inventory_value_usd | 25,687.41 | 34,119.81 | 24,680.88 |
| on_order_value_usd | 7,894.76 | 9,974.16 | 7,725.23 |
| inventory_turnover_annualized | 14.43 | 10.47 | 14.38 |
| days_of_cover | 28.68 | 37.24 | 27.37 |
| orders | 821.00 | 641.00 | 761.00 |
| units_ordered | 58,325.00 | 63,588.00 | 58,113.00 |
| ordering_cost_usd | 821.00 | 641.00 | 761.00 |
| holding_cost_usd | 1,706.54 | 2,362.14 | 1,719.91 |
| shortage_cost_usd | 1,003.22 | 830.12 | 844.63 |
| total_relevant_cost_usd | 3,530.77 | 3,833.26 | 3,325.55 |

## Definitions
- Unit fill rate = units served / units demanded. Cycle service level = share of replenishment cycles without lost sales. They answer different questions.
- Turnover = simulated cost of goods served / average inventory value, annualized. Days of cover = ending stock / average daily demand in the window. Holding cost uses end-of-day stock.

## Limitations
- 28 days is short against lead times of up to 21 days, and early lost sales come from the assumed opening stock that no policy could change.
- Cost excludes the value of stock and orders left at the end: USD 34,741 for the champion, 32,374 for the 91-day average and 43,710 for the seasonal naive. The champion therefore ends with more committed money than the 91-day average.
- Achieved cycle service is below the 90-98% targets, because of short opening stock and the normal-error assumption. Safety factors were not retuned.
- Demand is observed sales, so past stockouts are hidden. Lead times are constant and there are no supplier failures.
- The M5 calendar ends on the last test day. Weekly updates near the end used calendar inputs extended with public facts (dates, the 1st-10th SNAP rule, 4 July). This was added after the freeze and changed no code, weight or policy. It left out Eid al-Fitr (July 2016); adding it leaves cost and lost units unchanged and moves units ordered from 19,228 to 19,225.
