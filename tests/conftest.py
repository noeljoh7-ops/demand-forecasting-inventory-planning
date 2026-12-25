"""Skip the tests that need the restricted M5 files when those files are absent (as they are in the public repository)."""
import pathlib
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NEEDS_M5 = ('test_features_ignore_future', 'test_training_set_ignores_future', 'test_forecasts_ignore_future',
            'test_sku_selection_ignores_post_training_data', 'test_equal_model_coverage')


def pytest_collection_modifyitems(items):
    if (ROOT / 'data/processed/fact_sales_dev.parquet').exists() and (ROOT / 'outputs/forecasts/validation_predictions.parquet').exists(): return
    for item in items:
        if item.path.name == 'test_project.py' and item.name.startswith(NEEDS_M5):
            item.add_marker(pytest.mark.skip(reason='needs the M5 data, which cannot be redistributed; test_synthetic.py covers the same property'))
