"""Inventory parameters, replenishment recommendations and a lost-sales simulator. Stock, cost and lead-time inputs are SIMULATED."""
import json, math
import numpy as np, pandas as pd
from scipy.stats import norm
from .common import CONFIG, CFG

def icfg(): return json.loads((CONFIG/'inventory_config.json').read_text())

def build_assumptions(prod, avg_daily, price):
    """One row per SKU. avg_daily: mean units per day over the 91 days up to the planning origin (observed)."""
    c = icfg(); rng = np.random.default_rng(CFG['random_seed']); n = len(prod)
    a = pd.DataFrame({'sku_id': prod.sku_id, 'abc_class': prod.abc_class, 'cat_id': prod.cat_id, 'avg_daily_demand_91d': avg_daily, 'selling_price_usd': price})
    a['sim_lead_time_days'] = rng.choice(c['lead_time_options_days'], n)
    a['sim_unit_cost_usd'] = (a.selling_price_usd*a.cat_id.map(c['unit_cost_share_of_price'])).round(4)
    a['sim_order_cost_usd'] = c['order_cost_usd_per_line']; a['sim_annual_holding_rate'] = c['annual_holding_rate']
    a['target_service_level'] = a.abc_class.map(c['cycle_service_level_by_abc']); a['review_period_days'] = c['review_period_days']
    a['sim_pack_size'] = np.select([avg_daily >= 2, avg_daily >= .75], [6, 3], 1); a['sim_moq_units'] = a.sim_pack_size
    a['sim_opening_cover_multiple'] = rng.choice(c['opening_cover_multiples'], n, p=c['opening_cover_probabilities'])
    a['sim_opening_on_hand'] = np.ceil(a.sim_opening_cover_multiple*(a.sim_lead_time_days+a.review_period_days)*avg_daily).astype(int)
    a['sim_opening_on_order'] = 0; return a

def safety_stock(z, sigma, days): return np.maximum(z, 0)*sigma*np.sqrt(days)

def eoq(annual_demand, order_cost, unit_cost, rate):
    """sqrt(2DS/H). Zero demand or zero order cost gives 0; zero or invalid holding cost gives NaN (undefined)."""
    D, S, Hc = np.broadcast_arrays(np.asarray(annual_demand, float), np.asarray(order_cost, float), np.asarray(unit_cost, float)*np.asarray(rate, float))
    if (D < 0).any() or (S < 0).any(): raise ValueError('Negative demand or order cost')
    q = np.full(D.shape, np.nan); ok = Hc > 0; q[ok] = np.sqrt(2*D[ok]*S[ok]/Hc[ok]); return q

def extend(F, days):
    """Repeat the last forecast week when lead time + review exceeds the 28-day horizon."""
    if days <= F.shape[1]: return F
    k = math.ceil((days-F.shape[1])/7); return np.hstack([F]+[F[:, -7:]]*k)

def cum_demand(F, days):
    F = extend(F, int(np.max(days))); return np.take_along_axis(np.cumsum(F, 1), np.asarray(days)[:, None]-1, 1)[:, 0]

def plan(F, sigma, a, inv_pos):
    """Parameters and order quantity at one decision date from forecast F (SKU x days), forecast-error sigma and inventory position."""
    c = icfg(); L, R = a.sim_lead_time_days.to_numpy(), a.review_period_days.to_numpy(); z = norm.ppf(a.target_service_level.to_numpy())
    ltd, prot = cum_demand(F, L), cum_demand(F, L+R); ss_l, ss_p = safety_stock(z, sigma, L), safety_stock(z, sigma, L+R)
    daily = F[:, :28].mean(1); q = eoq(daily*365, a.sim_order_cost_usd, a.sim_unit_cost_usd, a.sim_annual_holding_rate)
    lot = np.minimum(np.nan_to_num(q, nan=0.0), daily*c['eoq_cap_days']); s = prot+ss_p; S = s+lot; pack = a.sim_pack_size.to_numpy()
    need = np.where((inv_pos <= s) & (S > 0), np.maximum(S-inv_pos, 0), 0)
    order = np.where(need > 1e-9, np.ceil(np.maximum(need, a.sim_moq_units)/pack-1e-9)*pack, 0).astype(int)
    return dict(forecast_daily=daily, lead_time_demand=ltd, protection_demand=prot, safety_stock_lead_time=ss_l, safety_stock_protection=ss_p,
                reorder_point=ltd+ss_l, review_adjusted_reorder_point=s, order_up_to=S, eoq=q, lot_component=lot, order_qty=order)

