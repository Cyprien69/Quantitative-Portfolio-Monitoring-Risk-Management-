import json
from pathlib import Path

import pandas as pd


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_returns(returns_path: str) -> pd.DataFrame:
    """
    Charge les rendements journaliers.
    Index = dates
    Colonnes = tickers
    """
    returns = pd.read_csv(returns_path, index_col=0, parse_dates=True)
    returns = returns.sort_index()
    return returns


def load_raw_weights(weights_path: str) -> pd.DataFrame:
    """
    Charge les poids bruts hebdomadaires.
    Format attendu :
    Date | Ticker | Score | Selected | Weight | NumSelected | TotalInvestedWeight | CashWeight
    """
    weights = pd.read_csv(weights_path, parse_dates=["Date"])
    weights = weights.sort_values(by=["Date", "Ticker"]).reset_index(drop=True)
    return weights


def build_target_weights_matrix(
    weights_raw: pd.DataFrame,
    asset_universe: list[str],
) -> pd.DataFrame:
    """
    Construit la matrice des poids cibles aux dates de décision.
    Les dates de weights_raw sont déjà les vendredis de décision.
    """
    target_weights = weights_raw.pivot(
        index="Date",
        columns="Ticker",
        values="Weight"
    )

    target_weights = target_weights.reindex(columns=asset_universe)
    target_weights = target_weights.fillna(0.0)
    target_weights = target_weights.sort_index()

    return target_weights


def build_effective_daily_weights(
    returns_index: pd.DatetimeIndex,
    target_weights: pd.DataFrame,
) -> pd.DataFrame:
    """
    Construit les poids effectivement détenus chaque jour.

    Convention retenue :
    - les poids du vendredi sont déjà propres car construits avec l'info de jeudi
    - on considère donc qu'ils s'appliquent dès le vendredi
    - entre deux dates de décision, on conserve les mêmes poids
    """
    effective_weights = target_weights.reindex(returns_index).ffill().fillna(0.0)
    return effective_weights


def compute_turnover(effective_weights: pd.DataFrame) -> pd.Series:
    """
    Calcule le turnover quotidien :
    somme des variations absolues de poids d'un jour à l'autre.
    """
    previous_weights = effective_weights.shift(1).fillna(0.0)
    turnover = (effective_weights - previous_weights).abs().sum(axis=1)
    return turnover


def run_backtest(
    returns: pd.DataFrame,
    effective_weights: pd.DataFrame,
    transaction_cost: float,
) -> pd.DataFrame:
    """
    Exécute le backtest quotidien.

    Sorties :
    - GrossReturn
    - Turnover
    - TransactionCost
    - NetReturn
    - CashWeight
    - EquityCurve
    """
    aligned_returns = returns.reindex(effective_weights.index).fillna(0.0)

    gross_return = (effective_weights * aligned_returns).sum(axis=1)

    turnover = compute_turnover(effective_weights)
    transaction_cost_paid = turnover * transaction_cost

    net_return = gross_return - transaction_cost_paid

    equity_curve = (1.0 + net_return).cumprod()

    cash_weight = 1.0 - effective_weights.sum(axis=1)

    history = pd.DataFrame(index=effective_weights.index)
    history["GrossReturn"] = gross_return
    history["Turnover"] = turnover
    history["TransactionCost"] = transaction_cost_paid
    history["NetReturn"] = net_return
    history["CashWeight"] = cash_weight
    history["EquityCurve"] = equity_curve

    return history


def build_portfolio_history(
    returns: pd.DataFrame,
    weights_raw: pd.DataFrame,
    config: dict,
) -> pd.DataFrame:
    """
    Pipeline complet du backtest :
    1. matrice des poids cibles
    2. projection en poids quotidiens
    3. calcul des performances
    """
    asset_universe = list(returns.columns)

    target_weights = build_target_weights_matrix(
        weights_raw=weights_raw,
        asset_universe=asset_universe,
    )

    effective_weights = build_effective_daily_weights(
        returns_index=returns.index,
        target_weights=target_weights,
    )

    transaction_cost = config["risk"]["transaction_cost"]

    history = run_backtest(
        returns=returns,
        effective_weights=effective_weights,
        transaction_cost=transaction_cost,
    )

    history = history.reset_index().rename(columns={"index": "Date"})

    return history


def save_dataframe(df: pd.DataFrame, path_str: str) -> None:
    path = Path(path_str)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def main() -> None:
    config = load_config(CONFIG_PATH)

    returns_path = config["paths"]["returns"]
    weights_path = config["paths"]["weights_raw"]
    portfolio_history_path = config["paths"]["portfolio_history"]

    print("Chargement des rendements...")
    returns = load_returns(returns_path)

    print("Chargement des poids bruts...")
    weights_raw = load_raw_weights(weights_path)

    print("Exécution du backtest...")
    portfolio_history = build_portfolio_history(
        returns=returns,
        weights_raw=weights_raw,
        config=config,
    )

    print("Sauvegarde de l'historique du portefeuille...")
    save_dataframe(portfolio_history, portfolio_history_path)

    print("Terminé.")
    print(f"Historique sauvegardé dans : {portfolio_history_path}")


if __name__ == "__main__":
    main()