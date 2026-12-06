from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

def project_path(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p

def load_config():
    with open(project_path('config/config.json'), encoding='utf-8') as f:
        return json.load(f)

def ensure_parent(p):
    p = project_path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p

def get_all_tickers(cfg):
    return [a['ticker'] for a in cfg['universe']['assets']]

def get_investable_tickers(cfg):
    return [a['ticker'] for a in cfg['universe']['assets'] if a.get('investable', True)]

def read_csv(path, **kw):
    return pd.read_csv(project_path(path), **kw)

def add_momentum(df, cfg):
    w = cfg['signal']['benchmark_signal']['weights']
    df = df.copy()
    df['MomentumScore'] = (float(w['Return_20D']) * df['Return_20D'].fillna(0)
                         + float(w['Return_60D']) * df['Return_60D'].fillna(0)
                         + float(w['Return_120D']) * df['Return_120D'].fillna(0))
    vol = df.get('Volatility_60D', pd.Series(1, index=df.index)).fillna(df.get('Volatility_60D', pd.Series(1)).median())
    df['RiskAdjustedMomentum'] = df['MomentumScore'] / (vol + 1e-6)
    return df
