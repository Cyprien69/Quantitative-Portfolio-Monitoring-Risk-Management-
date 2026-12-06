"""Dashboard Streamlit du Mini Hedge Fund IA.

Lancement :  streamlit run app.py
Lit les résultats produits par le pipeline (src/main.py) dans outputs/ et data/.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
ACCENT = "#2563eb"
GREY = "#94a3b8"

st.set_page_config(page_title="Mini Hedge Fund IA", page_icon="🏦", layout="wide")


# ---------------------------------------------------------------- données
@st.cache_data
def load():
    cfg = json.loads((ROOT / "config/config.json").read_text(encoding="utf-8"))
    hist = pd.read_csv(ROOT / "outputs/backtest/portfolio_history.csv", parse_dates=["Date"])
    weights = pd.read_csv(ROOT / "outputs/weights/weights_raw.csv", parse_dates=["Date"])
    signals = pd.read_csv(ROOT / "outputs/signals/signals.csv", parse_dates=["Date"])
    risk = pd.read_csv(ROOT / "outputs/risk/risk_report.csv", parse_dates=["Date"])
    alerts = pd.read_csv(ROOT / "outputs/risk/risk_alerts.csv", parse_dates=["Date"])
    prices = pd.read_csv(ROOT / "data/processed/prices.csv", index_col=0, parse_dates=True).sort_index()
    return cfg, hist, weights, signals, risk, alerts, prices


def metrics(equity: pd.Series) -> dict:
    equity = equity.dropna()
    r = equity.pct_change().dropna()
    years = len(r) / 252
    ann = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1 if years > 0 else 0.0
    vol = r.std() * np.sqrt(252)
    dd = equity / equity.cummax() - 1
    return {
        "Rendement total": equity.iloc[-1] / equity.iloc[0] - 1,
        "Rendement annualisé": ann,
        "Volatilité": vol,
        "Sharpe": ann / vol if vol else 0.0,
        "Max drawdown": dd.min(),
    }


cfg, hist, weights, signals, risk, alerts, prices = load()
names = {a["ticker"]: a["name"] for a in cfg["universe"]["assets"]}
COLORS = dict(zip(sorted(names), px.colors.qualitative.T10)) | {"Cash": "#cbd5e1"}

# ---------------------------------------------------------------- barre latérale
st.sidebar.title("🏦 Mini Hedge Fund IA")
st.sidebar.caption("Projet ESME 2026 · pipeline Python piloté depuis Excel / VBA")
d0, d1 = hist["Date"].min().date(), hist["Date"].max().date()
start, end = st.sidebar.slider("Période analysée", min_value=d0, max_value=d1, value=(d0, d1), format="YYYY")
st.sidebar.markdown("---")
st.sidebar.markdown(
    f"**Stratégie** : momentum ajusté du risque\n\n"
    f"**Sélection** : top {cfg['strategy']['top_n_assets']} ETF\n\n"
    f"**Pondération** : Markowitz (max {cfg['strategy']['max_weight_per_asset']:.0%} / actif)\n\n"
    f"**Rééquilibrage** : mensuel\n\n"
    f"**Frais** : {cfg['risk']['transaction_cost']:.1%} par transaction"
)

mask = (hist["Date"].dt.date >= start) & (hist["Date"].dt.date <= end)
h = hist.loc[mask].set_index("Date")
strat = h["EquityCurve"] / h["EquityCurve"].iloc[0]
px_view = prices.reindex(h.index).ffill()
spy = px_view["SPY"] / px_view["SPY"].iloc[0]
ew = (1 + px_view.pct_change().fillna(0).mean(axis=1)).cumprod()

m_s, m_spy, m_ew = metrics(strat), metrics(spy), metrics(ew)

# ---------------------------------------------------------------- en-tête
st.title("Mini Hedge Fund IA")
st.markdown(
    "Une chaîne d'**agents Python** (données → signaux → allocation → risque → backtest) "
    "qui gère un portefeuille de **10 ETF multi-actifs**, avec un tableau de bord Excel / VBA "
    f"et ce dashboard web. Période : **{start:%Y} → {end:%Y}**."
)

c = st.columns(5)
c[0].metric("Rendement annualisé", f"{m_s['Rendement annualisé']:.1%}",
            f"{m_s['Rendement annualisé'] - m_spy['Rendement annualisé']:+.1%} vs S&P 500")
c[1].metric("Volatilité", f"{m_s['Volatilité']:.1%}",
            f"{m_s['Volatilité'] - m_spy['Volatilité']:+.1%} vs S&P 500", delta_color="inverse")
c[2].metric("Sharpe", f"{m_s['Sharpe']:.2f}", f"{m_s['Sharpe'] - m_spy['Sharpe']:+.2f} vs S&P 500")
c[3].metric("Max drawdown", f"{m_s['Max drawdown']:.1%}",
            f"{m_s['Max drawdown'] - m_spy['Max drawdown']:+.1%} vs S&P 500")
c[4].metric("Capital final (base 100)", f"{100 * strat.iloc[-1]:.0f}",
            f"S&P 500 : {100 * spy.iloc[-1]:.0f}", delta_color="off")

tab_perf, tab_alloc, tab_sig, tab_risk, tab_how = st.tabs(
    ["📈 Performance", "🥧 Allocation", "🎯 Signaux", "🛡️ Risque", "⚙️ Comment ça marche"]
)

# ---------------------------------------------------------------- performance
with tab_perf:
    fig = go.Figure()
    fig.add_scatter(x=strat.index, y=100 * strat, name="Stratégie", line=dict(color=ACCENT, width=2.5))
    fig.add_scatter(x=spy.index, y=100 * spy, name="S&P 500 (SPY)", line=dict(color=GREY, width=1.5))
    fig.add_scatter(x=ew.index, y=100 * ew, name="Équipondéré 10 ETF", line=dict(color="#f59e0b", width=1.5, dash="dot"))
    fig.update_layout(title="Évolution de 100 € investis", height=430, hovermode="x unified",
                      legend=dict(orientation="h", y=1.08), margin=dict(t=70, b=10), yaxis_title="Valeur")
    st.plotly_chart(fig, width="stretch")

    col_a, col_b = st.columns(2)
    with col_a:
        dd = pd.DataFrame({"Stratégie": strat / strat.cummax() - 1, "S&P 500": spy / spy.cummax() - 1})
        fig = go.Figure()
        fig.add_scatter(x=dd.index, y=dd["S&P 500"], name="S&P 500", fill="tozeroy", line=dict(color=GREY, width=1))
        fig.add_scatter(x=dd.index, y=dd["Stratégie"], name="Stratégie", fill="tozeroy", line=dict(color=ACCENT, width=1))
        fig.update_layout(title="Drawdown (perte depuis le plus haut)", height=330, yaxis_tickformat=".0%",
                          hovermode="x unified", margin=dict(t=50, b=10), legend=dict(orientation="h", y=-0.12))
        st.plotly_chart(fig, width="stretch")
    with col_b:
        yearly = pd.DataFrame({"Stratégie": strat, "S&P 500": spy}).resample("YE").last()
        yearly = pd.concat([pd.DataFrame({"Stratégie": [1.0], "S&P 500": [1.0]}, index=[strat.index[0]]), yearly])
        yr = yearly.pct_change().dropna()
        yr.index = yr.index.year
        yr = yr.reset_index(names="Année").melt("Année", var_name="Série", value_name="Rendement")
        fig = px.bar(yr, x="Année", y="Rendement", color="Série", barmode="group",
                     color_discrete_map={"Stratégie": ACCENT, "S&P 500": GREY})
        fig.update_layout(title="Rendement par année", height=330, yaxis_tickformat=".0%",
                          margin=dict(t=50, b=10), legend=dict(orientation="h", y=-0.12, title=None))
        st.plotly_chart(fig, width="stretch")

    table = pd.DataFrame({"Stratégie": m_s, "S&P 500": m_spy, "Équipondéré": m_ew}).T
    st.dataframe(
        table.style.format({k: "{:.1%}" for k in table.columns if k != "Sharpe"} | {"Sharpe": "{:.2f}"}),
        width="stretch",
    )

# ---------------------------------------------------------------- allocation
with tab_alloc:
    w = weights[(weights["Date"].dt.date >= start) & (weights["Date"].dt.date <= end)]
    dates = sorted(w["Date"].unique())
    pick = st.select_slider("Date de rééquilibrage", options=dates, value=dates[-1],
                            format_func=lambda d: pd.Timestamp(d).strftime("%b %Y"))
    snap = w[(w["Date"] == pick) & (w["Weight"] > 1e-4)].copy()
    cash = float(w.loc[w["Date"] == pick, "CashWeight"].iloc[0])
    snap["Actif"] = snap["Ticker"].map(lambda t: f"{t} · {names.get(t, t)}")
    pie = pd.concat([snap[["Ticker", "Actif", "Weight"]],
                     pd.DataFrame({"Ticker": ["Cash"], "Actif": ["Cash"], "Weight": [cash]})])
    pie = pie[pie["Weight"] > 1e-4]

    col_a, col_b = st.columns([1, 1.4])
    with col_a:
        fig = px.pie(pie, names="Actif", values="Weight", hole=0.55, color="Ticker",
                     color_discrete_map=COLORS)
        fig.update_layout(title=f"Portefeuille au {pd.Timestamp(pick):%d/%m/%Y}", height=400,
                          margin=dict(t=50, b=10), legend=dict(orientation="h", y=-0.1))
        st.plotly_chart(fig, width="stretch")
    with col_b:
        area = w.pivot_table(index="Date", columns="Ticker", values="Weight", aggfunc="sum").fillna(0)
        area["Cash"] = w.groupby("Date")["CashWeight"].first()
        area = area.resample("QE").mean()
        fig = px.bar(area, color_discrete_map=COLORS)
        fig.update_layout(title="Allocation moyenne par trimestre", height=400, yaxis_tickformat=".0%",
                          yaxis_title=None, xaxis_title=None, margin=dict(t=50, b=10), legend_title=None,
                          bargap=0.05, barmode="stack")
        st.plotly_chart(fig, width="stretch")

    freq = (w[w["Weight"] > 1e-4].groupby("Ticker").size() / len(dates)).sort_values()
    fig = px.bar(freq, orientation="h", labels={"value": "Part des mois en portefeuille", "Ticker": ""},
                 color_discrete_sequence=[ACCENT])
    fig.update_layout(title="Fréquence de détention par ETF", height=330, xaxis_tickformat=".0%",
                      showlegend=False, margin=dict(t=50, b=10))
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- signaux
with tab_sig:
    s = signals[signals["Date"] <= pd.Timestamp(pick)]
    last = s[s["Date"] == s["Date"].max()].copy()
    last["Nom"] = last["Ticker"].map(names)
    last["Statut"] = np.where(last["Selected"] == 1, "✅ Sélectionné",
                              np.where(last["Eligible"].astype(str) == "True", "🟡 Éligible", "⛔ Exclu"))
    last = last.sort_values("Score", ascending=False)
    st.markdown(f"**Signaux au {s['Date'].max():%d/%m/%Y}** (date choisie dans l'onglet Allocation)")
    col_a, col_b = st.columns([1.2, 1])
    with col_a:
        fig = px.bar(last, x="Score", y="Ticker", orientation="h", color="Statut",
                     color_discrete_map={"✅ Sélectionné": "#16a34a", "🟡 Éligible": "#f59e0b", "⛔ Exclu": "#cbd5e1"},
                     hover_data=["Nom"])
        fig.update_layout(height=400, yaxis=dict(autorange="reversed"), margin=dict(t=10, b=10), legend_title=None)
        st.plotly_chart(fig, width="stretch")
    with col_b:
        st.dataframe(
            last[["Ticker", "Return_20D", "Return_60D", "Score", "Statut"]]
            .rename(columns={"Return_20D": "Perf. 1 mois", "Return_60D": "Perf. 3 mois"})
            .style.format({"Perf. 1 mois": "{:.1%}", "Perf. 3 mois": "{:.1%}", "Score": "{:.2f}"}),
            hide_index=True, width="stretch", height=400,
        )
    st.caption("Score = momentum 20 / 60 jours ajusté par la volatilité, avec un filtre de tendance "
               "(prix > MM50 et MM20 > MM50). Les 5 meilleurs scores positifs entrent en portefeuille.")

# ---------------------------------------------------------------- risque
with tab_risk:
    rk = risk[(risk["Date"].dt.date >= start) & (risk["Date"].dt.date <= end)]
    col_a, col_b = st.columns([1.5, 1])
    with col_a:
        fig = go.Figure()
        fig.add_scatter(x=rk["Date"], y=rk["VaR_95"], name="VaR 95 %", line=dict(color=ACCENT))
        fig.add_scatter(x=rk["Date"], y=rk["CVaR_95"], name="CVaR 95 %", line=dict(color="#dc2626"))
        fig.update_layout(title="Perte journalière potentielle (VaR / CVaR à 95 %)", height=360,
                          yaxis_tickformat=".1%", hovermode="x unified", margin=dict(t=50, b=10),
                          legend=dict(orientation="h", y=-0.12))
        st.plotly_chart(fig, width="stretch")
    with col_b:
        al = alerts[(alerts["Date"].dt.date >= start) & (alerts["Date"].dt.date <= end)]
        counts = al["AlertType"].value_counts()
        fig = px.bar(counts, orientation="h", color_discrete_sequence=["#f59e0b"],
                     labels={"value": "Nombre d'alertes", "AlertType": ""})
        fig.update_layout(title="Alertes de l'agent de risque", height=360, showlegend=False, margin=dict(t=50, b=10))
        st.plotly_chart(fig, width="stretch")
    checks = rk[["MaxWeightOK", "InvestedPlusCashOK", "NumSelectedOK"]].astype(str).eq("True").mean()
    k = st.columns(3)
    k[0].metric("Limite de poids respectée", f"{checks['MaxWeightOK']:.0%} des mois")
    k[1].metric("Investi + cash = 100 %", f"{checks['InvestedPlusCashOK']:.0%} des mois")
    k[2].metric("Nombre d'actifs ≤ 5", f"{checks['NumSelectedOK']:.0%} des mois")
    with st.expander("Dernières alertes"):
        st.dataframe(al.sort_values("Date", ascending=False).head(50), hide_index=True, width="stretch")

# ---------------------------------------------------------------- méthode
with tab_how:
    st.markdown(
        """
#### Le pipeline multi-agents
```
Data → Features → Signal → Allocation → Risk → Backtest → Metrics → Reporting → Dashboard Excel / web
```
| Agent | Ce qu'il fait |
|---|---|
| **Data** | Télécharge 15 ans de cours quotidiens (yfinance) |
| **Features** | Calcule momentum, volatilité et moyennes mobiles |
| **Signal** | Classe les ETF par momentum ajusté du risque, filtre la tendance |
| **Allocation** | Optimise les poids des 5 meilleurs (Markowitz, max Sharpe sur 1 an) |
| **Risk** | Vérifie les limites, calcule VaR / CVaR, émet des alertes |
| **Backtest** | Simule le portefeuille jour par jour avec frais de transaction |
| **Reporting / Dashboard** | Graphiques et CSV pour le classeur Excel / VBA |

#### Univers
"""
    )
    st.dataframe(pd.DataFrame(cfg["universe"]["assets"])[["ticker", "name"]]
                 .rename(columns={"ticker": "Ticker", "name": "ETF"}), hide_index=True, width="stretch")
    st.caption("⚠️ Résultats de backtest sur données historiques : ils ne préjugent pas des performances futures.")
