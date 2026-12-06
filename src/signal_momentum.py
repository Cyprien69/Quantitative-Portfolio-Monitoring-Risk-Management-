import json
from pathlib import Path

import pandas as pd


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_features(features_path: str) -> pd.DataFrame:
    df = pd.read_csv(features_path)
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df = df.sort_values(by=["Date", "Ticker"]).reset_index(drop=True)
    return df


def get_rebalance_dates(features: pd.DataFrame, config: dict) -> pd.DatetimeIndex:
    frequency = config["strategy"]["rebalancing_frequency"]

    dates = pd.DatetimeIndex(sorted(features["Date"].dropna().unique()))

    if frequency == "weekly":
        return dates[dates.weekday == 4]

    elif frequency == "monthly":
        df = pd.DataFrame(index=dates)
        df["Month"] = df.index.to_period("M")
        decision_dates = df.groupby("Month").apply(lambda x: x.index.max())
        return pd.DatetimeIndex(decision_dates)

    else:
        raise ValueError(f"Fréquence non supportée : {frequency}")


def build_decision_features(features: pd.DataFrame, decision_dates: pd.DatetimeIndex) -> pd.DataFrame:
    all_decision_rows = []
    available_dates = pd.DatetimeIndex(sorted(features["Date"].dropna().unique()))

    for decision_date in decision_dates:
        previous_dates = available_dates[available_dates < decision_date]

        if len(previous_dates) == 0:
            continue

        info_date = previous_dates[-1]

        info_rows = features[features["Date"] == info_date].copy()
        info_rows["Date"] = decision_date

        all_decision_rows.append(info_rows)

    if not all_decision_rows:
        raise ValueError("Impossible de construire les features de décision.")

    decision_features = pd.concat(all_decision_rows, ignore_index=True)
    decision_features = decision_features.sort_values(by=["Date", "Ticker"]).reset_index(drop=True)

    return decision_features


def generate_momentum_signals(features: pd.DataFrame, config: dict) -> pd.DataFrame:
    top_n = config["strategy"]["top_n_assets"]

    all_signals = []

    for date, group in features.groupby("Date"):
        df = group.copy()

        required_cols = {"Return_20D", "Return_60D", "Return_120D"}
        missing_cols = required_cols - set(df.columns)

        if missing_cols:
            raise ValueError(f"Colonnes manquantes dans features.csv : {missing_cols}")

        df["Score"] = (
            0.10 * df["Return_20D"].fillna(0.0)
            + 0.75 * df["Return_60D"].fillna(0.0)
            + 0.15 * df["Return_120D"].fillna(0.0)
        )

        df["Eligible"] = (
            df["Return_20D"].notna()
            & df["Return_60D"].notna()
            & df["Return_120D"].notna()
            & (df["Score"] > 0)
        )

        eligible_df = df[df["Eligible"]].copy()

        if not eligible_df.empty:
            eligible_df = eligible_df.sort_values(by="Score", ascending=False)
            selected_df = eligible_df.head(top_n)
        else:
            selected_df = pd.DataFrame(columns=df.columns)

        df["Selected"] = 0

        if not selected_df.empty:
            df.loc[df.index.isin(selected_df.index), "Selected"] = 1

        all_signals.append(df)

    signals = pd.concat(all_signals, ignore_index=True)

    final_columns = [
        "Date",
        "Ticker",
        "Return_20D",
        "Return_60D",
        "Return_120D",
        "Score",
        "Eligible",
        "Selected",
    ]

    signals = signals[final_columns]
    signals = signals.sort_values(by=["Date", "Ticker"]).reset_index(drop=True)

    return signals


def save_dataframe(df: pd.DataFrame, path_str: str) -> None:
    path = Path(path_str)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def main() -> None:
    config = load_config(CONFIG_PATH)

    features_path = config["paths"]["features"]
    signals_path = config["paths"]["signals"]

    print("Chargement des features...")
    features = load_features(features_path)

    print("Recherche des dates de décision...")
    decision_dates = get_rebalance_dates(features, config)

    print("Construction des features de décision...")
    decision_features = build_decision_features(features, decision_dates)

    print("Génération des signaux momentum...")
    signals = generate_momentum_signals(decision_features, config)

    print("Sauvegarde...")
    save_dataframe(signals, signals_path)

    print("Terminé.")
    print(f"Signals momentum sauvegardés dans : {signals_path}")


if __name__ == "__main__":
    main()