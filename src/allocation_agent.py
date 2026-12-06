import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize

import pandas as pd


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    """
    Charge le fichier de configuration JSON.
    """
    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_signals(signals_path: str) -> pd.DataFrame:
    """
    Charge le fichier des signaux généré par signal_agent.py.
    """
    df = pd.read_csv(signals_path, parse_dates=["Date"])
    df = df.sort_values(by=["Date", "Ticker"]).reset_index(drop=True)
    return df

def markowitz_weights(returns_df, max_weight=0.5):
    """
    Calcule les poids optimaux via Markowitz (Sharpe max).
    """

    returns = returns_df.pct_change().dropna()

    mu = returns.mean().values
    cov = returns.cov().values

    n = len(mu)

    def neg_sharpe(weights):
        ret = np.dot(weights, mu)
        vol = np.sqrt(np.dot(weights.T, np.dot(cov, weights)))
        return -ret / vol if vol != 0 else 0

    # contraintes
    constraints = (
        {"type": "eq", "fun": lambda w: np.sum(w) - 1}
    )

    bounds = tuple((0, max_weight) for _ in range(n))

    # initialisation
    init = np.ones(n) / n

    result = minimize(
        neg_sharpe,
        init,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints
    )

    if result.success:
        return result.x
    else:
        return init

def allocate_one_date(
    date_signals: pd.DataFrame,
    top_n_assets: int,
    weighting_method: str,
    max_weight_per_asset: float,
    allow_cash: bool,
) -> pd.DataFrame:
    """
    Calcule les poids du portefeuille pour une seule date.

    Règle retenue ici :
    - on prend les actifs avec Selected = 1
    - on garde au maximum top_n_assets
    - en equal_weight :
        poids théorique = 1 / nombre d'actifs sélectionnés
    - on applique ensuite le plafond max_weight_per_asset
    - le reliquat reste en cash si allow_cash = True
    """
    df = date_signals.copy()

    required_columns = {"Date", "Ticker", "Score", "Selected"}
    missing_columns = required_columns - set(df.columns)
    if missing_columns:
        raise ValueError(f"Colonnes manquantes dans signals.csv : {missing_columns}")

    if weighting_method != "equal_weight":
        raise NotImplementedError(
            f"weighting_method='{weighting_method}' non implémentée pour l'instant."
        )

    # Initialisation
    df["Weight"] = 0.0

    # On ne garde que les actifs sélectionnés
    selected_df = df[df["Selected"] == 1].copy()

    # Sécurité : on re-classe par score décroissant
    selected_df = selected_df.sort_values(by="Score", ascending=False).head(top_n_assets)

    num_selected = len(selected_df)

    # Cas 1 : aucun actif sélectionné
    if num_selected == 0:
        total_invested_weight = 0.0
        cash_weight = 1.0 if allow_cash else 0.0

    # Cas 2 : au moins un actif sélectionné
    else:
        equal_weight = 1.0 / num_selected
        applied_weight = min(equal_weight, max_weight_per_asset)

        df.loc[df.index.isin(selected_df.index), "Weight"] = applied_weight

        total_invested_weight = applied_weight * num_selected
        cash_weight = 1.0 - total_invested_weight

        # Si le cash n'est pas autorisé mais qu'il reste du poids non investi,
        # on bloque explicitement.
        if (not allow_cash) and (cash_weight > 1e-12):
            raise ValueError(
                "La configuration ne permet pas de laisser du cash, "
                "mais les contraintes d'allocation empêchent d'investir 100 %."
            )

    df["NumSelected"] = num_selected
    df["TotalInvestedWeight"] = total_invested_weight
    df["CashWeight"] = cash_weight
        

    return df


def build_weights_dataset(signals: pd.DataFrame, config: dict) -> pd.DataFrame:
    """
    Construit le dataset complet des poids pour toutes les dates.
    """
    top_n_assets = config["strategy"]["top_n_assets"]
    weighting_method = config["strategy"]["weighting_method"]
    max_weight_per_asset = config["strategy"]["max_weight_per_asset"]
    allow_cash = config["strategy"]["allow_cash"]

    all_weights = []

    for date, group in signals.groupby("Date"):
        weights_for_date = allocate_one_date(
            date_signals=group,
            top_n_assets=top_n_assets,
            weighting_method=weighting_method,
            max_weight_per_asset=max_weight_per_asset,
            allow_cash=allow_cash,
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
    """
    Sauvegarde un DataFrame en CSV en créant les dossiers si nécessaire.
    """
    path = Path(path_str)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def main() -> None:
    """
    Point d'entrée principal du module allocation_agent.py
    """
    config = load_config(CONFIG_PATH)

    signals_path = config["paths"]["signals"]
    weights_path = config["paths"]["weights_raw"]

    print("Chargement des signaux...")
    signals = load_signals(signals_path)

    print("Calcul des poids...")
    weights = build_weights_dataset(signals, config)

    print("Sauvegarde des poids...")
    save_dataframe(weights, weights_path)

    print("Terminé.")
    print(f"Poids sauvegardés dans : {weights_path}")


if __name__ == "__main__":
    main()