import pandas as pd, plotly.express as px, streamlit as st, json

st.set_page_config(page_title='Zippto Night Owl', layout='wide')

@st.cache_data
def load():
    d = pd.read_parquet('data/orders.parquet')
    d['city'] = d.city.astype(str)
    d['week'] = pd.to_datetime(d.week).dt.date
    d['band'] = pd.cut(d.hr, [-1, 3, 9, 15, 21, 23], labels=['Night 00-04', '06-10', '10-16', '16-22', '22-24']).astype(str)
    d['group'] = d.experiment_group
    return d

d = load()
st.title('Zippto Night Owl')
st.caption('Cleaned, delivered orders. Times in IST. Night delivery launched 28 Sep 2026.')
with st.sidebar:
    st.header('Filters')
    city = st.multiselect('City', sorted(d.city.unique()))
    band = st.multiselect('Hour band', ['Night 00-04', '06-10', '10-16', '16-22', '22-24'])
    weeks = sorted(d.week.unique())
    wk = st.select_slider('Weeks (week starting)', options=weeks, value=(pd.Timestamp('2026-09-28').date(), weeks[-1]))
    grp = st.multiselect('Experiment group', ['free_delivery', 'control'])
    st.caption('Groups were assigned at launch. Before 28 Sep they are a placebo comparison.')

f = d[d.week.between(*wk)]
for col, sel in [('city', city), ('band', band), ('group', grp)]:
    if sel:
        f = f[f[col].isin(sel)]
if f.empty:
    st.info('No orders match these filters.')
    st.stop()

def kpis(x):
    n = x.groupby('cust').size()
    return {'Orders': f'{len(x):,}', 'GMV (Rs M)': f'{x.gmv.sum()/1e6:,.2f}', 'AOV (Rs)': f'{x.gmv.mean():,.0f}',
            'Margin / order (Rs)': f'{x.cm.mean():,.1f}', 'Repeat rate': f'{(n >= 2).mean():.1%}', 'On-time': f'{x.on_time.mean():.1%}'}

for col, (k, v) in zip(st.columns(6), kpis(f).items()):
    col.metric(k, v)
st.caption('Margin = 22% of (GMV - discount) + fee - rider - Rs 7 packaging - night store cost (spread over city-week night orders); '
           'refunds not deducted. Repeat rate = customers with 2+ orders within this selection. '
           'On-time uses each order’s own promise: 15 min at night, 10 min by day.')

t1, t2, t3, t4 = st.tabs(['Trends', 'Drill-down', 'Experiment', 'Night forecast'])
with t1:
    split = st.radio('Split by', ['band', 'city', 'group'], horizontal=True)
    g = f.groupby(['week', split]).agg(orders=('gmv', 'size'), gmv=('gmv', 'sum'), aov=('gmv', 'mean'),
                                       margin_per_order=('cm', 'mean'), on_time=('on_time', 'mean')).reset_index()
    rep = f.groupby(['week', split, 'cust']).size().ge(2).groupby(['week', split]).mean().rename('repeat_rate').reset_index()
    g = g.merge(rep)
    metric = st.selectbox('Metric', ['margin_per_order', 'orders', 'gmv', 'aov', 'on_time', 'repeat_rate'])
    st.plotly_chart(px.line(g, x='week', y=metric, color=split, markers=True), width='stretch')
with t2:
    agg = dict(orders=('gmv', 'size'), gmv=('gmv', 'sum'), aov=('gmv', 'mean'), margin_per_order=('cm', 'mean'), margin=('cm', 'sum'), on_time=('on_time', 'mean'))
    st.subheader('City')
    st.dataframe(f.groupby('city').agg(**agg).round(2), width='stretch')
    c = st.selectbox('Drill into city', sorted(f.city.unique()))
    fc = f[f.city == c]
    st.dataframe(fc.groupby('store_id').agg(**agg).round(2), width='stretch')
    s = st.selectbox('Drill into store', sorted(fc.store_id.unique()))
    fs = fc[fc.store_id == s]
    st.dataframe(fs.groupby('band').agg(**agg).round(2), width='stretch')
    st.write('Latest 200 orders')
    st.dataframe(fs.sort_values('ts', ascending=False).head(200)[['order_id', 'ts', 'gmv', 'discount', 'delivery_fee', 'refund', 'rider_cost', 'store_cost', 'cm', 'on_time', 'group']],
                 width='stretch', hide_index=True)
with t3:
    R = json.load(open('out/results.json'))
    st.write('Full-population readout since launch (ignores the sidebar filters).')
    e = pd.DataFrame(R['effects']).T[['free', 'control', 'diff', 'lo', 'hi', 'lift', 'p']]
    st.dataframe(e.rename(columns={'lo': '95% low', 'hi': '95% high', 'lift': 'lift %', 'p': 'p-value'}).round(4), width='stretch')
    w = pd.DataFrame(R['weekly'])
    fig = px.scatter(w, x='week', y='lift', error_y=w.lift_hi - w.lift, error_y_minus=w.lift - w.lift_lo,
                     title='Lift in night orders per user, by week since launch (%)')
    fig.add_hline(y=0, line_dash='dot')
    st.plotly_chart(fig, width='stretch')
with t4:
    F = pd.read_csv('data/forecast.csv')
    st.write(f"Night orders per week, 4 weeks after the data ends. Backtest error on daily totals: {R['backtest_mape']:.1f}%. "
             'Assumes the current fee mix, store footprint and no holiday effect.')
    st.plotly_chart(px.bar(F, x='week', y=['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad']), width='stretch')
    st.dataframe(F, hide_index=True)
