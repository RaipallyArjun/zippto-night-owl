# Zippto Night Owl

Report (CFO memo on page 1): `report.pdf`

## Reproduce
1. Unzip the dataset into `./raw`.
2. `pip install -r requirements.txt -r requirements-analysis.txt`
3. `python run.py && python analysis.py && python check.py && python make_report.py`
4. `streamlit run app.py`

| File | Contents |
|---|---|
| `sql/01_clean.sql` | Cleaning and margin build-up (DuckDB) |
| `sql/02_questions.sql` | The 12 questions |
| `out/answers.md` | Answers with queries |
| `analysis.py` | Experiment, habit check, forecast, scenarios |
| `check.py` | Independent pandas cross-check |
| `app.py` | Streamlit dashboard |
