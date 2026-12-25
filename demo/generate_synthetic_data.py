"""Generate a fully synthetic retail dataset for the public demonstration.

Every number comes from the probability model below and a fixed seed. Nothing is read from, fitted to, or renamed from
the M5 data: products, prices, demand levels, promotions and dates are invented. Only the file layout matches M5, so the
unmodified pipeline in src/ can run on it.
"""
import argparse, pathlib
import numpy as np, pandas as pd

SEED = 2026
START = pd.Timestamp('2020-01-04')              # a Saturday, the first day of a retail week
N_DEV, N_TEST, N_EXTRA = 1941, 28, 28           # the extra days hold calendar facts only, never sales
STORE = 'XX_1'                                  # fictional store
CATEGORIES = {'PANTRY': (2, 3.2), 'CARE': (2, 6.5), 'LEISURE': (1, 9.0)}   # departments, median price
N_PRODUCTS = 120


def nth_weekday(year, month, weekday, n):
    first = pd.Timestamp(year, month, 1)
    return first + pd.Timedelta(days=(weekday - first.dayofweek) % 7 + 7 * (n - 1))


def make_calendar():
    n = N_DEV + N_TEST + N_EXTRA
    c = pd.DataFrame({'date': pd.date_range(START, periods=n)})
    c['wm_yr_wk'] = 10001 + np.arange(n) // 7
    c['weekday'] = c.date.dt.day_name()
    c['wday'] = (c.date.dt.dayofweek + 2) % 7 + 1
    c['month'], c['year'] = c.date.dt.month, c.date.dt.year
    events = {}
    for y in range(START.year, c.date.max().year + 1):
        events |= {pd.Timestamp(y, 1, 1): ('NewYear', 'National'), pd.Timestamp(y, 2, 14): ('ValentinesDay', 'Cultural'),
                   nth_weekday(y, 6, 6, 1): ('CupFinal', 'Sporting'), nth_weekday(y, 9, 0, 1): ('LabourDay', 'National'),
                   pd.Timestamp(y, 10, 31): ('Halloween', 'Cultural'), pd.Timestamp(y, 12, 25): ('Christmas', 'Religious')}
    c['event_name_1'] = [events.get(d, ('NA', 'NA'))[0] for d in c.date]
    c['event_type_1'] = [events.get(d, ('NA', 'NA'))[1] for d in c.date]
    c['event_name_2'] = c['event_type_2'] = 'NA'
    benefit = (c.date.dt.day <= 5).astype(int)  # fictional benefit days; the column name is kept for schema compatibility
    c['snap_CA'], c['snap_TX'], c['snap_WI'] = benefit, 0, 0
    c['date'] = c.date.dt.strftime('%Y-%m-%d')
    return c


def make_products(rng):
    rows, counters = [], {}
    cats = rng.choice(list(CATEGORIES), N_PRODUCTS, p=[.5, .3, .2])
    for cat in cats:
        n_dept, median_price = CATEGORIES[cat]
        dept = f'{cat}_{rng.integers(1, n_dept + 1)}'
        counters[dept] = counters.get(dept, 0) + 1
        kind = rng.choice(['steady', 'seasonal', 'intermittent', 'lumpy'], p=[.38, .20, .30, .12])
        rate = {'steady': rng.lognormal(1.0, .8), 'seasonal': rng.lognormal(.9, .6),
                'intermittent': rng.uniform(.10, .45), 'lumpy': rng.uniform(.25, .9)}[kind]
        launch_week = 0 if rng.random() < .7 else int(rng.integers(8, 105))
        rows.append(dict(item_id=f'{dept}_{counters[dept]:03d}', dept_id=dept, cat_id=cat, store_id=STORE, state_id=STORE[:2],
                         kind=kind, rate=rate, launch_week=launch_week, price=round(median_price * rng.lognormal(0, .45), 2)))
    return pd.DataFrame(rows)


def simulate_product(p, cal, rng):
    n = len(cal); day = np.arange(n); date = pd.to_datetime(cal.date); week = day // 7
    n_weeks = week.max() + 1
    # regular price with a rare increase, plus short promotions
    steps = np.cumsum(rng.random(n_weeks) < .008) * .05
    promo = np.zeros(n_weeks)
    for w in np.flatnonzero(rng.random(n_weeks) < .03): promo[w:w + int(rng.integers(1, 4))] = rng.choice([.10, .20, .30])
    price = np.round(p.price * (1 + steps) * (1 - promo), 2)
    elasticity = rng.uniform(.8, 2.2)
    weekend = rng.uniform(1.05, 1.6)
    amplitude = rng.uniform(.35, .8) if p.kind == 'seasonal' else rng.uniform(0, .12)
    peak = rng.uniform(0, 365.25)
    level = np.exp(np.cumsum(rng.normal(0, .018, n_weeks)))[week]            # slow random drift
    mean = (p.rate * level * np.where(date.dt.dayofweek >= 5, weekend, 1.0)
            * (1 + amplitude * np.cos(2 * np.pi * (date.dt.dayofyear - peak) / 365.25))
            * (price[week] / (p.price * (1 + steps[week]))) ** -elasticity)
    mean = mean * np.where((cal.snap_CA == 1) & (p.cat_id == 'PANTRY'), 1.10, 1.0)
    mean = mean * np.where(cal.event_name_1.isin(['LabourDay', 'CupFinal']), 1.15, 1.0)
    mean = np.asarray(np.where(cal.event_name_1 == 'Christmas', 0, mean), float)   # store closed
    if p.kind in ('intermittent', 'lumpy'):
        size = 1.3 if p.kind == 'intermittent' else 4.0
        units = (rng.random(n) < np.clip(mean / size, 0, .95)) * (1 + rng.poisson(size - 1, n))
    else:
        shape = 6.0
        units = rng.poisson(rng.gamma(shape, np.maximum(mean, 1e-12) / shape))
    units = units.astype(int); units[week < p.launch_week] = 0
    weeks = np.arange(p.launch_week, n_weeks)
    prices = pd.DataFrame({'store_id': STORE, 'item_id': p.item_id, 'wm_yr_wk': 10001 + weeks, 'sell_price': price[weeks]})
    return units, prices


def generate(raw_dir):
    raw = pathlib.Path(raw_dir); raw.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    cal, products = make_calendar(), make_products(rng)
    sales, prices = zip(*(simulate_product(p, cal, rng) for p in products.itertuples()))
    ids, units = products[['item_id', 'dept_id', 'cat_id', 'store_id', 'state_id']], np.stack(sales)
    frame = lambda a, b: pd.concat([ids, pd.DataFrame(units[:, a - 1:b], columns=[f'd_{i}' for i in range(a, b + 1)])], axis=1)
    cal.to_csv(raw / 'calendar.csv', index=False)
    pd.concat(prices).to_csv(raw / 'sell_prices.csv', index=False)
    frame(1, N_DEV).to_csv(raw / 'sales_train_evaluation.csv', index=False)
    frame(N_DEV + 1, N_DEV + N_TEST).to_csv(raw / 'sales_test_evaluation.csv', index=False)
    (raw / 'ReadMe.txt').write_text('SYNTHETIC data made by demo/generate_synthetic_data.py. Fictional products, prices and sales.\n')
    return dict(products=len(products), days=N_DEV + N_TEST, units=int(units[:, :N_DEV + N_TEST].sum()))


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--out', default='demo/workspace/data/raw')
    print(generate(a.parse_args().out))
