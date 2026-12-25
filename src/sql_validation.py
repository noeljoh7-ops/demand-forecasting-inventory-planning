"""Independent DuckDB reconciliation of the processed tables against the raw CSV files."""
import duckdb, pandas as pd
from .common import RAW, PROCESSED, REFERENCE, CFG

def reconcile(fact='fact_sales_dev.parquet', sales_csv='sales_train_evaluation.csv', offset=0):
    st = CFG['scope']['store_id']; con = duckdb.connect()
    con.execute(f"create view f as select * from '{PROCESSED/fact}'")
    con.execute(f"create view dd as select * from '{PROCESSED/'dim_date.parquet'}'")
    con.execute(f"create view dp as select * from '{PROCESSED/'dim_product.parquet'}'")
    con.execute(f"create view sel as select item_id from read_csv_auto('{REFERENCE/'selected_skus.csv'}')")
    con.execute(f"create view cal as select row_number() over (order by date) as d, * from read_csv_auto('{RAW/'calendar.csv'}', nullstr='NA')")
    con.execute(f"create view pr as select * from read_csv_auto('{RAW/'sell_prices.csv'}') where store_id='{st}' and item_id in (select item_id from sel)")
    con.execute(f"""create table src as select item_id, cast(substr(name,3) as int) as d, value as units from
        (unpivot (select * exclude(dept_id,cat_id,state_id) from read_csv_auto('{RAW/sales_csv}') where store_id='{st}' and item_id in (select item_id from sel))
         on columns('^d_') into name name value value)""")
    con.execute("""create table ref as select s.item_id, s.d, s.units, p.sell_price from src s join cal c on c.d=s.d
        left join pr p on p.item_id=s.item_id and p.wm_yr_wk=c.wm_yr_wk
        where c.wm_yr_wk >= (select min(wm_yr_wk) from pr q where q.item_id=s.item_id)""")
    one = lambda q: con.execute(q).fetchone()[0]; out = []
    def add(name, exp, act, tol=0): out.append(dict(check=name, expected=exp, actual=act, status='PASS' if abs(float(exp)-float(act)) <= tol else 'FAIL'))
    add('Total units: raw CSV vs fact', one('select sum(units) from ref'), one('select sum(units_sold) from f'))
    add('Units including pre-launch days vs fact (no sales lost)', one('select sum(units) from src'), one('select sum(units_sold) from f'))
    add('Row count: raw CSV vs fact', one('select count(*) from ref'), one('select count(*) from f'))
    add('SKU count', one('select count(*) from sel'), one('select count(distinct sku_id) from f'))
    add('Sales value USD on priced rows', round(one('select sum(units*sell_price) from ref'), 2), round(one('select sum(sales_revenue_usd) from f where not price_missing'), 2), 0.05)
    add('Duplicate SKU-date keys', 0, one('select count(*) from (select sku_id,date from f group by 1,2 having count(*)>1)'))
    add('Fact rows without a product', 0, one('select count(*) from f left join dp using(sku_id) where dp.item_id is null'))
    add('Fact rows without a calendar date', 0, one('select count(*) from f left join dd using(d) where dd.date is null'))
    add('Date gaps within SKU series', 0, one('select count(*) from (select d - lag(d) over (partition by sku_id order by d) as g from f) where g > 1'))
    add('First date (day number)', one('select min(d) from src'), one('select min(d) from f'))
    add('Last date (day number)', one('select max(d) from src'), one('select max(d) from f'))
    add('SKU-level unit mismatches', 0, one("select count(*) from (select item_id,sum(units) u from ref group by 1) a full join (select item_id,sum(units_sold) u from f group by 1) b using(item_id) where a.u is distinct from b.u"))
    add('SKU-day-level mismatches', 0, one("select count(*) from ref r full join f on f.item_id=r.item_id and f.d=r.d where r.units is distinct from f.units_sold"))
    add('Negative or null units', 0, one('select count(*) from f where units_sold<0 or units_sold is null'))
    add('Non-positive or null prices', 0, one('select count(*) from f where sell_price is null or sell_price<=0'))
    return pd.DataFrame(out)
