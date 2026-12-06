import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STEPS = [
    ("Data Loader", "data_loader.py"),
    ("Feature Engineering", "feature_engineering.py"),
    ("Target Builder", "target_builder.py"),
    ("Random Forest", "model_rf.py"),
    ("Hybrid Signals", "signals.py"),
    ("Allocation Markowitz", "allocation_markowitz.py"),
    ("Backtest", "backtest_engine.py"),
    ("Metrics", "metrics.py"),
    ("Market Benchmark", "benchmark.py"),
    ("Momentum Benchmark", "momentum_benchmark.py"),
    ("Export VBA", "export_vba.py"),
]


def run_step(name, script, selected_date=""):
    print(f"\n===== {name} =====")
    cmd = [sys.executable, str(ROOT / "src" / script)]
    if script == "export_vba.py" and selected_date:
        cmd.append(selected_date)
    subprocess.run(cmd, cwd=ROOT, check=True)


def main():
    start = time.time()
    selected_date = sys.argv[1].strip() if len(sys.argv) > 1 else ""

    print("===== DÉMARRAGE DU PIPELINE =====")
    for name, script in STEPS:
        run_step(name, script, selected_date)

    print(f"\n===== TERMINÉ en {time.time() - start:.1f}s =====")


if __name__ == "__main__":
    main()
