import json
from pathlib import Path

import pandas as pd


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_portfolio_history(portfolio_history_path: str) -> pd.DataFrame:
    df = pd.read_csv(portfolio_history_path, parse_dates=["Date"])
    df = df.sort_values(by="Date").reset_index(drop=True)
    return df


def load_metrics(metrics_path: str) -> dict:
    with open(metrics_path, "r", encoding="utf-8") as file:
        return json.load(file)


def compute_drawdown_series(history: pd.DataFrame) -> pd.Series:
    running_peak = history["EquityCurve"].cummax()
    drawdown = history["EquityCurve"] / running_peak - 1.0
    return drawdown


def ensure_directory(path_str: str) -> Path:
    path = Path(path_str)
    path.mkdir(parents=True, exist_ok=True)
    return path


def build_metrics_dashboard(metrics: dict) -> pd.DataFrame:
    rows = [{"Metric": key, "Value": value} for key, value in metrics.items()]
    return pd.DataFrame(rows)


def build_equity_dashboard(history: pd.DataFrame) -> pd.DataFrame:
    df = history[["Date", "EquityCurve"]].copy()
    df = df.rename(columns={"EquityCurve": "Value"})
    return df


def build_drawdown_dashboard(history: pd.DataFrame) -> pd.DataFrame:
    df = history[["Date"]].copy()
    df["Drawdown"] = compute_drawdown_series(history)
    return df


def build_turnover_dashboard(history: pd.DataFrame) -> pd.DataFrame:
    return history[["Date", "Turnover", "TransactionCost"]].copy()


def build_cash_dashboard(history: pd.DataFrame) -> pd.DataFrame:
    return history[["Date", "CashWeight"]].copy()


def save_dataframe(df: pd.DataFrame, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)


def main() -> None:
    config = load_config(CONFIG_PATH)

    portfolio_history_path = config["paths"]["portfolio_history"]
    metrics_path = config["paths"]["performance_metrics"]
    dashboard_dir = Path("outputs/dashboard")

    print("Chargement de l'historique du portefeuille...")
    history = load_portfolio_history(portfolio_history_path)

    print("Chargement des métriques...")
    metrics = load_metrics(metrics_path)

    print("Création du dossier dashboard...")
    ensure_directory(str(dashboard_dir))

    print("Préparation des exports dashboard...")
    metrics_df = build_metrics_dashboard(metrics)
    equity_df = build_equity_dashboard(history)
    drawdown_df = build_drawdown_dashboard(history)
    turnover_df = build_turnover_dashboard(history)
    cash_df = build_cash_dashboard(history)

    print("Sauvegarde des fichiers dashboard...")
    save_dataframe(metrics_df, dashboard_dir / "metrics_dashboard.csv")
    save_dataframe(equity_df, dashboard_dir / "equity_dashboard.csv")
    save_dataframe(drawdown_df, dashboard_dir / "drawdown_dashboard.csv")
    save_dataframe(turnover_df, dashboard_dir / "turnover_dashboard.csv")
    save_dataframe(cash_df, dashboard_dir / "cash_dashboard.csv")

    print("Terminé.")
    print(f"Fichiers dashboard sauvegardés dans : {dashboard_dir}")


if __name__ == "__main__":
    main()