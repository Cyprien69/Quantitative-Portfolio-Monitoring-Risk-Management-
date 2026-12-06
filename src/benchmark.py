import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path


PORTFOLIO_PATH = "outputs/backtest/portfolio_history.csv"
PRICES_PATH = "data/processed/prices.csv"
OUTPUT_PATH = "reports/charts/benchmark.png"


def load_portfolio() -> pd.DataFrame:
    portfolio = pd.read_csv(PORTFOLIO_PATH, parse_dates=["Date"])
    portfolio = portfolio.sort_values("Date").reset_index(drop=True)
    return portfolio


def load_prices() -> pd.DataFrame:
    prices = pd.read_csv(PRICES_PATH, index_col=0, parse_dates=True)
    prices = prices.sort_index()
    return prices


def compute_spy_equity(prices: pd.DataFrame) -> pd.DataFrame:
    if "SPY" not in prices.columns:
        raise ValueError("SPY est absent de prices.csv.")

    spy_returns = prices["SPY"].pct_change().fillna(0.0)
    spy_equity = (1.0 + spy_returns).cumprod()

    df = pd.DataFrame({
        "Date": spy_equity.index,
        "SPY_Equity": spy_equity.values,
    })

    return df


def main() -> None:
    print("Chargement portfolio...")
    portfolio = load_portfolio()

    print("Chargement prix...")
    prices = load_prices()

    print("Calcul benchmark SPY...")
    spy = compute_spy_equity(prices)

    print("Fusion des données...")
    df = pd.merge(
        portfolio[["Date", "EquityCurve"]],
        spy,
        on="Date",
        how="inner"
    )

    df = df.rename(columns={"EquityCurve": "Strategy_Equity"})

    Path("reports/charts").mkdir(parents=True, exist_ok=True)

    print("Génération graphique benchmark...")
    plt.figure(figsize=(12, 6))
    plt.plot(df["Date"], df["Strategy_Equity"], label="Strategy")
    plt.plot(df["Date"], df["SPY_Equity"], label="SPY")
    plt.title("Strategy vs SPY")
    plt.xlabel("Date")
    plt.ylabel("Equity Curve")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(OUTPUT_PATH)
    plt.close()

    print(f"Graphique sauvegardé : {OUTPUT_PATH}")


if __name__ == "__main__":
    main()