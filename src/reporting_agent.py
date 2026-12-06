import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_portfolio_history(portfolio_history_path: str) -> pd.DataFrame:
    """
    Charge l'historique du portefeuille.
    """
    df = pd.read_csv(portfolio_history_path, parse_dates=["Date"])
    df = df.sort_values(by="Date").reset_index(drop=True)
    return df


def load_metrics(metrics_path: str) -> dict:
    """
    Charge les métriques du backtest.
    """
    with open(metrics_path, "r", encoding="utf-8") as file:
        return json.load(file)


def compute_drawdown_series(history: pd.DataFrame) -> pd.Series:
    """
    Recalcule la série de drawdown à partir de l'equity curve.
    """
    running_peak = history["EquityCurve"].cummax()
    drawdown = history["EquityCurve"] / running_peak - 1.0
    return drawdown


def ensure_directory(path_str: str) -> Path:
    """
    Crée le dossier s'il n'existe pas.
    """
    path = Path(path_str)
    path.mkdir(parents=True, exist_ok=True)
    return path


def plot_equity_curve(history: pd.DataFrame, output_path: Path) -> None:
    plt.figure(figsize=(12, 6))
    plt.plot(history["Date"], history["EquityCurve"])
    plt.title("Equity Curve")
    plt.xlabel("Date")
    plt.ylabel("Portfolio Value")
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(output_path)
    plt.close()


def plot_drawdown(history: pd.DataFrame, output_path: Path) -> None:
    drawdown = compute_drawdown_series(history)

    plt.figure(figsize=(12, 6))
    plt.plot(history["Date"], drawdown)
    plt.title("Drawdown")
    plt.xlabel("Date")
    plt.ylabel("Drawdown")
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(output_path)
    plt.close()


def plot_turnover(history: pd.DataFrame, output_path: Path) -> None:
    plt.figure(figsize=(12, 6))
    plt.plot(history["Date"], history["Turnover"])
    plt.title("Turnover")
    plt.xlabel("Date")
    plt.ylabel("Turnover")
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(output_path)
    plt.close()


def plot_cash_weight(history: pd.DataFrame, output_path: Path) -> None:
    plt.figure(figsize=(12, 6))
    plt.plot(history["Date"], history["CashWeight"])
    plt.title("Cash Weight")
    plt.xlabel("Date")
    plt.ylabel("Cash Weight")
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(output_path)
    plt.close()


def build_summary_dataframe(metrics: dict) -> pd.DataFrame:
    """
    Transforme le dictionnaire de métriques en tableau simple.
    """
    rows = [{"Metric": key, "Value": value} for key, value in metrics.items()]
    return pd.DataFrame(rows)


def save_summary_dataframe(summary_df: pd.DataFrame, output_path: str) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(path, index=False)


def main() -> None:
    config = load_config(CONFIG_PATH)

    portfolio_history_path = config["paths"]["portfolio_history"]
    performance_metrics_path = config["paths"]["performance_metrics"]
    charts_dir = config["paths"]["charts_dir"]
    dashboard_data_path = config["paths"]["dashboard_data"]

    print("Chargement de l'historique du portefeuille...")
    history = load_portfolio_history(portfolio_history_path)

    print("Chargement des métriques...")
    metrics = load_metrics(performance_metrics_path)

    print("Création du dossier de graphiques...")
    charts_path = ensure_directory(charts_dir)

    print("Génération du graphique Equity Curve...")
    plot_equity_curve(history, charts_path / "equity_curve.png")

    print("Génération du graphique Drawdown...")
    plot_drawdown(history, charts_path / "drawdown.png")

    print("Génération du graphique Turnover...")
    plot_turnover(history, charts_path / "turnover.png")

    print("Génération du graphique Cash Weight...")
    plot_cash_weight(history, charts_path / "cash_weight.png")

    print("Création du résumé des métriques...")
    summary_df = build_summary_dataframe(metrics)
    save_summary_dataframe(summary_df, dashboard_data_path)

    print("Terminé.")
    print(f"Graphiques sauvegardés dans : {charts_path}")
    print(f"Résumé dashboard sauvegardé dans : {dashboard_data_path}")


if __name__ == "__main__":
    main()