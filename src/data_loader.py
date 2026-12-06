import json
from pathlib import Path

import pandas as pd
import yfinance as yf


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def extract_tickers(config: dict) -> list[str]:
    return [asset["ticker"] for asset in config["universe"]["assets"]]


def download_prices(tickers: list[str], start_date: str, end_date: str) -> pd.DataFrame:
    data = yf.download(tickers, start=start_date, end=end_date, auto_adjust=False, progress=False)

    if "Adj Close" in data.columns.get_level_values(0):
        prices = data["Adj Close"].copy()
    elif "Close" in data.columns.get_level_values(0):
        prices = data["Close"].copy()
    else:
        raise ValueError("Impossible de trouver 'Adj Close' ou 'Close' dans les données téléchargées.")

    return prices


def compute_returns(prices: pd.DataFrame) -> pd.DataFrame:
    return prices.pct_change().dropna(how="all")


def save_dataframe(df: pd.DataFrame, path_str: str) -> None:
    path = Path(path_str)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=True)


def main() -> None:
    config = load_config(CONFIG_PATH)

    start_date = config["data"]["start_date"]
    end_date = config["data"]["end_date"]
    prices_path = config["paths"]["prices"]
    returns_path = config["paths"]["returns"]

    tickers = extract_tickers(config)

    print("Téléchargement des prix...")
    prices = download_prices(tickers, start_date, end_date)

    print("Calcul des rendements...")
    returns = compute_returns(prices)

    print("Sauvegarde des fichiers...")
    save_dataframe(prices, prices_path)
    save_dataframe(returns, returns_path)

    print("Terminé.")
    print(f"Prix sauvegardés dans : {prices_path}")
    print(f"Rendements sauvegardés dans : {returns_path}")


if __name__ == "__main__":
    main()