# Validation of the private report

| Check | Result |
|---|---|
| Technical checks before the build | 12 of 12 passed |
| Exports: keys, dates, missing values, referential integrity, import | 60 of 60 passed |
| Measures against the Python results | 424 of 427 exact; 3 differ only through export rounding |
| Selected on-screen values, slicers and clicks | 16 of 16 passed |

These counts cover different things and overlap in part, so they are not added up.

The three rounding cases: two WAPE values differ by at most 0.0003 points, and 95% coverage differs by one test day in 5,600.

**Not tested:** every slicer on every page, mobile layout, screen readers and scheduled refresh (the data is static). No report file is published.
