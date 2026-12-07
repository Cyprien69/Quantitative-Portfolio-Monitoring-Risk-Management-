# Mini Hedge Fund AI - Quantitative Portfolio Monitoring (Python + Excel VBA)

**English** | [Français](README.fr.md)

> **ESME 2026** project: Python portfolio allocation pipeline driven from an Excel / VBA workbook (refresh, dashboard, risk alerts, PDF export, log and scheduler).

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Excel VBA](https://img.shields.io/badge/Excel-VBA-217346?logo=microsoftexcel&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-Random%20Forest-F7931E?logo=scikitlearn&logoColor=white)
![SciPy](https://img.shields.io/badge/SciPy-Markowitz-8CAAE6?logo=scipy&logoColor=white)

**Try the dashboard online:** [![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/Cyprien69/Quantitative-Portfolio-Monitoring-Risk-Management-?quickstart=1)

---

## Objective
Build a monitoring tool for an ETF portfolio: Python computes the signals, the allocation and the backtest, while Excel / VBA is the interface used to run the calculations, track risk indicators and produce the reporting.

```
Data → Features → Random Forest → Hybrid signals → Markowitz → Backtest → VBA export → Excel dashboard
```

## Excel / VBA interface
The workbook `projet_vba.xlsm` (source code in `code_vba.bas`) includes:

- **FullRefresh**: runs `src/main.py`, imports the CSV files from `outputs/vba/` and rebuilds the dashboard
- **Analysis date selection**: drop-down list to review the portfolio at a past date
- **Dashboard**: key metrics, strategy / benchmark / momentum curves, allocation (pie and bar charts), colour-coded BUY / HOLD / SELL signals
- **Risk alerts**: drawdown, VaR, CVaR, volatility and Sharpe compared with thresholds
- **PDF export** of the dashboard
- **Log** (LOGS sheet) and **scheduler** for automatic refresh every 30 minutes

The workbook must stay at the root of the project, next to the `src/` folder. Enable macros when opening it.

## Backtest results (2013 – 2026)

| Metric | Hybrid strategy | Pure momentum | S&P 500 |
|---|---|---|---|
| Final value (base 1) | × 3.55 | × 3.07 | × 6.32 |
| Annualised return | **10.0%** | 8.8% | 14.8% |
| Annualised volatility | **11.6%** | 12.9% | 16.9% |
| Sharpe ratio | **0.86** | 0.68 | 0.88 |
| Max drawdown | **−19.6%** | −22.7% | −33.7% |

Figures as of June 2026. The dashboard can update the data to today (button in the sidebar), so the figures change slightly over time.

The strategy returns less than the S&P 500 but with much lower volatility and a drawdown almost halved. The Random Forest is retrained every year using past data only (walk-forward): every prediction used in the backtest is out-of-sample. The years 2010 – 2012 are only used for the initial training.

![Dashboard](docs/dashboard.png)

## Strategy
- **Universe**: 13 ETFs (SPY, QQQ, US sectors XLK, SOXX, XLY, XLV, XLI, XLF, XLE, XLP, XLU, TLT bonds, GLD gold) + VIX as a market context indicator.
- **Momentum**: `0.10 × R20 + 0.75 × R60 + 0.15 × R120`, adjusted for volatility.
- **Random Forest** (200 trees, depth 6): probability of rise / neutral / fall over 20 days. Out-of-sample accuracy: 37% on 3 classes.
- **Hybrid signal**: `0.65 × momentum + 0.35 × RF` → BUY / HOLD / SELL / NO_POSITION, weekly signals.
- **Allocation**: Markowitz (max Sharpe over 252 days), 5 assets max, 20% max per asset, 5% minimum cash, monthly rebalancing.
- **Risk**: invested budget reduced when the VIX exceeds 25 then 30, −10% stop-loss, 0.1% fees per transaction.

## Limitations

- **Parameters calibrated on the backtest period** (momentum / RF weights, thresholds): risk of overfitting.
- **Hybrid / pure momentum comparison**: pure momentum uses neither Markowitz, nor the VIX filter, nor the stop-loss. The gap therefore does not come only from the Random Forest.
- **Sharpe ratio without risk-free rate**: deliberate assumption.
- **Simplified execution**: no slippage or taxes, USD-denominated ETFs without currency effects.
- **Yahoo Finance data** (via yfinance): free but not audited.

## Run the project

```bash
git clone https://github.com/Cyprien69/Quantitative-Portfolio-Monitoring-Risk-Management-.git
cd Quantitative-Portfolio-Monitoring-Risk-Management-
pip install -r requirements.txt
python src/main.py          # full pipeline + export for Excel
```

Then open `projet_vba.xlsm` and click **FullRefresh**, or launch the web dashboard:

```bash
streamlit run app.py
```

## Structure

| File | Role |
|---|---|
| `projet_vba.xlsm` | Excel / VBA interface |
| `code_vba.bas` | VBA code of the workbook (readable without Excel) |
| `src/main.py` | Pipeline orchestrator |
| `src/data_loader.py` | Price download (yfinance) |
| `src/feature_engineering.py` | Technical indicators (RSI, MACD, ADX, volatility…) |
| `src/target_builder.py` | ML targets (rise / neutral / fall over 20 days) |
| `src/model_rf.py` | Walk-forward Random Forest |
| `src/signals.py` | Hybrid score and signals |
| `src/allocation_markowitz.py` | Weight optimisation and VIX filter |
| `src/backtest_engine.py` | Backtest with stop-loss and fees |
| `src/metrics.py` | Return, volatility, Sharpe, drawdown, VaR / CVaR |
| `src/benchmark.py`, `src/momentum_benchmark.py` | S&P 500 and pure momentum benchmarks |
| `src/export_vba.py` | Prepares the CSV files read by Excel (`outputs/vba/`) |
| `app.py` | Streamlit web dashboard |
| `config/config.json` | Universe and parameters |
