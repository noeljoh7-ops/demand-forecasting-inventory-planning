# Report design

Five pages at 1280 x 720. Navy header, light background, teal for the main series; green, amber and red only for stock status. The private report shows M5 records, so its screenshots are not published.

| Page | Cards | Visuals | Slicers |
|---|---|---|---|
| 1 Overview | Units sold, products, held-out WAPE, fill rate, inventory capital, relevant cost | Monthly demand, model WAPE, order priorities, critical orders, static findings | Category, ABC class, demand pattern |
| 2 Forecasting | None | Actual against forecast by day, model table, WAPE and bias by category, WAPE by class, interval coverage table, product table | Evaluation set, category, ABC-XYZ class, product |
| 3 Inventory | Products to replenish, order units, order cost, below reorder point, at risk, excess | Status by ABC class, stock against needs, order cost by class, recommendations | Category, ABC class, risk status, priority |
| 4 ABC-XYZ | None | Product count and WAPE matrices, value concentration, demand patterns, segment priorities | Category, demand pattern |
| 5 Scenarios | None | Policy comparison, cost, fill rate and capital in eight scenarios, static conclusions | Category, ABC class; click a scenario to switch the top row |

## Disclosures shown on the pages
- Observed sales, forecasts and simulated values are labelled separately.
- Simulated costs are never called savings.
- XGBoost is described as the lowest error among the tested models, not as conclusively better than the moving average.
- Written findings are **static, portfolio-wide statements**. They do not respond to slicers.
