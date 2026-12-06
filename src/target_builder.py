import pandas as pd
from utils import ensure_parent, get_investable_tickers, load_config, project_path

def main():
    cfg = load_config(); p = cfg['paths']; s = cfg['signal']
    df = pd.read_csv(project_path(p['features']), parse_dates=['Date'])
    df = df[df['Ticker'].isin(get_investable_tickers(cfg))].copy()
    h = int(s['target_horizon_days'])
    df = df.sort_values(['Ticker', 'Date'])
    df['Future_Return'] = df.groupby('Ticker')['Price'].shift(-h) / df['Price'] - 1
    df = df.dropna(subset=['Future_Return']).copy()
    df['Target'] = 0
    df.loc[df['Future_Return'] >= float(s['target_up_threshold']), 'Target'] = 1
    df.loc[df['Future_Return'] <= float(s['target_down_threshold']), 'Target'] = -1
    df.to_csv(ensure_parent(p['ml_dataset']), index=False)
    print('Dataset ML :', df.shape, '\n', df['Target'].value_counts().sort_index())

if __name__ == '__main__':
    main()
