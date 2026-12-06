#  Mini Hedge Fund IA - Pipeline Python piloté depuis Excel / VBA

> Projet **ESME 2026** : architecture multi-agents de gestion de portefeuille, avec un tableau de bord Excel / VBA pour lancer le pipeline et visualiser les résultats.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Excel VBA](https://img.shields.io/badge/Excel-VBA-217346?logo=microsoftexcel&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![SciPy](https://img.shields.io/badge/SciPy-Markowitz-8CAAE6?logo=scipy&logoColor=white)


** Essayer le dashboard en ligne :** [![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/Cyprien69/Quantitative-Portfolio-Monitoring-Risk-Management-?quickstart=1)

---

##  Dashboard interactif

[![Ouvrir le dashboard dans GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/Cyprien69/Quantitative-Portfolio-Monitoring-Risk-Management-?quickstart=1)

 Cliquer sur le bouton : GitHub ouvre un environnement en ligne et **lance le dashboard automatiquement** (environ 1 à 2 minutes au premier démarrage, compte GitHub requis).

![Aperçu du dashboard](docs/demo.gif)

5 onglets : **Performance** (vs S&P 500), **Allocation**, **Signaux**, **Risque** (VaR / CVaR, alertes) et **Comment ça marche**. Les résultats du dernier backtest sont inclus : aucun calcul n'est nécessaire.

En local :
```bash
pip install -r requirements.txt
streamlit run app.py
```

##  Objectif
Construire une chaîne d'« agents » spécialisés qui, chacun à leur tour, récupèrent les données de marché, génèrent des signaux, allouent le portefeuille, contrôlent le risque, backtestent, produisent un reporting et alimentent un **dashboard Excel / VBA**.

```
Data → Features → Signals → Allocation → Risk → Backtest → Metrics → Reporting → Dashboard Excel
```

##  Résultats du backtest (2010 – 2025)

| Indicateur | Valeur |
|---|---|
| Rendement cumulé | **+352 %** |
| Rendement annualisé | **10,6 %** |
| Volatilité annualisée | **12,6 %** |
| Ratio de Sharpe | **0,84** |
| Max drawdown | **−24,8 %** |
| Rééquilibrages | 170 |

![Stratégie vs SPY](reports/charts/benchmark.png)

La stratégie suit le S&P 500 avec **une volatilité nettement plus faible** et des drawdowns plus contenus (2020, 2022), au prix d'un rendement total inférieur sur la longue phase haussière 2023–2024.

>  Résultats de backtest sur données historiques : ils ne préjugent pas des performances futures.

##  Stratégie
- **Univers** : 10 ETF multi-actifs (SPY, QQQ, IWM, EFA, EEM, VNQ, IEF, TLT, GLD, DBC).
- **Signal** : momentum ajusté par la volatilité (fenêtres 20 / 60 j) avec filtre de tendance (prix > MM50 et MM20 > MM50).
- **Sélection** : top 5 actifs, avec une marge de tolérance pour limiter la rotation.
- **Allocation** : Markowitz (maximisation du Sharpe sur 252 j), 40 % max par actif, cash autorisé.
- **Risque** : coûts de transaction de 0,1 %, alertes de risque, rééquilibrage mensuel.

## Limites

- **Univers réduit** : 10 ETF cotés en dollars. Le risque de change n'est pas pris en compte pour un investisseur en euros.
- **Exécution simplifiée** : la décision utilise les données de la veille et s'exécute au cours de clôture, avec 0,1 % de frais par transaction. Pas de slippage ni de fiscalité.
- **Sharpe sans taux sans risque** : hypothèse retenue volontairement pour simplifier la comparaison avec le S&P 500.
- **Données Yahoo Finance** (via yfinance) : gratuites mais non auditées.

##  Les agents

| Agent | Fichier | Rôle |
|---|---|---|
| Orchestrateur | `src/main.py` | Enchaîne toutes les étapes |
| Data | `src/data_loader.py` | Téléchargement des prix (yfinance) |
| Features | `src/feature_engineering.py` | Momentum, volatilité, moyennes mobiles |
| Signal | `src/signal_momentum.py` | Scores et sélection des actifs |
| Allocation | `src/allocation_markowitz.py` | Calcul des poids |
| Risk | `src/risk_agent.py` | Contrôles et alertes de risque |
| Backtest | `src/backtest_engine.py` | Simulation du portefeuille |
| Metrics | `src/metrics.py` | Performance et risque |
| Reporting | `src/reporting_agent.py` | Graphiques |
| Dashboard | `src/export_dashboard.py` · `app.py` | Export des CSV pour Excel / VBA · dashboard web Streamlit |
| Benchmark | `src/benchmark.py` | Comparaison avec SPY |

##  Interface Excel / VBA
Le classeur `vba/orchestrator.xlsm` lance le pipeline Python et importe les CSV de `outputs/dashboard/` pour afficher les indicateurs et les graphiques.

##  Lancer le projet

```bash
git clone https://github.com/Cyprien69/Quantitative-Portfolio-Monitoring-Risk-Management-.git
cd Quantitative-Portfolio-Monitoring-Risk-Management-
python -m venv venv && venv\Scripts\activate      # Windows
pip install -r requirements.txt
python src/main.py
```

Puis ouvrir `vba/orchestrator.xlsm` (activer les macros), ou lancer le dashboard web : `streamlit run app.py`.

##  Graphiques générés

| Courbe de capital | Drawdown |
|---|---|
| ![](reports/charts/equity_curve.png) | ![](reports/charts/drawdown.png) |
| **Turnover** | **Poids du cash** |
| ![](reports/charts/turnover.png) | ![](reports/charts/cash_weight.png) |
