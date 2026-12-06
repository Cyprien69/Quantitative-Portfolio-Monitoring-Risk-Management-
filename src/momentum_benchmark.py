import json
import pandas as pd
from backtest_engine import run_backtest
from metrics import compute_metrics
from utils import add_momentum, ensure_parent, get_investable_tickers, load_config, project_path

def main():
    cfg = load_config(); p = cfg['paths']; s = cfg['strategy']
    feat = pd.read_csv(project_path(p['features']), parse_dates=['Date'])
    feat = add_momentum(feat[feat['Ticker'].isin(get_investable_tickers(cfg))], cfg)
    dates = pd.DatetimeIndex(sorted(feat['Date'].unique()))
    dates = pd.DatetimeIndex(pd.Series(dates, index=dates).groupby(dates.to_period('M')).max().values)
    dates = dates[dates >= pd.read_csv(project_path(p['weights_raw']), parse_dates=['Date'])['Date'].min()]
    rows, max_w, top_n = [], float(s['max_weight_per_asset']), int(s['top_n_assets'])
    for d in dates:
        g = feat[feat['Date'] == d].copy(); g['Weight'] = 0.0
        sel = g[g['MomentumScore'] > 0].sort_values('MomentumScore', ascending=False).head(top_n)
        w = min((1 - float(s['min_cash_weight'])) / max(len(sel), 1), max_w)
        g.loc[sel.index, 'Weight'] = w
        rows.append(g[['Date','Ticker','Weight']])
    weights = pd.concat(rows); weights.to_csv(ensure_parent(p['momentum_weights']), index=False)
    returns = pd.read_csv(project_path(p['returns']), index_col=0, parse_dates=True)
    hist, _ = run_backtest(returns, weights, cfg)
    hist.to_csv(ensure_parent(p['momentum_history']), index=False)
    m = compute_metrics(hist, float(cfg['allocation'].get('risk_free_rate', 0)))
    with open(ensure_parent(p['momentum_metrics']), 'w', encoding='utf-8') as f: json.dump(m, f, indent=2)
    print('Momentum pur final equity :', round(m['final_equity'], 4))

if __name__ == '__main__':
    main()
