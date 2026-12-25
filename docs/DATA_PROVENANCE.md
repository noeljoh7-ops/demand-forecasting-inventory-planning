# Data provenance

**Dataset:** M5 Forecasting, daily unit sales of Walmart products. 30,490 item-store series, 2011-01-29 to 2016-06-19.
**Obtained from:** the organizers' public folder, linked from the [M5-methods repository](https://github.com/Mcompetitions/M5-methods). `scripts/download_data.py` fetches the same files and records their checksums.
**Terms:** see [DATA_LICENSE_REVIEW.md](DATA_LICENSE_REVIEW.md). Read the competition rules before you download anything.

| File | Bytes | Content | SHA-256 |
|---|---|---|---|
| calendar.csv | 112,477 | 1,969 days | 568d0fe5f41790142379698732908e4e57432c1c6396f3f59fb880a9c2b54231 |
| sell_prices.csv | 237,073,689 | 6,841,121 weekly prices | 5c7cf045b1abbdc8d5007809c40b3682c5216075937f93e2cef01caddc4a30d9 |
| sales_train_evaluation.csv | 121,168,898 | 30,490 series, days 1 to 1941 | c21a519596680feb86f27a9e62f6c8b583f8be60c2c195f080ae8ca2990af2b7 |
| sales_test_evaluation.csv | 3,260,569 | Days 1942 to 1969, sealed until the freeze | 73773250dd7f7464f7a1bf3a54874dc7fc8cbb49885cd0bf1efe09bf48fd930d |

## Scope
Store CA_1, fixed in advance as the first store in file order. 200 SKUs were sampled from 2,135 eligible items, 40 from each of five strata (seasonal, intermittent, high, medium and low volume), using training days only. Eligible items had been listed for at least three years.

## What M5 does not contain
Stock levels, stockout flags, supplier lead times, purchase costs and ordering costs. The project simulates these. See [INVENTORY_REPORT.md](INVENTORY_REPORT.md).
