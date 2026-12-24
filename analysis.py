"""Experiment readout, habit/halo checks, forecast and CFO scenarios. Run after run.py."""
import duckdb, numpy as np, pandas as pd, json
from scipy import stats
rng = np.random.default_rng(42)
o = duckdb.connect().execute("select * from 'data/orders.parquet'").df()
con = duckdb.connect()
a = con.execute("select * from read_csv('raw/experiment_assignment.csv')").df()
c = con.execute("select * from read_csv('raw/customers.csv')").df()
# parquet 'cust' is the dense rank of customer_id among customers with a delivered order
ids = con.execute("""select distinct customer_id from read_csv('raw/orders.csv') where status='DELIVERED' and not is_test order by 1""").df()
ids['cust'] = np.arange(1, len(ids)+1)
u = a.merge(c, on='customer_id').merge(ids, on='customer_id', how='left').set_index('customer_id')
L = pd.Timestamp('2026-09-28'); o['post'] = o.ts >= L; o['night'] = o.hr < 4
o['var'] = o.net_revenue - o.rider_cost - o.packaging
o['var_ref'] = o['var'] - o.refund
def per_user(mask, col=None):
    g = o[mask].groupby('cust')
    s = g.size() if col is None else g[col].sum()
    return u.cust.map(s).fillna(0).astype(float)
u['pre_orders'] = per_user(~o.post); u['pre_gmv'] = per_user(~o.post, 'gmv')
u['n_orders'] = per_user(o.post & o.night); u['conv'] = (u.n_orders > 0).astype(float)
u['d_orders'] = per_user(o.post & ~o.night); u['all_orders'] = u.n_orders + u.d_orders
u['n_gmv'] = per_user(o.post & o.night, 'gmv'); u['n_cm'] = per_user(o.post & o.night, 'var')
u['all_cm'] = per_user(o.post, 'var'); u['all_cm_ref'] = per_user(o.post, 'var_ref')
T = u[u.experiment_group == 'free_delivery']; C = u[u.experiment_group == 'control']
R = {}
def diff(col):
    x, y = T[col], C[col]; d = x.mean()-y.mean()
    se = np.sqrt(x.var()/len(x)+y.var()/len(y)); p = 2*stats.norm.sf(abs(d/se))
    # delta-method CI for relative lift
    r = x.mean()/y.mean(); ser = r*np.sqrt(x.var()/len(x)/x.mean()**2 + y.var()/len(y)/y.mean()**2)
    return dict(free=x.mean(), control=y.mean(), diff=d, lo=d-1.96*se, hi=d+1.96*se, lift=100*(r-1), lift_lo=100*(r-1-1.96*ser), lift_hi=100*(r-1+1.96*ser), p=p)
def ratio(num, den):
    def f(g):
        r = g[num].sum()/g[den].sum(); v = (g[num]-r*g[den]).var()/len(g)/g[den].mean()**2
        return r, v
    (x, vx), (y, vy) = f(T), f(C); d = x-y; se = np.sqrt(vx+vy)
    return dict(free=x, control=y, diff=d, lo=d-1.96*se, hi=d+1.96*se, lift=100*d/y, lift_lo=100*(d-1.96*se)/y, lift_hi=100*(d+1.96*se)/y, p=2*stats.norm.sf(abs(d/se)))
# Randomisation
R['srm_p'] = stats.chisquare([len(T), len(C)]).pvalue
R['balance'] = {k: diff(k) for k in ['pre_orders', 'pre_gmv']}
u['signup_days'] = (L - pd.to_datetime(u.signup_date)).dt.days; T = u[u.experiment_group=='free_delivery']; C = u[u.experiment_group=='control']
R['balance']['signup_age_days'] = diff('signup_days')
R['city_balance_p'] = stats.chi2_contingency(pd.crosstab(u.city, u.experiment_group))[1]
# Effects
R['effects'] = {'Night conversion (share of users with 1+ night order)': diff('conv'),
 'Night orders per assigned user': diff('n_orders'),
 'Night orders per night user': ratio('n_orders', 'conv'),
 'Night AOV (Rs GMV)': ratio('n_gmv', 'n_orders'),
 'Night margin per night order, before store cost (Rs)': ratio('n_cm', 'n_orders'),
 'Night margin per user, before store cost (Rs)': diff('n_cm'),
 'Day orders per user': diff('d_orders'),
 'All orders per user': diff('all_orders'),
 'All-day margin per user, before store cost (Rs)': diff('all_cm'),
 'All-day margin per user after refunds (Rs)': diff('all_cm_ref')}
