# Zippto Night Owl

Does midnight-to-4 AM grocery delivery make money? This repo cleans ~340k raw orders, builds the unit economics, reads out the free-delivery experiment and answers the 12 questions.

- **Report (CFO memo on page 1):** [`report.pdf`](report.pdf)
- **Live dashboard:** https://zippto-night-owl-fnw5anjrdwl7dbbzyzcprx.streamlit.app
- **Cleaning decisions:** [`docs/cleaning_decisions.md`](docs/cleaning_decisions.md)

## Headline findings (28 Sep to 22 Nov 2026)

| | Night (00-04 IST) | Day |
|---|---|---|
| Share of orders | 16.89% | 83.11% |
| Contribution margin per order | Rs -21.52 | Rs +97.17 |
| On-time (against each order's own promise) | 80.31% (15-min promise) | 66.58% (10-min promise) |
| Refunded GMV | 2.719% | 1.810% |

- Night orders earn about Rs 49 before store cost, but the 16 night stores cost Rs 2,300 each per night, about Rs 70 per order. Only Bengaluru and Mumbai get close to break-even; Gurugram and Hyderabad run near 22 orders per store-night against about 37 needed.
- Free delivery raised night orders per user by 14.9% but cut night margin per user by 31%. The weekly lift fell from 37% in week 1 to 3.7% in weeks 7-8 (95% CI -2.4 to +9.7), so most of it was a novelty effect.
- Night users do not order more in the day (0.432 before launch, 0.430 after).
- Recommendation: end free delivery, charge Rs 25, keep nights in Bengaluru and Mumbai, close or pilot-consolidate Gurugram and Hyderabad.

## Answers to the 12 questions
All 12 answers with their SQL are in [`out/answers.md`](out/answers.md) and in section 3 of the report. `check.py` recomputes most of them independently in pandas.

## Reproduce
1. Download the dataset zip from the brief and unzip it into `raw/` (the CSVs sit directly inside `raw/`; it is git-ignored).
2. `pip install -r requirements.txt -r requirements-analysis.txt`
3. `python run.py` builds the clean tables, prints the 12 answers and writes `data/orders.parquet`.
4. `python check.py` compares the headline answers with an independent pandas calculation.
5. `python analysis.py` writes the experiment results (`out/results.json`) and the forecast (`data/forecast.csv`).
6. `python make_report.py` rebuilds `report.pdf`.
7. `streamlit run app.py` starts the dashboard locally.

On Windows with an Application Control policy, pyarrow's DLL can be blocked. `analysis.py` therefore reads the parquet file through DuckDB.

## Files
| File | Contents |
|---|---|
| `sql/01_clean.sql` | Timestamps to IST, city spellings, de-duplication, test orders, refund linking, margin build-up |
| `sql/02_questions.sql` | The 12 questions |
| `run.py` | Runs both SQL files, writes `out/answers.md` and the dashboard data |
| `check.py` | Independent pandas check of the SQL answers |
| `analysis.py` | Randomisation checks, effects with confidence intervals, novelty, scenarios, halo and forecast |
| `app.py` | Streamlit dashboard (city, hour band, week and experiment-group filters, drill-down to store and order) |
| `make_report.py` | Builds `report.pdf` from the same SQL and results |

## Limits
Eight weeks of post-launch data and no prior-year comparison. The fee-removal scenarios assume users behave like the control group. The 4-week forecast is a flat baseline. Store cost is treated as fixed at Rs 2,300 per night-enabled store per night. An AI assistant helped write the code and drafts; section 6 of the report says what was checked by hand.
