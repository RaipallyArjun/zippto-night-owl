"""Build the clean tables, answer the 12 questions, export dashboard data."""
import duckdb, pathlib, re
con = duckdb.connect()
con.execute(pathlib.Path('sql/01_clean.sql').read_text())
q1 = lambda s: con.execute(s).fetchone()[0]
assert q1("select count(*) from std where city is null") == 0
pathlib.Path('out').mkdir(exist_ok=True); pathlib.Path('data').mkdir(exist_ok=True)
md = ['# Answer table', '']
blocks = re.split(r'(?m)^-- (?=Q\d+:)', pathlib.Path('sql/02_questions.sql').read_text())[1:]
for b in blocks:
    title, sql = b.split('\n', 1)
    res = con.execute(sql).df()
    print(title); print(res.to_string(index=False))
    md += [f'## {title}', '', '```sql', sql.strip(), '```', '', '```', res.to_string(index=False), '```', '']
pathlib.Path('out/answers.md').write_text('\n'.join(md))
con.execute("""COPY (SELECT order_id, dense_rank() OVER (ORDER BY customer_id)::INT AS cust, store_id, city, ts, hr::UTINYINT AS hr, week,
  gmv::FLOAT gmv, discount::FLOAT discount, delivery_fee::FLOAT delivery_fee, refund::FLOAT refund, on_time,
  net_revenue::FLOAT net_revenue, rider_cost::FLOAT rider_cost, packaging::FLOAT packaging, store_cost::FLOAT store_cost,
  cm::FLOAT cm, experiment_group FROM econ ORDER BY city, store_id, ts)
  TO 'data/orders.parquet' (FORMAT parquet, COMPRESSION zstd)""")
