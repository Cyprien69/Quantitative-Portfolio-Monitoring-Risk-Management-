import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_signals(signals_path: str) -> pd.DataFrame:
    df = pd.read_csv(signals_path, parse_dates=["Date"])
    df = df.sort_values(by=["Date", "Ticker"]).reset_index(drop=True)
    return df


def load_returns(returns_path: str) -> pd.DataFrame:
    returns = pd.read_csv(returns_path, index_col=0, parse_dates=True)
    returns = returns.sort_index()
    return returns


def markowitz_weights(
    returns_df: pd.DataFrame,
    max_weight_per_asset: float = 0.5,
) -> np.ndarray:
    """
    Calcule les poids optimaux Markowitz en maximisant le Sharpe ratio.

    Contraintes :
    - somme des poids = 1
    - poids >= 0
    - poids <= max_weight_per_asset
    """
    returns = returns_df.dropna()

    if returns.empty or returns.shape[1] == 0:
        return np.array([])

    mu = returns.mean().values
    cov = returns.cov().values

    n_assets = len(mu)

    if n_assets == 1:
        return np.array([1.0])

    def negative_sharpe(weights: np.ndarray) -> float:
        portfolio_return = np.dot(weights, mu)
        portfolio_volatility = np.sqrt(np.dot(weights.T, np.dot(cov, weights)))

        if portfolio_volatility <= 0:
            return 0.0

        return -portfolio_return / portfolio_volatility

    constraints = {
        "type": "eq",
        "fun": lambda weights: np.sum(weights) - 1.0,
    }

    bounds = tuple((0.0, max_weight_per_asset) for _ in range(n_assets))

    initial_weights = np.ones(n_assets) / n_assets

    result = minimize(
        negative_sharpe,
        initial_weights,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
    )

    if result.success:
        return result.x

    return initial_weights


def allocate_one_date(
    date_signals: pd.DataFrame,
    returns: pd.DataFrame,
    top_n_assets: int,
    weighting_method: str,
    max_weight_per_asset: float,
    allow_cash: bool,
    markowitz_window_days: int = 252,
) -> pd.DataFrame:
    """
    Calcule les poids du portefeuille pour une seule date.

    Méthodes disponibles :
    - equal_weight : poids égaux entre les actifs sélectionnés
    - markowitz : optimisation Markowitz sur les actifs sélectionnés
    """
    df = date_signals.copy()

    required_columns = {"Date", "Ticker", "Score", "Selected"}
    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(f"Colonnes manquantes dans signals.csv : {missing_columns}")

    df["Weight"] = 0.0

    selected_df = df[df["Selected"] == 1].copy()
    selected_df = selected_df.sort_values(by="Score", ascending=False).head(top_n_assets)

    num_selected = len(selected_df)

    if num_selected == 0:
        total_invested_weight = 0.0
        cash_weight = 1.0 if allow_cash else 0.0

    else:
        selected_tickers = selected_df["Ticker"].tolist()

        if weighting_method == "equal_weight":
            equal_weight = 1.0 / num_selected
            applied_weight = min(equal_weight, max_weight_per_asset)

            df.loc[df.index.isin(selected_df.index), "Weight"] = applied_weight

        elif weighting_method == "markowitz":
            decision_date = selected_df["Date"].iloc[0]

            historical_returns = returns[returns.index < decision_date].copy()
            historical_returns = historical_returns.tail(markowitz_window_days)

            selected_returns = historical_returns[selected_tickers].dropna()

            if selected_returns.empty or len(selected_returns) < 30:
                equal_weight = 1.0 / num_selected
                applied_weight = min(equal_weight, max_weight_per_asset)
                df.loc[df.index.isin(selected_df.index), "Weight"] = applied_weight

            else:
                optimized_weights = markowitz_weights(
                    returns_df=selected_returns,
                    max_weight_per_asset=max_weight_per_asset,
                )

                if len(optimized_weights) != num_selected:
                    equal_weight = 1.0 / num_selected
                    applied_weight = min(equal_weight, max_weight_per_asset)
                    df.loc[df.index.isin(selected_df.index), "Weight"] = applied_weight

                else:
                    for ticker, weight in zip(selected_tickers, optimized_weights):
                        df.loc[df["Ticker"] == ticker, "Weight"] = weight

        else:
            raise NotImplementedError(
                f"weighting_method='{weighting_method}' non implémentée."
            )

        total_invested_weight = float(df["Weight"].sum())
        cash_weight = 1.0 - total_invested_weight

        if cash_weight < 0 and abs(cash_weight) < 1e-10:
            cash_weight = 0.0

        if (not allow_cash) and (cash_weight > 1e-12):
            raise ValueError(
                "La configuration ne permet pas de laisser du cash, "
                "mais les contraintes empêchent d'investir 100 %."
            )

    df["NumSelected"] = num_selected
    df["TotalInvestedWeight"] = total_invested_weight
    df["CashWeight"] = cash_weight

    return df


def build_weights_dataset(signals: pd.DataFrame, returns: pd.DataFrame, config: dict) -> pd.DataFrame:
    top_n_assets = config["strategy"]["top_n_assets"]
    weighting_method = config["strategy"]["weighting_method"]
    max_weight_per_asset = config["strategy"]["max_weight_per_asset"]
    allow_cash = config["strategy"]["allow_cash"]
    markowitz_window_days = config["strategy"].get("markowitz_window_days", 252)

    all_weights = []

    for date, group in signals.groupby("Date"):
        weights_for_date = allocate_one_date(
            date_signals=group,
            returns=returns,
            top_n_assets=top_n_assets,
            weighting_method=weighting_method,
            max_weight_per_asset=max_weight_per_asset,
            allow_cash=allow_cash,
            markowitz_window_days=markowitz_window_days,
        )

        all_weights.append(weights_for_date)

    if not all_weights:
        raise ValueError("Aucun poids n'a pu être calculé.")

    weights = pd.concat(all_weights, axis=0, ignore_index=True)

    ordered_columns = [
        "Date",
        "Ticker",
        "Score",
        "Selected",
        "Weight",
        "NumSelected",
        "TotalInvestedWeight",
        "CashWeight",
    ]

    weights = weights[ordered_columns]
    weights = weights.sort_values(by=["Date", "Ticker"]).reset_index(drop=True)

    return weights


def save_dataframe(df: pd.DataFrame, path_str: str) -> None:
    path = Path(path_str)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def main() -> None:
    config = load_config(CONFIG_PATH)

    signals_path = config["paths"]["signals"]
    weights_path = config["paths"]["weights_raw"]
    returns_path = config["paths"]["returns"]

    print("Chargement des signaux...")
    signals = load_signals(signals_path)

    print("Chargement des rendements...")
    returns = load_returns(returns_path)

    print("Calcul des poids...")
    weights = build_weights_dataset(signals, returns, config)

    print("Sauvegarde des poids...")
    save_dataframe(weights, weights_path)

    print("Terminé.")
    print(f"Poids sauvegardés dans : {weights_path}")


if __name__ == "__main__":
    main()