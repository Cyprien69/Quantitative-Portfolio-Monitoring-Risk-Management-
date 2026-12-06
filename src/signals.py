import pandas as pd
from utils import ensure_parent, load_config, project_path

def keep_dates(df, freq):
    dates = pd.DatetimeIndex(sorted(df['Date'].unique()))
    if freq == 'daily':
        return df.copy()
    period = 'W-FRI' if freq == 'weekly' else 'M'
    kept = pd.Series(dates, index=dates).groupby(dates.to_period(period)).max()
    return df[df['Date'].isin(pd.DatetimeIndex(kept.values))].copy()

def main():
    cfg = load_config()
    p = cfg['paths']
    h = cfg['hybrid_signal']
    s = cfg['strategy']
    signal_cfg = cfg.get('signal', {})

    df = pd.read_csv(project_path(p['ml_probabilities']), parse_dates=['Date'])
    df = keep_dates(df, s.get('signal_frequency', 'weekly'))

    top_n = int(s.get('top_n_assets', 5))
    no_position = h.get('no_position_label', 'NO_POSITION')

    momentum_weight = float(h.get('momentum_weight', 0.65))
    rf_weight = float(h.get('rf_weight', 0.35))

    min_momentum = float(h.get('min_momentum_score', 0.0))
    max_prob_down = float(h.get('max_prob_down', 0.65))
    min_prob_up = float(h.get('min_prob_up', 0.25))

    sell_prob_down = float(h.get('sell_prob_down', signal_cfg.get('decision_threshold', 0.45)))
    sell_momentum = float(h.get('sell_momentum_threshold', -0.02))

    positions = set()
    rows = []

    for date, g in df.groupby('Date'):
        g = g.copy()

        g['Signal'] = no_position
        g['Selected'] = 0
        g['DecisionReason'] = 'not_held'
        g['PositionBefore'] = g['Ticker'].isin(positions).astype(int)

        g['MomentumRankScore'] = g['MomentumScore'].rank(pct=True).fillna(0)
        g['RFNormalizedScore'] = ((g['RFScore'] + 1) / 2).clip(0, 1)
        g['FinalScore'] = momentum_weight * g['MomentumRankScore'] + rf_weight * g['RFNormalizedScore']
        g['Score'] = g['FinalScore']

        # 1) SELL : uniquement sur les positions déjà détenues
        held = g['Ticker'].isin(positions)
        sell = held & ((g['Prob_Down'] >= sell_prob_down) | (g['MomentumScore'] <= sell_momentum))
        g.loc[sell, ['Signal', 'DecisionReason']] = ['SELL', 'sell_prob_or_momentum']
        positions -= set(g.loc[sell, 'Ticker'])

        # 2) HOLD : on conserve les positions restantes
        hold = g['Ticker'].isin(positions)
        g.loc[hold, ['Signal', 'Selected', 'DecisionReason']] = ['HOLD', 1, 'held_no_sell']

        # 3) BUY : nouveaux actifs qui respectent momentum + RF
        free_slots = top_n - len(positions)
        buy_filter = (
            ~g['Ticker'].isin(positions)
            & (g['MomentumScore'] > min_momentum)
            & (g['Prob_Down'] <= max_prob_down)
            & (g['Prob_Up'] >= min_prob_up)
        )

        buys = g[buy_filter].sort_values('FinalScore', ascending=False).head(max(0, free_slots))
        g.loc[buys.index, ['Signal', 'Selected', 'DecisionReason']] = ['BUY', 1, 'buy_momentum_rf']
        positions |= set(buys['Ticker'])

        g['PositionAfter'] = g['Ticker'].isin(positions).astype(int)
        g['Selected'] = g['PositionAfter']
        rows.append(g)

    out = pd.concat(rows).sort_values(['Date', 'Ticker'])

    cols = [
        'Date', 'Ticker', 'MomentumScore', 'Prob_Up', 'Prob_Down',
        'RFScore', 'FinalScore', 'Score', 'Signal', 'Selected',
        'PositionBefore', 'PositionAfter', 'DecisionReason'
    ]

    out[cols].to_csv(ensure_parent(p['signals']), index=False)

    print('Signaux sauvegardés. Répartition :')
    print(out['Signal'].value_counts())

if __name__ == '__main__':
    main()
