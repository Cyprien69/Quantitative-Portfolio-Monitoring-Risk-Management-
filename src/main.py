import json
import subprocess
import sys
import time
from pathlib import Path


CONFIG_PATH = Path("config/config.json")


def load_config(config_path: Path) -> dict:
    """
    Charge le fichier de configuration JSON.
    """
    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)


def run_step(step_name: str, script_path: str) -> None:
    """
    Lance un script Python et vérifie son exécution.

    Parameters
    ----------
    step_name : str
        Nom lisible de l'étape.
    script_path : str
        Chemin du script Python à exécuter.
    """
    print(f"\n===== {step_name} =====")
    print(f"Lancement de {script_path}...")

    start_time = time.time()

    result = subprocess.run(
        [sys.executable, script_path],
        capture_output=True,
        text=True
    )

    end_time = time.time()
    elapsed = end_time - start_time

    if result.returncode != 0:
        print(f"Échec de l'étape : {step_name}")
        print("Sortie standard :")
        print(result.stdout)
        print("Sortie erreur :")
        print(result.stderr)
        raise RuntimeError(f"L'étape '{step_name}' a échoué.")

    print(result.stdout)
    print(f"Étape terminée avec succès en {elapsed:.2f} secondes.")


def main() -> None:
    """
    Orchestrateur principal du mini hedge fund IA.
    """
    print("Chargement de la configuration...")
    _ = load_config(CONFIG_PATH)

    pipeline_steps = [
        ("Data Loader", "src/data_loader.py"),
        ("Feature Engineering", "src/feature_engineering.py"),
        ##("Signal Agent", "src/signal_agent.py"),
        ("Signal Momentum", "src/signal_momentum.py"),
        ("Allocation Agent", "src/allocation_markowitz.py"),
        ("Risk Agent", "src/risk_agent.py"),
        ("Backtest Engine", "src/backtest_engine.py"),
        ("Metrics", "src/metrics.py"),
        ("Reporting Agent", "src/reporting_agent.py"),
        ("Export Dashboard", "src/export_dashboard.py"),
        ("Benchmark", "src/benchmark.py"),
    ]

    print("\n===== DÉMARRAGE DU PIPELINE =====")

    total_start = time.time()

    for step_name, script_path in pipeline_steps:
        run_step(step_name, script_path)

    total_end = time.time()
    total_elapsed = total_end - total_start

    print("\n===== PIPELINE TERMINÉ =====")
    print(f"Temps total d'exécution : {total_elapsed:.2f} secondes.")
    print("Tous les modules ont été exécutés avec succès.")


if __name__ == "__main__":
    main()