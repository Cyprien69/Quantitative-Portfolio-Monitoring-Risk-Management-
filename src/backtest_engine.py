import numpy as np
import pandas as pd
from utils import ensure_parent, get_investable_tickers, load_config, project_path

def daily_weights(weights, index, tickers):
    w = weights.pivot(index='Date', columns='Ticker', values='Weight').reindex(columns=tickers).fillna(0)
    return w.reindex(index).ffill().fillna(0).shift(1).fillna(0)  # J+1

def stop_loss(weights, returns, cfg):
    if not cfg['risk'].get('use_stop_loss_in_backtest', True): return weights
    out, stopped = weights.copy(), set()
    perf = {t: 0.0 for t in weights.columns}
    changes = set(weights.index[weights.diff().abs().sum(axis=1).fillna(0) > 1e-12])
    for d in weights.index:
        if d in changes: stopped, perf = set(), {t: 0.0 for t in weights.columns}
        today = weights.loc[d].copy()
        for t in stopped: today[t] = 0.0
        out.loc[d] = today
        for t in weights.columns:
            if today[t] > 0:
                perf[t] += returns.loc[d, t]
                if np.exp(perf[t]) - 1 <= float(cfg['risk']['stop_loss']): stopped.add(t)
    return out

def run_backtest(returns, weights, cfg):
    tickers = [t for t in get_investable_tickers(cfg) if t in returns.columns]
    returns = returns.reindex(columns=tickers).fillna(0)
    returns = returns[returns.index >= weights['Date'].min()]
    w = daily_weights(weights, returns.index, tickers)
    w = stop_loss(w, returns, cfg)
    turnover = (w - w.shift(1).fillna(0)).abs().sum(axis=1)
    cost = turnover * float(cfg['risk']['transaction_cost'])
    gross = (w * returns).sum(axis=1)
    net = gross - cost
    equity = np.exp(net.cumsum()) if cfg['data'].get('use_log_returns', True) else (1 + net).cumprod()
    hist = pd.DataFrame({'Date': returns.index, 'GrossReturn': gross, 'Turnover': turnover,
                         'TransactionCost': cost, 'NetReturn': net,
                         'CashWeight': (1 - w.sum(axis=1)).clip(lower=0), 'EquityCurve': equity})
    return hist.reset_index(drop=True), w

def main():
    cfg = load_config(); p = cfg['paths']
    returns = pd.read_csv(project_path(p['returns']), index_col=0, parse_dates=True)
    weights = pd.read_csv(project_path(p['weights_raw']), parse_dates=['Date'])
    hist, w = run_backtest(returns, weights, cfg)
    hist.to_csv(ensure_parent(p['portfolio_history']), index=False)
    w.to_csv(ensure_parent('outputs/backtest/effective_weights.csv'))
    print('Valeur finale :', round(hist['EquityCurve'].iloc[-1], 4))

if __name__ == '__main__':
    main()
