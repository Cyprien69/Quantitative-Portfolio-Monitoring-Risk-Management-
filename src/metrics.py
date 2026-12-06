import json
import numpy as np
import pandas as pd
from utils import ensure_parent, load_config, project_path

def var_cvar(r, level=0.95):
    q = r.quantile(1 - level)
    return float(max(0, -q)), float(max(0, -r[r <= q].mean()))

def compute_metrics(hist, rf=0, days=252):
    n, start, end = len(hist), hist['EquityCurve'].iloc[0], hist['EquityCurve'].iloc[-1]
    ann_ret = (end / start) ** (days / n) - 1
    ann_vol = hist['NetReturn'].std() * np.sqrt(days)
    dd = hist['EquityCurve'] / hist['EquityCurve'].cummax() - 1
    var95, cvar95 = var_cvar(hist['NetReturn'].dropna())
    return {'start_date': str(hist['Date'].iloc[0].date()), 'end_date': str(hist['Date'].iloc[-1].date()),
            'number_of_days': int(n), 'cumulative_return': float(end / start - 1),
            'annualized_return': float(ann_ret), 'annualized_volatility': float(ann_vol),
            'sharpe_ratio': float((ann_ret - rf) / ann_vol if ann_vol > 0 else 0),
            'max_drawdown': float(dd.min()), 'VaR_95': var95, 'CVaR_95': cvar95,
            'turnover_total': float(hist['Turnover'].sum()), 'turnover_mean_daily': float(hist['Turnover'].mean()),
            'number_of_rebalances': int((hist['Turnover'] > 1e-12).sum()),
            'total_transaction_cost': float(hist['TransactionCost'].sum()),
            'average_cash_weight': float(hist['CashWeight'].mean()),
            'min_cash_weight': float(hist['CashWeight'].min()), 'max_cash_weight': float(hist['CashWeight'].max()),
            'final_equity': float(end)}

def main():
    cfg = load_config(); p = cfg['paths']
    hist = pd.read_csv(project_path(p['portfolio_history']), parse_dates=['Date'])
    m = compute_metrics(hist, float(cfg['allocation'].get('risk_free_rate', 0)))
    with open(ensure_parent(p['performance_metrics']), 'w', encoding='utf-8') as f: json.dump(m, f, indent=2)
    for k, v in m.items(): print(f'{k}: {v:.4f}' if isinstance(v, float) else f'{k}: {v}')

if __name__ == '__main__':
    main()