def risk_status(inv_pos, p):
    x = icfg()['excess_days_beyond_order_up_to']
    return np.select([inv_pos <= p['reorder_point'], inv_pos <= p['review_adjusted_reorder_point'], inv_pos > p['order_up_to']+x*p['forecast_daily']],
                     ['Below reorder point','At risk','Excess'], 'Healthy')

def simulate(demand, forecasts, sigma, a, policy, scenario='Base', start_d=0):
    """Lost-sales simulation. forecasts: {review day: SKU x 28 array made with data up to that day}; day 0 is the end of the forecast origin.
    Daily sequence: receive orders, observe stock, serve demand, record lost sales, review position, place orders."""
    n, T = demand.shape; L = a.sim_lead_time_days.to_numpy(); cost = a.sim_unit_cost_usd.to_numpy(); oh = a.sim_opening_on_hand.to_numpy().astype(int).copy()
    arrive = np.zeros((n, T+int(L.max())+2), int); arrive[:, 1] += a.sim_opening_on_order.to_numpy(); on_order = a.sim_opening_on_order.to_numpy().astype(int).copy()
    orders, led = [], []
    def review(day):
        q = plan(forecasts[day], sigma, a, oh+on_order)['order_qty']
        for i in np.flatnonzero(q): arrive[i, day+L[i]] += q[i]; orders.append((a.sku_id.iat[i], day, day+int(L[i]), int(q[i]), int(L[i])))
        return q
    on_order += review(0)
    for t in range(1, T+1):
        opening = oh.copy(); rec = arrive[:, t]; oh = oh+rec; on_order = on_order-rec
        sales = np.minimum(oh, demand[:, t-1]); lost = demand[:, t-1]-sales; oh = oh-sales; q = np.zeros(n, int)
        if t in forecasts and t < T: q = review(t); on_order = on_order+q
        led.append(pd.DataFrame({'sku_id': a.sku_id, 'sim_day': t, 'd': start_d+t, 'opening': opening, 'received': rec, 'demand': demand[:, t-1], 'sales': sales, 'lost': lost, 'closing': oh, 'ordered': q, 'on_order': on_order}))
    led = pd.concat(led, ignore_index=True); led.insert(0, 'policy', policy); led.insert(1, 'scenario', scenario)
    od = pd.DataFrame(orders, columns=['sku_id','order_day','receipt_day','quantity','lead_time_days']); od.insert(0, 'policy', policy); od.insert(1, 'scenario', scenario)
    return led, od

def sku_performance(led, od, a):
    T = led.sim_day.max(); g = led.sort_values('sim_day').groupby('sku_id'); r = g.agg(demand=('demand','sum'), sales=('sales','sum'), lost=('lost','sum'), avg_on_hand=('closing','mean'), ending_on_hand=('closing','last'), ending_on_order=('on_order','last'))
    r['stockout_days'] = led[led.lost > 0].groupby('sku_id').size().reindex(r.index).fillna(0).astype(int)
    x = led.sort_values(['sku_id','sim_day']).copy(); x['cycle'] = x.received.gt(0).groupby(x.sku_id).cumsum(); cy = x.groupby(['sku_id','cycle']).lost.sum().eq(0).groupby('sku_id').agg(['size','sum']); r['cycles'], r['cycles_no_stockout'] = cy['size'], cy['sum']
    x = x.merge(a[['sku_id','sim_lead_time_days']], on='sku_id'); z = x[x.sim_day >= x.sim_lead_time_days].groupby('sku_id').agg(d=('demand','sum'), s=('sales','sum')); r['demand_after_lead_time'], r['sales_after_lead_time'] = z.d, z.s
    r['orders'] = od.groupby('sku_id').size().reindex(r.index).fillna(0).astype(int); r['units_ordered'] = od.groupby('sku_id').quantity.sum().reindex(r.index).fillna(0).astype(int)
    k = a.set_index('sku_id').loc[r.index]; r['ordering_cost'] = r.orders*k.sim_order_cost_usd; r['holding_cost'] = r.avg_on_hand*T*k.sim_unit_cost_usd*k.sim_annual_holding_rate/365
    r['shortage_cost'] = r.lost*(k.selling_price_usd-k.sim_unit_cost_usd); r['total_cost'] = r.ordering_cost+r.holding_cost+r.shortage_cost
    r['avg_inventory_value'] = r.avg_on_hand*k.sim_unit_cost_usd; r['cogs'] = r.sales*k.sim_unit_cost_usd; r['ending_inventory_value'] = r.ending_on_hand*k.sim_unit_cost_usd; r['on_order_value'] = r.ending_on_order*k.sim_unit_cost_usd
    r['days'] = T; r.insert(0, 'policy', led.policy.iat[0]); r.insert(1, 'scenario', led.scenario.iat[0]); return r.reset_index()

