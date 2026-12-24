import json, duckdb, pathlib, re, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from reportlab.platypus import *
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
R = json.load(open('out/results.json'))
con = duckdb.connect(); con.execute(pathlib.Path('sql/01_clean.sql').read_text())
S = getSampleStyleSheet(); B = S['BodyText']; B.fontSize = 9; B.leading = 11.5
code = S['Code']; code.fontSize = 6.8; code.leading = 8.2; code.leftIndent = 0
story = []
H = lambda t, l=2: story.append(Paragraph(t, S[f'Heading{l}']))
P = lambda t: story.append(Paragraph(t, B))
L = lambda xs: [story.append(Paragraph(x, B, bulletText='•')) for x in xs]
def T(rows, w=None):
    cell = S['BodyText'].clone('c', fontSize=7.8, leading=9.5)
    t = Table([[Paragraph(str(c), cell) for c in r] for r in rows], colWidths=w, repeatRows=1)
    t.setStyle(TableStyle([('GRID', (0,0), (-1,-1), .4, colors.grey), ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#e8e8f4')), ('VALIGN', (0,0), (-1,-1), 'TOP')]))
    story.extend([t, Spacer(1, 6)])
sc = R['scenarios']; v = list(sc.items())
# ---- memo
H('CFO memo: Zippto night delivery (8 weeks from 28 Sep 2026)', 1)
H('Decision')
P('<b>Do not keep night delivery as it runs today.</b> (1) End the free-delivery offer and charge everyone Rs 25. '
  '(2) Keep nights in Bengaluru and Mumbai. (3) Close nights in Gurugram and Hyderabad, unless Growth wants a 4-week test with 2 night stores in each. '
  'That test beats closing only if about 85% of those cities’ night orders move to the remaining stores, which we have not measured.')
H('Evidence')
L(['<b>Nights lose money once the stores are paid for.</b> Night contribution is <b>Rs -21.5 per order</b> against Rs +97.2 by day. Orders earn about Rs 49 before store cost; '
   'the stores cost about Rs 70 per order. A store-night needs about 37 orders at a Rs 25 fee; Gurugram and Hyderabad run near 22.',
   f"<b>Free delivery buys orders at a loss.</b> It raised night orders per user {R['effects']['Night orders per assigned user']['lift']:.1f}% but cut night margin per user "
   f"{-R['effects']['Night margin per user, before store cost (Rs)']['lift']:.0f}% and all-day margin per user {-R['effects']['All-day margin per user, before store cost (Rs)']['lift']:.1f}%. The order lift fell from 37% in week 1 to {R['last2']['lift']:.0f}% in weeks 7-8, which cannot be told apart from zero.",
   '<b>No sign that the habit spills into the day.</b> Night users placed 0.43 day orders a week both before and after launch, the same as other users. '
   'Free delivery did not significantly change day orders. The night habit itself is real: 86% of night customers ordered at night twice or more.'])
H('Weekly night contribution (run-rate of weeks 5-8, Rs)')
T([['Option', 'Rs per week']] + [[k, f'{x:+,.0f}'] for k, x in sorted(sc.items(), key=lambda z: z[1])], [380, 90])
H('Risks')
L(['<b>Demand after removing a free offer is uncertain.</b> We assume those users behave like the control group; they could react worse. The gain in Bengaluru + Mumbai is small (about Rs 10k a week), and Mumbai is only at break-even.',
   '<b>Night service is slow.</b> The 80% night on-time rate is against a 15-minute promise. Only 28% of night orders arrive within 10 minutes, against 67% by day. Night refunds are 2.7% of GMV against 1.8%; deducting them takes night margin to about Rs -34.',
   '<b>Short window.</b> Eight weeks, no comparison year. Closing nights could also lose some loyalty that this data cannot show.'])
story.append(PageBreak())
# ---- M1
H('1. Data quality', 1)
q = lambda s: con.execute(s).fetchone()[0]
T([['Issue', 'Rows affected', 'Fix'],
 ['13 city spellings (Bombay, BLR, Gurgaon, "bengaluru " ...)', '102,359 raw rows', 'Trim, lower-case, map to 4 cities'],
 ['legacy_pos stamps UTC, app stamps IST', '102,224 raw rows; unfixed, 17,710 would flip between night and day', 'Add 5h30 to legacy_pos'],
 ['Duplicate (order_id, status) rows', '3,702 (1,133 byte-identical; the rest differ in city spelling and/or time zone)', 'Fix time and city first, then keep one'],
 ['Test orders (C_TEST_QA, Rs 1)', '917 raw; 900 left after de-duplication', 'Removed'],
 ['Refunds: negative rows, id ends "-R", stamped 6h after the order', '10,128 raw; 10,005 after cleaning', 'Link by id without "-R"; count on the original order’s time and city'],
 ['Cancelled orders', '8,793 raw; 8,661 after cleaning', 'Excluded from delivered metrics']], [190, 150, 130])
P('<b>Before and after:</b> 340,249 raw rows; 336,547 after de-duplication; 335,647 after removing tests; <b>316,981 delivered orders</b> (plus 10,005 refund and 8,661 cancelled rows). Cities: 13 spellings to 4.')
# ---- M2
H('2. Unit economics since launch', 1)
P('Per order: 22% x (GMV - discount) + delivery fee, less rider cost by IST hour, Rs 7 packaging and, at night, store cost (Rs 2,300 x 16 stores x 56 nights = Rs 20.6 lakh, spread over that city-week’s night orders). '
  'Every store-night had at least one order. Refunds are not deducted, following the cost sheet’s net revenue definition.')
df = con.execute("""select city, case when night then '00-04' when hr<10 then '06-10' when hr<16 then '10-16' when hr<22 then '16-22' else '22-24' end band,
 count(*) n, avg(gmv) g, avg(net_revenue) nr, avg(rider_cost) r, avg(store_cost) s, avg(cm) cm from econ where since_launch group by all order by 2,1""").df()
T([['Hours', 'City', 'Orders', 'GMV', 'Net revenue', 'Rider', 'Pkg', 'Store', 'Margin']] +
  [[r.band, r.city, f'{r.n:,}', f'{r.g:.0f}', f'{r.nr:.1f}', f'{r.r:.0f}', '7', f'{r.s:.1f}', f'<b>{r.cm:.1f}</b>'] for r in df.itertuples()], [38,66,44,36,52,34,48,38,40])
P('<b>Night orders lose money in every city on average after store cost.</b> The split by experiment group shows where the fee matters (margin per night order, Rs): '
  'Bengaluru +10.6 with the Rs 25 fee and -12.7 with free delivery; Mumbai +4.4 and -20.9; Gurugram -37.3 and -61.9; Hyderabad -38.7 and -64.3. '
  'With the fee, only Bengaluru and Mumbai are positive. Store cost here is spread over actual volume, which includes the extra free-delivery orders, so the fee-only figures are slightly conservative.')
# ---- M3
H('3. The 12 questions', 1)
blocks = re.split(r'(?m)^-- (?=Q\d+:)', pathlib.Path('sql/02_questions.sql').read_text())[1:]
for b in blocks:
    title, sql = b.split('\n', 1); res = con.execute(sql).df()
    story.append(Paragraph(title, S['Heading4']))
    T([list(res.columns)] + [[f'{x:,.4f}'.rstrip('0').rstrip('.') if isinstance(x, float) else x for x in r] for r in res.astype(object).values.tolist()])
    story.append(Preformatted(sql.strip(), code, maxLineLength=110, newLineChars=' '))
P('Queries run on the tables built by sql/01_clean.sql. An independent pandas script (check.py) reproduces the headline figures.')
# ---- M4
H('4. Experiment: free delivery vs control', 1)
b = R['balance']
P(f"<b>Randomisation.</b> 21,098 free vs 20,902 control (sample ratio p={R['srm_p']:.2f}). Pre-launch orders per user p={b['pre_orders']['p']:.2f}, pre-launch GMV p={b['pre_gmv']['p']:.2f}, city mix p={R['city_balance_p']:.2f}. "
  f"Signup age differs slightly ({b['signup_age_days']['free']:.0f} vs {b['signup_age_days']['control']:.0f} days, p={b['signup_age_days']['p']:.3f}). "
  f"Adjusting for it, pre-launch orders and city leaves the frequency effect at {R['adjusted']['diff']:+.4f} [{R['adjusted']['lo']:.4f}, {R['adjusted']['hi']:.4f}].")
P('Fees confirm delivery of the treatment: night orders paid Rs 0 (free) or Rs 25 (control); day orders paid Rs 15 in both.')
T([['Metric (8 weeks)', 'Free', 'Control', 'Difference [95% CI]', 'p']] +
  [[k, f"{d['free']:.3f}" if d['free'] < 5 else f"{d['free']:.1f}", f"{d['control']:.3f}" if d['control'] < 5 else f"{d['control']:.1f}",
    f"{d['diff']:+.3f} [{d['lo']:.3f}, {d['hi']:.3f}]", '&lt;0.001' if d['p'] < .001 else f"{d['p']:.3f}"] for k, d in R['effects'].items()], [190,48,48,130,40])
P('Users are the unit of randomisation; tests are two-sided z-tests, with the delta method for ratio metrics. Per-night-user and per-order rows condition on ordering at night, which treatment can affect, so read them as descriptive. '
  'Store cost is excluded from arm comparisons because it is fixed and shared. p-values are not corrected for the number of metrics.')
w = pd.DataFrame(R['weekly'])
plt.figure(figsize=(7, 2.5)); plt.errorbar(w.week, w.lift, yerr=[w.lift-w.lift_lo, w.lift_hi-w.lift], fmt='o-', capsize=3); plt.axhline(0, color='grey', ls=':')
plt.xlabel('Week since launch'); plt.ylabel('Lift, %'); plt.title('Night orders per user: free vs control'); plt.tight_layout(); plt.savefig('out/novelty.png', dpi=170); plt.close()
story.append(Image('out/novelty.png', width=470, height=168))
sl = R['slope']
P(f"<b>Novelty effect: yes.</b> The per-user weekly trend in the gap is {sl['diff']:.4f} orders per week [{sl['lo']:.4f}, {sl['hi']:.4f}]. Weeks 7-8 combined: {R['last2']['lift']:+.1f}% "
  f"[{R['last2']['lift_lo']:.1f}, {R['last2']['lift_hi']:.1f}]. The 8-week average of +14.9% therefore overstates what to expect from here.")
P('<b>How this could be wrong:</b> both groups share stores and riders, so one can affect the other; week 8 is a single noisy point and the lift could settle above zero; festival timing may differ between weeks; users who know of the offer may talk to users who lack it; and results may not carry to a different fee.')
# ---- Bonus
H('5. Bonus', 1)
h = R['halo']
P('<b>Do night users order more in the day?</b> No.')
T([['Day orders per user per week', 'Before launch', 'Since launch'], ['Users who went on to order at night', f"{h['night_pre']:.3f}", f"{h['night_post']:.3f}"], ['Other users', f"{h['other_pre']:.3f}", f"{h['other_post']:.3f}"]], [230,100,100])
P('This comparison is observational (users choose to order at night). The randomised day-order difference in section 4 is the stronger evidence, though it measures the effect of free delivery, not of night service itself.')
F = pd.read_csv('data/forecast.csv')
P(f"<b>4-week night forecast</b> (orders per week): last 28 days’ level times day-of-week pattern, by city. Error on the two held-out weeks was {R['backtest_mape']:.1f}% per day. The forecast is flat by design and assumes no fee or store changes; the range is indicative.")
T([list(F.columns)] + F.astype({c: int for c in F.columns[1:]}).values.tolist())
# ---- M7
H('6. AI judgment', 1)
P('<b>Where AI helped.</b> An AI assistant (Claude) profiled the data, wrote the cleaning SQL, the experiment analysis and the dashboard, and drafted this report.')
P('<b>How it was checked.</b> Headline answers were recomputed by a separate pandas script and matched. Row counts reconcile from raw to clean. Duplicate pairs agree to the second after the time-zone shift. Delivery fees match the assigned groups. The dashboard was run with filters applied.')
P('<b>Where it was wrong.</b> The AI first assumed a refund row carried the same order_id as its order. That join matched none of the 10,128 refunds, which would have shown a 0% refund rate and overstated net GMV. The unmatched-row check exposed the "-R" suffix.')
P('<b>Checked by me.</b> I ran the cleaning SQL on my own machine and the five row counts (340,249 / 336,547 / 335,647 / 316,981 / 102,224) matched. '
  'I re-ran the experiment script and reproduced the weekly lift and the scenario table. I compared the live dashboard with the SQL answers: night-only gives 29,343 orders and Rs -21.5 margin per order, and Hyderabad night gives Rs -52.1. '
  'The dashboard loads in an incognito window with no login. My Windows policy blocked pyarrow, so I changed analysis.py to read the parquet file through DuckDB.')
P('<b>A trap in the headline numbers.</b> Night on-time (80%) looks better than day (67%) only because the night promise is 15 minutes and the day promise is 10.')
SimpleDocTemplate('report.pdf', pagesize=A4, leftMargin=56, rightMargin=56, topMargin=44, bottomMargin=44, title='Zippto Night Owl report').build(story)
