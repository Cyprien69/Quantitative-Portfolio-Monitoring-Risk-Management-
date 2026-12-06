import json
from pathlib import Path

import numpy as np
import pandas as pd


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_weights(weights_path: str) -> pd.DataFrame:
    """
    Charge les poids générés par allocation_markowitz.py.
    """
    df = pd.read_csv(weights_path, parse_dates=["Date"])
    df = df.sort_values(by=["Date", "Ticker"]).reset_index(drop=True)
    return df


def load_returns(returns_path: str) -> pd.DataFrame:
    """
    Charge les rendements journaliers.
    Index = dates
    Colonnes = tickers
    """
    df = pd.read_csv(returns_path, index_col=0, parse_dates=True)
    df = df.sort_index()
    return df


def build_weights_matrix(weights: pd.DataFrame, asset_universe: list[str]) -> pd.DataFrame:
    """
    Transforme le format long des poids en matrice large :
    index = Date
    colonnes = Ticker
    valeurs = Weight
    """
    matrix = weights.pivot(index="Date", columns="Ticker", values="Weight")
    matrix = matrix.reindex(columns=asset_universe)
    matrix = matrix.fillna(0.0)
    matrix = matrix.sort_index()
    return matrix


def compute_historical_var(returns_series: pd.Series, confidence_level: float = 0.95) -> float:
    """
    VaR historique simple.
    Retourne une valeur positive représentant une perte potentielle.
    """
    clean = returns_series.dropna()

    if clean.empty:
        return np.nan

    alpha = 1.0 - confidence_level
    percentile_value = np.quantile(clean, alpha)

    return float(max(0.0, -percentile_value))


def compute_historical_cvar(returns_series: pd.Series, confidence_level: float = 0.95) -> float:
    """
    CVaR historique simple.
    Moyenne des pertes au-delà du seuil de VaR.
    """
    clean = returns_series.dropna()

    if clean.empty:
        return np.nan

    alpha = 1.0 - confidence_level
    var_threshold = np.quantile(clean, alpha)

    tail_losses = clean[clean <= var_threshold]

    if tail_losses.empty:
        return np.nan

    return float(max(0.0, -tail_losses.mean()))


def compute_rolling_var_cvar_for_decision_date(
    decision_date: pd.Timestamp,
    current_weights: pd.Series,
    returns: pd.DataFrame,
    window_days: int = 252,
    confidence_level: float = 0.95,
) -> tuple[float, float, int]:
    """
    Calcule la VaR et la CVaR du portefeuille de la date de décision,
    à partir des rendements historiques disponibles AVANT cette date.

    Logique :
    - on prend les poids du vendredi courant
    - on regarde les rendements journaliers passés avant ce vendredi
    - on garde une fenêtre glissante de 'window_days'
    - on applique les poids actuels à cette fenêtre historique
    """
    historical_returns = returns[returns.index < decision_date].copy()

    if historical_returns.empty:
        return np.nan, np.nan, 0

    historical_returns = historical_returns.tail(window_days)

    if historical_returns.empty:
        return np.nan, np.nan, 0

    aligned_returns = historical_returns.reindex(columns=current_weights.index).fillna(0.0)

    portfolio_returns = (aligned_returns * current_weights).sum(axis=1)

    var_95 = compute_historical_var(portfolio_returns, confidence_level=confidence_level)
    cvar_95 = compute_historical_cvar(portfolio_returns, confidence_level=confidence_level)

    return var_95, cvar_95, len(portfolio_returns)


def check_portfolio_constraints(weights: pd.DataFrame, config: dict) -> pd.DataFrame:
    """
    Vérifie les contraintes portefeuille pour chaque date.
    """
    max_weight_per_asset = config["strategy"]["max_weight_per_asset"]
    top_n_assets = config["strategy"]["top_n_assets"]

    checks = []

    for date, group in weights.groupby("Date"):
        max_observed_weight = float(group["Weight"].max())
        total_invested_weight = float(group["Weight"].sum())
        cash_weight = float(group["CashWeight"].iloc[0])
        num_selected = int(group["Selected"].sum())

        max_weight_ok = max_observed_weight <= max_weight_per_asset + 1e-12
        invested_plus_cash_ok = abs((total_invested_weight + cash_weight) - 1.0) < 1e-9
        num_selected_ok = num_selected <= top_n_assets

        checks.append({
            "Date": date,
            "MaxObservedWeight": max_observed_weight,
            "MaxWeightLimit": max_weight_per_asset,
            "MaxWeightOK": max_weight_ok,
            "TotalInvestedWeight": total_invested_weight,
            "CashWeight": cash_weight,
            "InvestedPlusCashOK": invested_plus_cash_ok,
            "NumSelected": num_selected,
            "TopNLimit": top_n_assets,
            "NumSelectedOK": num_selected_ok,
        })

    checks_df = pd.DataFrame(checks).sort_values("Date").reset_index(drop=True)
    return checks_df


