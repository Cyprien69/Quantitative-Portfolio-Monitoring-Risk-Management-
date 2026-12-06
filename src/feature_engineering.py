import numpy as np
import pandas as pd
from utils import ensure_parent, load_config, project_path

def prices(path):
    return pd.read_csv(project_path(path), index_col=0, parse_dates=True).sort_index()

def rsi(close, n=14):
    d = close.diff()
    gain = d.clip(lower=0).rolling(n).mean()
    loss = (-d.clip(upper=0)).rolling(n).mean()
    return (100 - 100 / (1 + gain / loss.replace(0, np.nan))).fillna(50)

def macd(close, fast=12, slow=26, signal=9):
    m = close.ewm(span=fast, adjust=False).mean() - close.ewm(span=slow, adjust=False).mean()
    s = m.ewm(span=signal, adjust=False).mean()
    return m, s, m - s

def adx(high, low, close, n=14):
    pc = close.shift(1)
    tr = pd.concat([(high-low), (high-pc).abs(), (low-pc).abs()], axis=1).max(axis=1)
    up, down = high.diff(), -low.diff()
    plus = pd.Series(np.where((up > down) & (up > 0), up, 0), index=high.index)
    minus = pd.Series(np.where((down > up) & (down > 0), down, 0), index=high.index)
    atr = tr.rolling(n).mean()
    pdi = 100 * plus.rolling(n).mean() / atr.replace(0, np.nan)
    mdi = 100 * minus.rolling(n).mean() / atr.replace(0, np.nan)
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.rolling(n).mean().fillna(0)

def make_features(t, c, h, l):
    df = pd.DataFrame({'Date': c.index, 'Ticker': t, 'Price': c})
    for n in [5, 20, 60, 120]:
        df[f'Return_{n}D'] = c.pct_change(n)
    daily = c.pct_change()
    df['Volatility_20D'] = daily.rolling(20).std()
    df['Volatility_60D'] = daily.rolling(60).std()
    ma20, ma50 = c.rolling(20).mean(), c.rolling(50).mean()
    df['Price_vs_MA50'] = c / ma50 - 1
    df['MA20_vs_MA50'] = ma20 / ma50 - 1
    df['RSI_14'] = rsi(c)
    df['MACD'], df['MACD_Signal'], df['MACD_Hist'] = macd(c)
    df['ADX_14'] = adx(h, l, c)
    return df.replace([np.inf, -np.inf], np.nan)

def main():
    cfg = load_config(); p = cfg['paths']
    close, high, low = prices(p['close']), prices(p['high']), prices(p['low'])
    frames = [make_features(t, close[t], high[t], low[t]) for t in close.columns]
    out = pd.concat(frames).dropna(subset=['Return_120D']).reset_index(drop=True)
    out.to_csv(ensure_parent(p['features']), index=False)
    print('Features sauvegardées :', out.shape)

if __name__ == '__main__':
    main()
