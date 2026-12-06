import json
from pathlib import Path

import numpy as np
import pandas as pd


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    """
    Charge le fichier de configuration JSON.

    Parameters
    ----------
    config_path : Path
        Chemin vers le fichier de configuration.

    Returns
    -------
    dict
        Dictionnaire contenant la configuration du projet.
    """
    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_prices(prices_path: str) -> pd.DataFrame:
    """
    Charge le fichier CSV des prix.

    Parameters
    ----------
    prices_path : str
        Chemin du fichier CSV des prix.

    Returns
    -------
    pd.DataFrame
        DataFrame de prix avec index de dates et colonnes = tickers.
    """
    prices = pd.read_csv(prices_path, index_col=0, parse_dates=True)
    prices = prices.sort_index()
    return prices


def compute_features_for_one_ticker(price_series: pd.Series, lookback_window: int) -> pd.DataFrame:
    """
    Calcule les features pour un seul ticker.

    Features calculées :
    - Price
    - RollingMean
    - RollingStd
    - Deviation
    - ZScore
    - MA_50
    - Return_20D
    - Return_60D
    - Volatility_20D
    """
    price_series = price_series.dropna().copy()

    df = pd.DataFrame(index=price_series.index)
    df["Price"] = price_series

    rolling_mean = price_series.rolling(window=lookback_window, min_periods=lookback_window).mean()
    rolling_std = price_series.rolling(window=lookback_window, min_periods=lookback_window).std()
    ma_20 = price_series.rolling(window=20, min_periods=20).mean()
    ma_50 = price_series.rolling(window=50, min_periods=50).mean()

    df["RollingMean"] = rolling_mean
    df["RollingStd"] = rolling_std
    df["MA_20"] = price_series.rolling(window=20, min_periods=20).mean()
    df["MA_50"] = price_series.rolling(window=50, min_periods=50).mean()
    df["MA_100"] = price_series.rolling(window=100, min_periods=100).mean()
    df["Deviation"] = df["Price"] - df["RollingMean"]

    df["ZScore"] = np.where(
        df["RollingStd"] > 0,
        df["Deviation"] / df["RollingStd"],
        np.nan
    )

    df["Return_20D"] = price_series.pct_change(periods=20)
    df["Return_60D"] = price_series.pct_change(periods=60)
    df["Return_120D"] = price_series.pct_change(periods=120)
    df["Volatility_20D"] = price_series.pct_change().rolling(
        window=20,
        min_periods=20
    ).std()

    return df

def build_features_dataset(prices: pd.DataFrame, lookback_window: int) -> pd.DataFrame:
    """
    Construit le dataset complet des features pour tous les tickers.

    Format final :
    Date | Ticker | Price | RollingMean | RollingStd | Deviation | ZScore
         | Return_5D | Return_Lookback | Volatility_Lookback

    Parameters
    ----------
    prices : pd.DataFrame
        DataFrame des prix, colonnes = tickers.
    lookback_window : int
        Fenêtre de calcul des indicateurs.

    Returns
    -------
    pd.DataFrame
        DataFrame long contenant toutes les features.
    """
    all_features = []

    for ticker in prices.columns:
        ticker_prices = prices[ticker]

        ticker_features = compute_features_for_one_ticker(
            price_series=ticker_prices,
            lookback_window=lookback_window
        )

        ticker_features["Ticker"] = ticker
        ticker_features = ticker_features.reset_index()

        if "Date" not in ticker_features.columns:
            ticker_features = ticker_features.rename(columns={ticker_features.columns[0]: "Date"})

        all_features.append(ticker_features)

    if not all_features:
        raise ValueError("Aucune feature n'a pu être calculée. Vérifie les données de prix.")

    features = pd.concat(all_features, axis=0, ignore_index=True)

    ordered_columns = [
        "Date",
        "Ticker",
        "Price",
        "RollingMean",
        "RollingStd",
        "Deviation",
        "MA_20",
        "MA_50",
        "MA_100",
        "ZScore",
        "Return_20D",
        "Return_60D",
        "Return_120D",
        "Volatility_20D",
    ]

    features = features[ordered_columns]
    features = features.sort_values(by=["Date", "Ticker"]).reset_index(drop=True)

    return features


def save_dataframe(df: pd.DataFrame, path_str: str) -> None:
    """
    Sauvegarde un DataFrame en CSV en créant les dossiers si nécessaire.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame à sauvegarder.
    path_str : str
        Chemin cible du fichier CSV.
    """
    path = Path(path_str)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def main() -> None:
    """
    Point d'entrée du module feature engineering.
    """
    config = load_config(CONFIG_PATH)

    prices_path = config["paths"]["prices"]
    features_path = config["paths"]["features"]
    lookback_window = config["signal"]["lookback_window"]

    print("Chargement des prix...")
    prices = load_prices(prices_path)

    print("Calcul des features...")
    features = build_features_dataset(prices, lookback_window)

    print("Sauvegarde des features...")
    save_dataframe(features, features_path)

    print("Terminé.")
    print(f"Features sauvegardées dans : {features_path}")


if __name__ == "__main__":
    main()