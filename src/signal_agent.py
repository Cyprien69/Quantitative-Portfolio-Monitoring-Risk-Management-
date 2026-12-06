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


def get_friday_decision_dates(features: pd.DataFrame, config: dict) -> pd.DatetimeIndex:
    """
    Récupère les dates de décision hebdomadaires.
    Ici : uniquement les vendredis présents dans les données.
    """
    frequency = config["strategy"]["rebalancing_frequency"]
    rebalance_day = config["strategy"]["rebalance_day"]

    if frequency != "weekly":
        raise NotImplementedError(
            f"rebalancing_frequency='{frequency}' non implémentée pour l'instant."
        )

    weekday_map = {
        "Monday": 0,
        "Tuesday": 1,
        "Wednesday": 2,
        "Thursday": 3,
        "Friday": 4,
    }

    if rebalance_day not in weekday_map:
        raise ValueError(f"Jour de rebalance non reconnu : {rebalance_day}")

    target_weekday = weekday_map[rebalance_day]

    available_dates = pd.DatetimeIndex(sorted(features["Date"].unique()))
    decision_dates = available_dates[available_dates.weekday == target_weekday]

    if len(decision_dates) == 0:
        raise ValueError("Aucune date de décision trouvée dans les features.")

    return decision_dates


def build_decision_features(features: pd.DataFrame, decision_dates: pd.DatetimeIndex) -> pd.DataFrame:
    """
    Construit les features utilisées aux dates de décision.

    Pour chaque vendredi de décision :
    - on prend les features du dernier jour de bourse précédent
    - on leur attribue la date du vendredi

    Donc :
    vendredi de décision <- information observée jeudi
    """
    all_decision_rows = []

    available_dates = pd.DatetimeIndex(sorted(features["Date"].unique()))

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


def generate_signals(features: pd.DataFrame, config: dict) -> pd.DataFrame:
    """
    Génère les signaux d'investissement aux seules dates de décision.
    """
    threshold = config["signal"]["zscore_threshold"]
    top_n = config["strategy"]["top_n_assets"]

    all_signals = []

    for date, group in features.groupby("Date"):
        df = group.copy()

        # Actifs éligibles : z-score suffisamment négatif
        df["Eligible"] = (
            df["ZScore"].notna()
            & df["MA_50"].notna()
            & (df["ZScore"] < threshold)
            & (df["Price"] > df["MA_50"])
        )

        # Score positif pour les actifs survendus
        df["Score"] = 0.0
        df.loc[df["Eligible"], "Score"] = -df.loc[df["Eligible"], "ZScore"]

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

    signals = signals[[
        "Date",
        "Ticker",
        "ZScore",
        "Score",
        "Eligible",
        "Selected"
    ]]

    signals = signals.sort_values(by=["Date", "Ticker"]).reset_index(drop=True)

    return signals


def save_dataframe(df: pd.DataFrame, path_str: str) -> None:
    path = Path(path_str)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def main():
    config = load_config(CONFIG_PATH)

    features_path = config["paths"]["features"]
    signals_path = config["paths"]["signals"]

    print("Chargement des features...")
    features = load_features(features_path)

    print("Recherche des dates de décision...")
    decision_dates = get_friday_decision_dates(features, config)

    print("Construction des features de décision...")
    decision_features = build_decision_features(features, decision_dates)

    print("Génération des signaux...")
    signals = generate_signals(decision_features, config)

    print("Sauvegarde...")
    save_dataframe(signals, signals_path)

    print("Terminé.")
    print(f"Signals sauvegardés dans : {signals_path}")


if __name__ == "__main__":
    main()