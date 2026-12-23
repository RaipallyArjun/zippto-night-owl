"""Independent pandas re-computation of the SQL answers (no shared cleaning code)."""
import pandas as pd, json
o = pd.read_csv('raw/orders.csv'); raw_utc = o.created_at.str.endswith('Z').sum()
t = pd.to_datetime(o.created_at.str.rstrip('Z').str.replace('T', ' '))
o['ts'] = t + pd.to_timedelta((o.source_system == 'legacy_pos') * 330, unit='min')
k = o.city.str.strip().str.lower()
o['city'] = k.replace({'bangalore': 'bengaluru', 'blr': 'bengaluru', 'bombay': 'mumbai', 'gurgaon': 'gurugram', 'hyd': 'hyderabad'}).str.title()
n0 = len(o); o = o.drop_duplicates(['order_id', 'status']); dups = n0 - len(o); o = o[~o.is_test]
d = o[o.status == 'DELIVERED'].copy()
r = o[o.status == 'REFUNDED']; ref = pd.Series(-r.gmv.values, index=r.order_id.str[:-2])
d['ref'] = d.order_id.map(ref).fillna(0)
p = d[d.ts >= '2026-09-28'].copy(); p['night'] = p.ts.dt.hour < 4
rider = pd.read_csv('raw/cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
p['v'] = .22 * (p.gmv - p.discount) + p.delivery_fee - p.ts.dt.hour.map(rider) - 7
n = p[p.night]; days = (d.ts.max().normalize() - pd.Timestamp('2026-09-28')).days + 1
per = n.groupby('customer_id').size()
a = pd.read_csv('raw/experiment_assignment.csv'); g = a.customer_id.map(per).fillna(0).groupby(a.experiment_group).mean()
out = dict(q1=len(d), q2={c: round(float(v.gmv.sum() - v.ref.sum()), 2) for c, v in p.groupby('city')},
  q3=round(100*p.night.mean(), 2), q4=[round(n.gmv.mean(), 2), round(p[~p.night].gmv.mean(), 2)],
  q6=[round((n.v.sum() - 16*days*2300)/len(n), 2), round(p[~p.night].v.mean(), 2)],
  q8=round(100*(per >= 2).mean(), 2), q9=[round(100*x.ref.sum()/x.gmv.sum(), 3) for x in (n, p[~p.night])],
  q10=dups, q11=int(raw_utc), q12=[round(g['free_delivery'], 4), round(g['control'], 4), round(100*(g['free_delivery']/g['control']-1), 2)])
print(out)
