# QuantEdge — Long Investment Lab
ACCT 3343 | Financial Accounting Analysis | Educational quantitative research

## Launch
Python 3.11 or 3.12 recommended. From this folder:
```bash
pip install -r requirements.txt
streamlit run app.py
```
For Streamlit Community Cloud, create a **new** public GitHub repository (do not overwrite the short app), upload the contents of this folder including `data/`, `.streamlit/`, `app.py`, `engine.py`, `requirements.txt`, and `README.md`, then deploy with main file `app.py` and branch `main`. The archive itself is not the deployment file. Use Python 3.11 or 3.12 in Cloud advanced settings if offered. No API keys or live downloads needed. Verify permission to publicly redistribute the packaged market-data snapshot under its provider's terms before making a public repository; this educational build uses data collected by the student.

## Start with the defaults
Market Overview → Screening Journey → Strategy Builder → Company Explorer → Portfolio Lab → Backtest Lab → Research & Methodology. Use the sidebar preset, screening settings and valuation/final weights throughout. The Backtest Lab has four workspaces: Performance, Time Machine, Robustness & stress, Valuation Horse Race. Current screening settings do not alter the separately specified historical models.

## Design decisions
- 1,000-company static snapshot from the student's Yahoo collector (2026-12-09). Both previous pitch tickers are excluded. The course's 50-company dataset is not used.
- Default current screen: min market cap USD 300m, statement age <=550 days, accrual score cutoff 10/100, five-ratio valuation composite (40/25/10/10/15), top 25% value tranche, F-score >=6, final quality/value/confirmation weights 60/30/10, top 20. No optimized or guaranteed returns. Altman Z is diagnostic, not a universal cross-industry filter.
- Current relative ranks exclude missing active inputs. Sector-relative option falls back to whole-stage ranks for sectors with fewer than five observations. Optional franchise proxies include three-year average margins, average ROA and margin stability; not full textbook franchise power. Operating-revenue proxy and SNOA proxy are disclosed.
- SEC historical panel covers 2018–2025 formations, 899 companies with SEC records; 6,338 company-years. Separate historical strategies, not a historical test of the entire current model. Filing cutoff and six-month lag, equal-weight buy-and-hold, S&P 500 total return, fixed annual cost as a percentage of full allocation. No use of future return fields in selection. Missing selected endpoints invalidate the year; no replacements. If any selected year is invalid, no compounded result across the requested period. Minimum 30 eligible records per year.
- Present-day survivor universe, estimated historical market caps, incomplete historical debt/lease and F-score data, limited years, unresolved corporate action flags. Historical price flags are retained and disclosed; zero-return diagnostic is explicitly non-investable and ex-post. Portfolio Lab is retrospective, not a genuine stock-selection backtest.
- No live data refresh, predictions, automated trading, or individualized investment advice.

## Test status
See `VALIDATION.md`. Python/Plotly and data calculations were checked locally; a live Streamlit browser session could not be run in the creation environment because Streamlit was unavailable and package installation was blocked. Deploy and inspect the pages before submission. No grading outcome guaranteed.
