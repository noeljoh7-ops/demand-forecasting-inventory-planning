# Data quality report

Covers the raw files and the 200-product scope. Only aggregate counts are shown.

## Findings
- The raw sales file has no missing values, duplicate item-store keys, negative quantities or non-integer quantities.
- The price file has no missing, zero or duplicate prices. The calendar is continuous for 1,969 days.
- 68.0% of all raw sales cells are zero, partly because the wide file stores zeros before an item's launch.
- Christmas Day sales are almost nil in every year because stores are closed. The rows are kept; event features identify them.
- In scope: 361,110 SKU-days for 200 SKUs, 894,761 units; 45.0% zero-sales days after launch.

## Cleaning decisions
| Decision | Rows affected | Reason |
|---|---|---|
| Exclude days before the first listed price | 27,090 (containing 0 units) | The SKU was not on sale; zeros there are not demand |
| Keep post-launch zero-sales days | 162,529 | Legitimate observations; stockouts cannot be told apart from zero demand |
| Keep high-volume days | 0 removed | No evidence that they are errors |
| Carry price forward when missing after launch | 0 | Rule defined, not triggered |

## SQL reconciliation
15 of 15 checks passed on development data, and 15 of 15 on held-out data.
