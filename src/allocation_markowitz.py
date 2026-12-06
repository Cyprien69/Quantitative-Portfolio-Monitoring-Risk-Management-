import numpy as np
import pandas as pd
from scipy.optimize import minimize
from utils import ensure_parent, load_config, project_path

def monthly_dates(dates, freq):
    dates = pd.DatetimeIndex(sorted(dates.unique()))
    if freq == 'daily': return dates
    period = 'M' if freq == 'monthly' else 'W-FRI'
    return pd.DatetimeIndex(pd.Series(dates, index=dates).groupby(dates.to_period(period)).max().values)

def equal_weight(n, budget, max_w):
    return np.repeat(min(budget / n, max_w), n) if n else np.array([])

def markowitz(hist, budget, max_w, rf=0):
    n = hist.shape[1]
    if n <= 1: return equal_weight(n, budget, max_w)
    budget = min(budget, n * max_w)
    mu, cov = hist.mean().values, hist.cov().values
    def obj(w):
        vol = np.sqrt(w.T @ cov @ w)
        return 1e6 if vol == 0 else -((w @ mu - rf / 252 * w.sum()) / vol)
    res = minimize(obj, equal_weight(n, budget, max_w), bounds=[(0, max_w)] * n,
                   constraints={'type': 'eq', 'fun': lambda w: w.sum() - budget})
    return np.clip(res.x, 0, max_w) if res.success else equal_weight(n, budget, max_w)

def vix_budget(prices, date, cfg):
    budget = 1 - float(cfg['strategy']['min_cash_weight'])
    v = cfg['risk'].get('vix_filter', {})
    if not v.get('active', False) or v.get('ticker') not in prices.columns: return budget
    s = prices[v['ticker']].dropna(); s = s[s.index <= date]
    if len(s) and s.iloc[-1] >= float(v['high_risk_level']):
        return min(budget, float(v['max_total_equity_exposure_if_high_risk']))
    if len(s) and s.iloc[-1] >= float(v['warning_level']):
        return min(budget, 0.80)
    return budget

def main():
    cfg = load_config(); p = cfg['paths']; s = cfg['strategy']
    signals = pd.read_csv(project_path(p['signals']), parse_dates=['Date'])
    returns = pd.read_csv(project_path(p['returns']), index_col=0, parse_dates=True)
    prices = pd.read_csv(project_path(p['prices']), index_col=0, parse_dates=True)
    rows, max_w, top_n = [], float(s['max_weight_per_asset']), int(s['top_n_assets'])

    for date in monthly_dates(signals['Date'], s.get('rebalancing_frequency', 'monthly')):
        info_date = signals.loc[signals['Date'] <= date, 'Date'].max()
        g = signals[signals['Date'] == info_date].copy(); g['Date'], g['InfoDate'], g['Weight'] = date, info_date, 0.0
        selected = g[g['Selected'] == 1].sort_values('Score', ascending=False).head(top_n)
        tickers = selected['Ticker'].tolist()
        budget = min(vix_budget(prices, date, cfg), len(tickers) * max_w)
        hist = returns[returns.index < date].tail(int(cfg['allocation']['lookback_returns_window'])).reindex(columns=tickers).dropna()
        w = markowitz(hist, budget, max_w, float(cfg['allocation'].get('risk_free_rate', 0))) if len(tickers) else []
        for t, weight in zip(tickers, w): g.loc[g['Ticker'] == t, 'Weight'] = float(weight)
        g['CashWeight'] = 1 - g['Weight'].sum()
        g['TotalInvestedWeight'] = g['Weight'].sum()
        g['NumSelected'] = int((g['Weight'] > 0).sum())
        rows.append(g)

    out = pd.concat(rows).sort_values(['Date','Ticker'])
    cols = ['Date','InfoDate','Ticker','Signal','Selected','Score','Weight','CashWeight','TotalInvestedWeight','NumSelected']
    out[cols].to_csv(ensure_parent(p['weights_raw']), index=False)
    print('Poids sauvegardés :', p['weights_raw'])

if __name__ == '__main__':
    main()
