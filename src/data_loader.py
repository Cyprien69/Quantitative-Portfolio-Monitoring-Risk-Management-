import numpy as np
import yfinance as yf
from utils import ensure_parent, get_all_tickers, load_config

def field(data, name, tickers):
    if name == 'Adj Close' and name not in data.columns.get_level_values(0):
        name = 'Close'
    out = data[name] if hasattr(data.columns, 'levels') else data[[name]]
    if not hasattr(data.columns, 'levels'):
        out.columns = tickers[:1]
    return out.reindex(columns=tickers).sort_index()

def save(df, path):
    df.to_csv(ensure_parent(path))

def main():
    cfg = load_config()
    tickers = get_all_tickers(cfg)
    data = yf.download(tickers, start=cfg['data']['start_date'], end=cfg['data'].get('end_date') or None,
                       interval='1d', auto_adjust=False, progress=False, group_by='column')
    close = field(data, 'Adj Close', tickers).ffill().dropna(how='all')
    high = field(data, 'High', tickers).reindex(close.index).ffill()
    low = field(data, 'Low', tickers).reindex(close.index).ffill()
    volume = field(data, 'Volume', tickers).reindex(close.index).fillna(0)
    returns = np.log(close / close.shift(1)).replace([np.inf, -np.inf], np.nan).fillna(0)
    p = cfg['paths']
    for df, key in [(close,'prices'),(close,'close'),(high,'high'),(low,'low'),(volume,'volume'),(returns,'returns')]:
        save(df, p[key])
    print('Données sauvegardées.')

if __name__ == '__main__':
    main()