def build_risk_report(
    weights: pd.DataFrame,
    returns: pd.DataFrame,
    config: dict,
    window_days: int = 252,
    confidence_level: float = 0.95,
) -> pd.DataFrame:
    """
    Construit un rapport de risque par date de décision.

    Pour chaque date de décision :
    - contrôle des contraintes
    - VaR rolling
    - CVaR rolling
    """
    asset_universe = sorted(weights["Ticker"].unique())
    weights_matrix = build_weights_matrix(weights, asset_universe)

    constraints_df = check_portfolio_constraints(weights, config)

    var_values = []
    cvar_values = []
    sample_sizes = []

    for decision_date in constraints_df["Date"]:
        current_weights = weights_matrix.loc[decision_date].copy()

        var_95, cvar_95, sample_size = compute_rolling_var_cvar_for_decision_date(
            decision_date=decision_date,
            current_weights=current_weights,
            returns=returns,
            window_days=window_days,
            confidence_level=confidence_level,
        )

        var_values.append(var_95)
        cvar_values.append(cvar_95)
        sample_sizes.append(sample_size)

    constraints_df["RiskWindowDays"] = window_days
    constraints_df["RiskSampleSize"] = sample_sizes
    constraints_df["VaR_95"] = var_values
    constraints_df["CVaR_95"] = cvar_values

    return constraints_df


def build_risk_alerts(risk_report: pd.DataFrame) -> pd.DataFrame:
    """
    Génère un tableau d'alertes simple.
    """
    alerts = []

    for _, row in risk_report.iterrows():
        date = row["Date"]

        if not bool(row["MaxWeightOK"]):
            alerts.append({
                "Date": date,
                "AlertType": "MAX_WEIGHT_BREACH",
                "Message": f"Poids max observé {row['MaxObservedWeight']:.4f} > limite {row['MaxWeightLimit']:.4f}"
            })

        if not bool(row["InvestedPlusCashOK"]):
            alerts.append({
                "Date": date,
                "AlertType": "WEIGHT_SUM_ERROR",
                "Message": "La somme poids investis + cash n'est pas égale à 1"
            })

        if not bool(row["NumSelectedOK"]):
            alerts.append({
                "Date": date,
                "AlertType": "TOO_MANY_POSITIONS",
                "Message": f"Nombre de positions {row['NumSelected']} > limite {row['TopNLimit']}"
            })

        if int(row["NumSelected"]) == 0:
            alerts.append({
                "Date": date,
                "AlertType": "NO_POSITION",
                "Message": "Aucune position sélectionnée, portefeuille 100% cash"
            })

        # On met HIGH_CASH seulement si ce n'est pas déjà un portefeuille 100% cash
        if int(row["NumSelected"]) > 0 and float(row["CashWeight"]) > 0.8:
            alerts.append({
                "Date": date,
                "AlertType": "HIGH_CASH",
                "Message": f"Cash très élevé : {row['CashWeight']:.2%}"
            })

        if pd.notna(row["VaR_95"]) and float(row["VaR_95"]) > 0.03:
            alerts.append({
                "Date": date,
                "AlertType": "HIGH_VAR",
                "Message": f"VaR 95% élevée : {row['VaR_95']:.2%}"
            })

        if pd.notna(row["CVaR_95"]) and float(row["CVaR_95"]) > 0.05:
            alerts.append({
                "Date": date,
                "AlertType": "HIGH_CVAR",
                "Message": f"CVaR 95% élevée : {row['CVaR_95']:.2%}"
            })

        if int(row["RiskSampleSize"]) < 60:
            alerts.append({
                "Date": date,
                "AlertType": "LOW_RISK_HISTORY",
                "Message": f"Historique insuffisant pour le risque : {int(row['RiskSampleSize'])} observations"
            })

    if not alerts:
        return pd.DataFrame(columns=["Date", "AlertType", "Message"])

    alerts_df = pd.DataFrame(alerts).sort_values(["Date", "AlertType"]).reset_index(drop=True)
    return alerts_df


def save_dataframe(df: pd.DataFrame, path_str: str) -> None:
    path = Path(path_str)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def main() -> None:
    config = load_config(CONFIG_PATH)

    weights_path = config["paths"]["weights_raw"]
    returns_path = config["paths"]["returns"]

    risk_report_path = "outputs/risk/risk_report.csv"
    risk_alerts_path = "outputs/risk/risk_alerts.csv"

    # Paramètre local simple pour la V2 rolling
    risk_window_days = 252
    confidence_level = 0.95

    print("Chargement des poids...")
    weights = load_weights(weights_path)

    print("Chargement des rendements...")
    returns = load_returns(returns_path)

    print("Construction du rapport de risque rolling...")
    risk_report = build_risk_report(
        weights=weights,
        returns=returns,
        config=config,
        window_days=risk_window_days,
        confidence_level=confidence_level,
    )

    print("Construction des alertes...")
    risk_alerts = build_risk_alerts(risk_report)

    print("Sauvegarde du rapport de risque...")
    save_dataframe(risk_report, risk_report_path)

    print("Sauvegarde des alertes...")
    save_dataframe(risk_alerts, risk_alerts_path)

    print("Terminé.")
    print(f"Risk report sauvegardé dans : {risk_report_path}")
    print(f"Risk alerts sauvegardées dans : {risk_alerts_path}")


if __name__ == "__main__":
    main()