def summarize(r):
    T = r.days.iat[0]; s = r.sum(numeric_only=True)
    return pd.Series({'unit_fill_rate_pct': 100*s.sales/s.demand, 'fill_rate_after_lead_time_pct': 100*s.sales_after_lead_time/s.demand_after_lead_time, 'cycle_service_level_pct': 100*s.cycles_no_stockout/s.cycles,
        'stockout_sku_days': s.stockout_days, 'lost_units': s.lost, 'demand_units': s.demand, 'avg_on_hand_units': s.avg_on_hand, 'ending_on_hand_units': s.ending_on_hand, 'ending_on_order_units': s.ending_on_order,
        'inventory_turnover_annualized': s.cogs/s.avg_inventory_value*365/T, 'days_of_cover': s.ending_on_hand/(s.demand/T), 'orders': s.orders, 'units_ordered': s.units_ordered, 'ordering_cost_usd': s.ordering_cost,
        'holding_cost_usd': s.holding_cost, 'shortage_cost_usd': s.shortage_cost, 'total_relevant_cost_usd': s.total_cost, 'avg_inventory_capital_usd': s.avg_inventory_value, 'ending_inventory_value_usd': s.ending_inventory_value, 'on_order_value_usd': s.on_order_value})

def scale_demand(D, m):
    """Scale integer demand paths, carrying rounding remainders forward so totals scale exactly."""
    c = np.floor(np.cumsum(D, 1)*m+1e-9); return np.diff(c, axis=1, prepend=0).astype(int)

def apply_scenario(a, D, sc):
    a = a.copy(); a['sim_lead_time_days'] += sc.get('extra_lead_time_days', 0); a['sim_annual_holding_rate'] = sc.get('annual_holding_rate', a.sim_annual_holding_rate)
    if 'service_level_all' in sc: a['target_service_level'] = sc['service_level_all']
    return a, scale_demand(D, sc.get('demand_multiplier', 1.0))

def verify(led, od, a):
    """Reconciliation checks. Returns {check: number of violations}."""
    x = led.sort_values(['sku_id','sim_day']); prev = x.groupby('sku_id').closing.shift().fillna(x.sku_id.map(a.set_index('sku_id').sim_opening_on_hand)); L = od.sku_id.map(a.set_index('sku_id').sim_lead_time_days); T = x.sim_day.max()
    got = od[od.receipt_day <= T].groupby('sku_id').quantity.sum(); rec = x.groupby('sku_id').received.sum()-a.set_index('sku_id').sim_opening_on_order; tot = od.groupby('sku_id').quantity.sum(); last = x.groupby('sku_id').on_order.last()
    pack = od.sku_id.map(a.set_index('sku_id').sim_pack_size)
    return {'Negative on-hand inventory': int((x.closing < 0).sum()), 'Opening differs from prior closing': int((x.opening != prev).sum()), 'Stock balance (opening + received - sales = closing)': int((x.opening+x.received-x.sales != x.closing).sum()),
        'Demand = sales + lost': int((x.sales+x.lost != x.demand).sum()), 'Lost sales while stock remained': int(((x.lost > 0) & (x.closing > 0)).sum()), 'Receipt earlier than lead time': int((od.receipt_day-od.order_day < L).sum()), 'Receipt date differs from order date + lead time': int((od.receipt_day != od.order_day+L).sum()),
        'Received units differ from due orders': int((rec-got.reindex(rec.index).fillna(0)).ne(0).sum()), 'Outstanding balance differs from orders not yet due': int((tot.reindex(last.index).fillna(0)-got.reindex(last.index).fillna(0)-last).ne(0).sum()),
        'Negative or zero order quantity': int((od.quantity <= 0).sum()), 'Order not a pack multiple': int((od.quantity % pack != 0).sum())}
