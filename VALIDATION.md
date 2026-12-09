# Validation notes

The following checks were performed against the student's actual packaged data, not generated sample data.

- Python compilation of `app.py`, `engine.py`, and validation script.
- Seven navigation pages plus the remaining three Backtest Lab workspaces exercised through a mock Streamlit interface, with real Plotly figure construction and serialization. Edge conditions tested: restrictive screening, zero valuation weights, excluded company, insufficient historical F-score data.
- This is **not** a live Streamlit browser/UI test. Streamlit was not installed locally and package installation was unavailable. The actual deployed app needs a final interactive smoke test.
- Historical strategy outputs are provisional if selected holding-years carry unresolved price anomaly flags. This validation checks arithmetic and data alignment, not economic validity of every market-data point.
- All seven broad historical strategy paths complete eight periods under tested defaults (20 holdings, estimated $300M cap, 25 bps annual costs); narrow strategies may fail the minimum sample threshold. These results are not guarantees of future returns.

## Reproducible engine validation output
```
Default funnel: {'Universe': 1000, 'Eligible': 999, 'Safety': 861, 'Value': 171, 'Quality': 113, 'Confirmation': 113, 'Selected': 20}
High GPA 8 years, selected flag count: 2
Low STA 8 years, selected flag count: 3
High GPA + low STA 8 years, selected flag count: 1
Earnings yield 8 years, selected flag count: 1
Book-to-market 8 years, selected flag count: 9
Equity value composite 8 years, selected flag count: 4
Equity value + quality 8 years, selected flag count: 4
PASS: universe, dates, screen edges, outcome-independent selection, endpoints, annual cost, compounding, rolling windows, incomplete-period handling.
```