# CUPED check on the headline metric
th = np.cov(u.n_orders, u.pre_orders)[0, 1]/u.pre_orders.var()
u['n_cuped'] = u.n_orders - th*(u.pre_orders-u.pre_orders.mean()); T = u[u.experiment_group=='free_delivery']; C = u[u.experiment_group=='control']
R['cuped'] = diff('n_cuped')
# Covariate-adjusted effect (signup age is slightly imbalanced)
X = np.column_stack([np.ones(len(u)), (u.experiment_group=='free_delivery').astype(float), u.pre_orders, u.signup_days, pd.get_dummies(u.city, drop_first=True).astype(float)])
beta = np.linalg.lstsq(X, u.n_orders.values, rcond=None)[0]; e = u.n_orders.values - X @ beta
inv = np.linalg.inv(X.T @ X); V = inv @ (X.T * e**2) @ X @ inv
R['adjusted'] = dict(diff=beta[1], lo=beta[1]-1.96*V[1,1]**.5, hi=beta[1]+1.96*V[1,1]**.5)
# Novelty: weekly lift, plus a per-user slope so repeated weeks are not treated as independent
o['wk'] = ((o.ts - L).dt.days // 7) + 1
W = o[o.post & o.night].groupby(['cust', 'wk']).size().unstack(fill_value=0)
M = W.reindex(u.cust).fillna(0); M.index = u.index
weeks = []
for w in range(1, 9):
    u['_w'] = M[w]; u['_c'] = (M[w] > 0).astype(float); T = u[u.experiment_group=='free_delivery']; C = u[u.experiment_group=='control']
    d = diff('_w'); e = diff('_c'); weeks.append(dict(week=w, **d, conv_lift=e['lift']))
R['weekly'] = weeks
k = np.arange(1, 9) - 4.5
u['slope'] = M[list(range(1, 9))].values @ k / (k @ k)
u['early'] = M[[1, 2]].sum(axis=1); u['late'] = M[[5, 6, 7, 8]].sum(axis=1); u['last2'] = M[[7, 8]].sum(axis=1)
u['retained'] = np.where(u.early > 0, (u.last2 > 0).astype(float), np.nan)
T = u[u.experiment_group=='free_delivery']; C = u[u.experiment_group=='control']
x, y = T.slope, C.slope; d = x.mean()-y.mean(); se = np.sqrt(x.var()/len(x)+y.var()/len(y))
R['slope'] = dict(diff=d, lo=d-1.96*se, hi=d+1.96*se, p=2*stats.norm.sf(abs(d/se)))
R['late4'] = diff('late'); R['last2'] = diff('last2')
R['retention_w12_to_w78'] = {g: float(v) for g, v in u.groupby('experiment_group').retained.mean().items()}
R['repeat_by_group'] = {g: float((v.n_orders[v.n_orders > 0] >= 2).mean()) for g, v in u.groupby('experiment_group')}
# Halo: observational difference-in-differences (biased) next to the randomised estimate
u['dpre'] = u.pre_orders/8; u['dpost'] = u.d_orders/8
g = u.groupby(u.n_orders > 0)[['dpre', 'dpost']].mean()
R['halo'] = dict(night_pre=g.loc[True, 'dpre'], night_post=g.loc[True, 'dpost'], other_pre=g.loc[False, 'dpre'], other_post=g.loc[False, 'dpost'])
# Forecast: last-4-week level x day-of-week factor, per city, backtested on weeks 15-16
n = o[o.post & o.night]
daily = n.groupby([n.ts.dt.normalize(), 'city']).size().unstack()
def fc(train, days):
    dow = train.groupby(train.index.day_of_week).mean()/train.mean(); lvl = train.tail(28).mean()
    return pd.DataFrame([dow.loc[x.day_of_week]*lvl for x in days], index=days)
tr, te = daily.iloc[:-14], daily.iloc[-14:]; pr = fc(tr, te.index)
R['backtest_mape'] = float((abs(pr.sum(axis=1)-te.sum(axis=1))/te.sum(axis=1)).mean()*100)
fut = pd.date_range(daily.index.max()+pd.Timedelta(days=1), periods=28)
F = fc(daily, fut); err = np.quantile(abs(pr.sum(axis=1)/te.sum(axis=1)-1), .9)
F['total'] = F.sum(axis=1); Fw = F.groupby(np.arange(28)//7).sum(); Fw.index = fut[::7]
Fw['low'] = Fw.total*(1-err); Fw['high'] = Fw.total*(1+err)
Fw.index.name = 'week'; Fw.round(0).to_csv('data/forecast.csv')
# CFO scenarios: weekly night contribution, run-rate on last 4 weeks (wk 5-8)
last = n[n.wk >= 5]; grp = last.cust.map(u.dropna(subset=['cust']).set_index('cust').experiment_group)
ctl = last[grp == 'control']; scale = len(u)/len(C)
var25 = ctl['var'].mean(); city_orders = ctl.groupby('city').size()*scale/4
stores = con.execute("select city, count(*) n from read_csv('raw/stores.csv') where night_enabled group by 1").df().set_index('city').n
store_wk = stores*2300*7
city = pd.DataFrame({'orders_wk': city_orders, 'store_cost_wk': store_wk})
city['per_store_night'] = city.orders_wk/(stores*7); city['cm_wk'] = city.orders_wk*var25 - city.store_cost_wk
R['var25'] = var25; R['breakeven_per_store_night'] = 2300/var25
R['city_fee25'] = city.to_dict('index')
asis = (last['var'].sum()/4) - store_wk.sum()
bm = city.cm_wk[['Bengaluru', 'Mumbai']].sum()
S = {'Rs 25 fee, night only in Bengaluru + Mumbai': bm, 'Keep as today (half get free delivery)': asis, 'Free delivery for everyone': last[grp=='free_delivery']['var'].sum()/4*len(u)/len(T) - store_wk.sum(),
     'Rs 25 fee for everyone, all 16 night stores': city.cm_wk.sum(), 'Stop night delivery (night orders lost)': 0.0}
for keep in [1.0, .8, .6]:
    v = city.cm_wk[['Bengaluru', 'Mumbai']].sum()
    for x_ in ['Gurugram', 'Hyderabad']: v += city.orders_wk[x_]*keep*var25 - 2*2300*7
    S[f'Rs 25 fee, Gurugram+Hyderabad on 2 night stores each, {int(keep*100)}% demand kept'] = v
R['scenarios'] = S
json.dump(R, open('out/results.json', 'w'), indent=1, default=float)
