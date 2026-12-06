import json
from pathlib import Path

import numpy as np
import pandas as pd


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    """
    Charge le fichier de configuration JSON.
    """
    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_portfolio_history(portfolio_history_path: str) -> pd.DataFrame:
    """
    Charge l'historique du portefeuille généré par backtest_engine.py.

    Colonnes attendues :
    - Date
    - GrossReturn
    - Turnover
    - TransactionCost
    - NetReturn
    - CashWeight
    - EquityCurve
    """
    df = pd.read_csv(portfolio_history_path, parse_dates=["Date"])
    df = df.sort_values(by="Date").reset_index(drop=True)
    return df


def compute_cumulative_return(history: pd.DataFrame) -> float:
    """
    Rendement cumulé total :
    Equity finale - 1
    """
    if history.empty:
        return 0.0
    return float(history["EquityCurve"].iloc[-1] - 1.0)


def compute_annualized_return(history: pd.DataFrame, trading_days_per_year: int = 252) -> float:
    """
    Rendement annualisé à partir de la courbe cumulée.
    """
    if history.empty:
        return 0.0

    n_days = len(history)
    if n_days == 0:
        return 0.0

    initial_equity = float(history["EquityCurve"].iloc[0])
    final_equity = float(history["EquityCurve"].iloc[-1])

    if initial_equity <= 0 or final_equity <= 0:
        return 0.0

    return float((final_equity / initial_equity) ** (trading_days_per_year / n_days) - 1.0)


def compute_annualized_volatility(history: pd.DataFrame, trading_days_per_year: int = 252) -> float:
    """
    Volatilité annualisée des rendements nets journaliers.
    """
    if history.empty:
        return 0.0

    daily_vol = history["NetReturn"].std(ddof=1)

    if pd.isna(daily_vol):
        return 0.0

    return float(daily_vol * np.sqrt(trading_days_per_year))


def compute_sharpe_ratio(
    annualized_return: float,
    annualized_volatility: float,
    risk_free_rate: float = 0.0,
) -> float:
    """
    Sharpe ratio simplifié.
    """
    if annualized_volatility <= 0:
        return 0.0

    return float((annualized_return - risk_free_rate) / annualized_volatility)


def compute_drawdown_series(history: pd.DataFrame) -> pd.Series:
    """
    Calcule la série de drawdown.
    """
    if history.empty:
        return pd.Series(dtype=float)

    running_peak = history["EquityCurve"].cummax()
    drawdown = history["EquityCurve"] / running_peak - 1.0
    return drawdown


def compute_max_drawdown(history: pd.DataFrame) -> float:
    """
    Max drawdown = minimum de la série de drawdown.
    """
    if history.empty:
        return 0.0

    drawdown = compute_drawdown_series(history)

    if drawdown.empty:
        return 0.0

    return float(drawdown.min())


def compute_turnover_metrics(history: pd.DataFrame) -> dict:
    """
    Calcule les métriques liées au turnover.
    """
    if history.empty:
        return {
            "turnover_total": 0.0,
            "turnover_mean_daily": 0.0,
            "number_of_rebalances": 0,
        }

    turnover_total = float(history["Turnover"].sum())
    turnover_mean_daily = float(history["Turnover"].mean())
    number_of_rebalances = int((history["Turnover"] > 0).sum())

    return {
        "turnover_total": turnover_total,
        "turnover_mean_daily": turnover_mean_daily,
        "number_of_rebalances": number_of_rebalances,
    }


def compute_cash_metrics(history: pd.DataFrame) -> dict:
    """
    Calcule quelques métriques utiles sur le cash.
    """
    if history.empty:
        return {
            "average_cash_weight": 0.0,
            "min_cash_weight": 0.0,
            "max_cash_weight": 0.0,
        }

    return {
        "average_cash_weight": float(history["CashWeight"].mean()),
        "min_cash_weight": float(history["CashWeight"].min()),
        "max_cash_weight": float(history["CashWeight"].max()),
    }


def compute_all_metrics(history: pd.DataFrame) -> dict:
    """
    Calcule l'ensemble des métriques principales du backtest.
    """
    cumulative_return = compute_cumulative_return(history)
    annualized_return = compute_annualized_return(history)
    annualized_volatility = compute_annualized_volatility(history)
    sharpe_ratio = compute_sharpe_ratio(annualized_return, annualized_volatility)
    max_drawdown = compute_max_drawdown(history)

    turnover_metrics = compute_turnover_metrics(history)
    cash_metrics = compute_cash_metrics(history)

    metrics = {
        "cumulative_return": cumulative_return,
        "annualized_return": annualized_return,
        "annualized_volatility": annualized_volatility,
        "sharpe_ratio": sharpe_ratio,
        "max_drawdown": max_drawdown,
        "turnover_total": turnover_metrics["turnover_total"],
        "turnover_mean_daily": turnover_metrics["turnover_mean_daily"],
        "number_of_rebalances": turnover_metrics["number_of_rebalances"],
        "average_cash_weight": cash_metrics["average_cash_weight"],
        "min_cash_weight": cash_metrics["min_cash_weight"],
        "max_cash_weight": cash_metrics["max_cash_weight"],
    }

    return metrics


def save_metrics(metrics: dict, path_str: str) -> None:
    """
    Sauvegarde les métriques au format JSON.
    """
    path = Path(path_str)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as file:
        json.dump(metrics, file, indent=2)


def print_metrics(metrics: dict) -> None:
    """
    Affiche les métriques de façon lisible dans la console.
    """
    print("\n===== PERFORMANCE METRICS =====")
    for key, value in metrics.items():
        print(f"{key}: {value}")


def main() -> None:
    config = load_config(CONFIG_PATH)

    portfolio_history_path = config["paths"]["portfolio_history"]
    performance_metrics_path = config["paths"]["performance_metrics"]

    print("Chargement de l'historique du portefeuille...")
    history = load_portfolio_history(portfolio_history_path)

    print("Calcul des métriques...")
    metrics = compute_all_metrics(history)

    print("Sauvegarde des métriques...")
    save_metrics(metrics, performance_metrics_path)

    print_metrics(metrics)

    print("\nTerminé.")
    print(f"Métriques sauvegardées dans : {performance_metrics_path}")


if __name__ == "__main__":
    main()