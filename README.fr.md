# Mini Hedge Fund IA - Supervision quantitative de portefeuille (Python + Excel VBA)

[English](README.md) | **Français**

> Projet **ESME 2026** : pipeline Python d'allocation de portefeuille piloté depuis un classeur Excel / VBA (actualisation, dashboard, alertes de risque, export PDF, journal et planificateur).

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Excel VBA](https://img.shields.io/badge/Excel-VBA-217346?logo=microsoftexcel&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-Random%20Forest-F7931E?logo=scikitlearn&logoColor=white)
![SciPy](https://img.shields.io/badge/SciPy-Markowitz-8CAAE6?logo=scipy&logoColor=white)

**Essayer le dashboard en ligne :** [![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/Cyprien69/Quantitative-Portfolio-Monitoring-Risk-Management-?quickstart=1)

---

## Objectif
Construire un outil de supervision d'un portefeuille d'ETF : Python calcule les signaux, l'allocation et le backtest, Excel / VBA sert d'interface pour lancer les calculs, suivre les indicateurs de risque et produire le reporting.

```
Données → Features → Random Forest → Signaux hybrides → Markowitz → Backtest → Export VBA → Dashboard Excel
```

## Interface Excel / VBA
Le classeur `projet_vba.xlsm` (code source dans `code_vba.bas`) contient :

- **FullRefresh** : lance `src/main.py`, importe les CSV de `outputs/vba/` et reconstruit le dashboard
- **Choix de la date d'analyse** : liste déroulante pour revoir le portefeuille à une date passée
- **Dashboard** : indicateurs clés, courbes stratégie / benchmark / momentum, allocation (camembert et barres), signaux BUY / HOLD / SELL colorés
- **Alertes de risque** : drawdown, VaR, CVaR, volatilité et Sharpe comparés à des seuils
- **Export PDF** du dashboard
- **Journal** (onglet LOGS) et **planificateur** d'actualisation automatique toutes les 30 minutes

Le classeur doit rester à la racine du projet, à côté du dossier `src/`. Activer les macros à l'ouverture.

## Résultats du backtest (2013 – 2026)

| Indicateur | Stratégie hybride | Momentum pur | S&P 500 |
|---|---|---|---|
| Valeur finale (base 1) | × 3,55 | × 3,07 | × 6,32 |
| Rendement annualisé | **10,0 %** | 8,8 % | 14,8 % |
| Volatilité annualisée | **11,6 %** | 12,9 % | 16,9 % |
| Ratio de Sharpe | **0,86** | 0,68 | 0,88 |
| Max drawdown | **−19,6 %** | −22,7 % | −33,7 % |

Chiffres arrêtés à juin 2026. Le dashboard peut mettre les données à jour jusqu'à aujourd'hui (bouton dans la barre latérale) : les chiffres évoluent donc légèrement avec le temps.

La stratégie rend moins que le S&P 500 mais avec une volatilité bien plus faible et un drawdown divisé par presque 2. La Random Forest est réentraînée chaque année uniquement sur le passé (walk-forward) : toutes les prédictions utilisées dans le backtest sont hors échantillon. Les années 2010 – 2012 servent seulement à l'entraînement initial.

![Dashboard](docs/dashboard.png)

## Stratégie
- **Univers** : 13 ETF (SPY, QQQ, secteurs US XLK, SOXX, XLY, XLV, XLI, XLF, XLE, XLP, XLU, obligations TLT, or GLD) + VIX comme indicateur de contexte.
- **Momentum** : `0,10 × R20 + 0,75 × R60 + 0,15 × R120`, ajusté par la volatilité.
- **Random Forest** (200 arbres, profondeur 6) : probabilité de hausse / neutre / baisse à 20 jours. Précision hors échantillon : 37 % sur 3 classes.
- **Signal hybride** : `0,65 × momentum + 0,35 × RF` → BUY / HOLD / SELL / NO_POSITION, signaux hebdomadaires.
- **Allocation** : Markowitz (max Sharpe sur 252 jours), 5 actifs max, 20 % max par actif, 5 % de cash minimum, rééquilibrage mensuel.
- **Risque** : budget investi réduit si le VIX dépasse 25 puis 30, stop-loss à −10 %, 0,1 % de frais par transaction.

## Limites

- **Paramètres calibrés sur la période de backtest** (poids momentum / RF, seuils) : risque de surapprentissage.
- **Comparaison hybride / momentum pur** : le momentum pur n'utilise ni Markowitz, ni filtre VIX, ni stop-loss. L'écart ne vient donc pas uniquement de la Random Forest.
- **Sharpe sans taux sans risque** : hypothèse retenue volontairement.
- **Exécution simplifiée** : pas de slippage ni de fiscalité, ETF en dollars sans prise en compte du change.
- **Données Yahoo Finance** (via yfinance) : gratuites mais non auditées.

## Lancer le projet

```bash
git clone https://github.com/Cyprien69/Quantitative-Portfolio-Monitoring-Risk-Management-.git
cd Quantitative-Portfolio-Monitoring-Risk-Management-
pip install -r requirements.txt
python src/main.py          # pipeline complet + export pour Excel
```

Puis ouvrir `projet_vba.xlsm` et cliquer sur **FullRefresh**, ou lancer le dashboard web :

```bash
streamlit run app.py
```

## Structure

| Fichier | Rôle |
|---|---|
| `projet_vba.xlsm` | Interface Excel / VBA |
| `code_vba.bas` | Code VBA du classeur (lisible sans Excel) |
| `src/main.py` | Orchestrateur du pipeline |
| `src/data_loader.py` | Téléchargement des prix (yfinance) |
| `src/feature_engineering.py` | Indicateurs techniques (RSI, MACD, ADX, volatilité…) |
| `src/target_builder.py` | Cibles ML (hausse / neutre / baisse à 20 jours) |
| `src/model_rf.py` | Random Forest en walk-forward |
| `src/signals.py` | Score hybride et signaux |
| `src/allocation_markowitz.py` | Optimisation des poids et filtre VIX |
| `src/backtest_engine.py` | Backtest avec stop-loss et frais |
| `src/metrics.py` | Rendement, volatilité, Sharpe, drawdown, VaR / CVaR |
| `src/benchmark.py`, `src/momentum_benchmark.py` | Benchmarks S&P 500 et momentum pur |
| `src/export_vba.py` | Prépare les CSV lus par Excel (`outputs/vba/`) |
| `app.py` | Dashboard web Streamlit |
| `config/config.json` | Univers et paramètres |
