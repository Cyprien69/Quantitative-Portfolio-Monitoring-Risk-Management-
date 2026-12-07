import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
# =========================
# Fonctions simples
# ========================
def project_path(p):
    return ROOT / p

def read_json(p):
    with open(project_path(p), "r", encoding="utf-8") as f:
        return json.load(f)

def read_csv(p):
    df = pd.read_csv(project_path(p))
    if "Date" in df.columns:
        df["Date"] = pd.to_datetime(df["Date"])
    return df

def read_prices(p):
    return pd.read_csv(project_path(p), index_col=0, parse_dates=True).sort_index()

def pct(x):
    return f"{float(x):.2%}"

def num(x):
    return f"{float(x):.2f}"

def data_until(df, date):
    if df.empty or "Date" not in df.columns:
        return df
    return df[df["Date"] <= date].copy()

def latest_at_date(df, date):
    df = data_until(df, date)
    if df.empty:
        return df
    last_date = df["Date"].max()
    return df[df["Date"] == last_date].copy()

def var_cvar(r, level=0.95):
    q = r.quantile(1 - level)
    var = max(0, -q)
    cvar = max(0, -r[r <= q].mean())
    return float(var), float(cvar)

def compute_metrics(hist):
    if hist.empty:
        return {}
    hist = hist.sort_values("Date")
    start = hist["EquityCurve"].iloc[0]
    end = hist["EquityCurve"].iloc[-1]
    n = len(hist)

    ann_return = (end / start) ** (252 / n) - 1
    ann_vol = hist["NetReturn"].std() * (252 ** 0.5)
    sharpe = ann_return / ann_vol if ann_vol > 0 else 0
    drawdown = hist["EquityCurve"] / hist["EquityCurve"].cummax() - 1
    v, cv = var_cvar(hist["NetReturn"].dropna())

    return {
        "cumulative_return": end / start - 1,
        "annualized_return": ann_return,
        "annualized_volatility": ann_vol,
        "sharpe_ratio": sharpe,
        "max_drawdown": drawdown.min(),
        "VaR_95": v,
        "CVaR_95": cv,
        "average_cash_weight": hist["CashWeight"].mean(),
        "number_of_rebalances": int((hist["Turnover"] > 1e-12).sum()),
        "final_equity": end,
    }

def metric_row(name, hist):
    m = compute_metrics(hist)
    if not m:
        return None
    return {
        "Stratégie": name,
        "Rendement annualisé": m["annualized_return"],
        "Volatilité annualisée": m["annualized_volatility"],
        "Sharpe": m["sharpe_ratio"],
        "Max drawdown": m["max_drawdown"],
        "Valeur finale": m["final_equity"],
    }
# =========================
# Chargement des fichiers
# =========================
st.set_page_config(page_title="Mini Hedge Fund IA", layout="wide")

cfg = read_json("config/config.json")
paths = cfg["paths"]

# =========================
# Calcul du pipeline (premier lancement ou mise à jour)
# =========================
import subprocess, sys

def run_pipeline():
    with st.spinner("Calcul du pipeline (src/main.py)…"):
        res = subprocess.run([sys.executable, str(ROOT / "src" / "main.py")], cwd=ROOT, capture_output=True, text=True)
    if res.returncode != 0:
        st.error("Le pipeline a échoué.")
        st.code(res.stderr[-3000:])
        st.stop()

REQUIRED = [paths[k] for k in ("portfolio_history", "benchmark_history", "signals", "weights_raw", "prices", "model_metrics")]

def results_outdated():
    if not all(project_path(p).exists() for p in REQUIRED):
        return True
    if read_json(paths["model_metrics"]).get("method") != "walk_forward":
        return True
    last = read_prices(paths["prices"]).index.max()
    return (pd.Timestamp.today().normalize() - last).days > 4

if results_outdated():
    st.title("Mini Hedge Fund IA")
    st.info("Mise à jour : téléchargement des dernières données de marché et entraînement de la Random Forest. "
            "Cela prend quelques minutes.")
    run_pipeline()
    st.rerun()

last_data = read_prices(paths["prices"]).index.max()
st.sidebar.caption(f"Données jusqu'au {last_data:%d/%m/%Y}")
if (pd.Timestamp.today().normalize() - last_data).days > 7:
    st.sidebar.warning("Les données ne sont pas à jour.")
if st.sidebar.button("Mettre à jour les données", width="stretch"):
    run_pipeline()
    st.rerun()

history = read_csv(paths["portfolio_history"])
benchmark = read_csv(paths["benchmark_history"])
signals = read_csv(paths["signals"])
weights = read_csv(paths["weights_raw"])
prices = read_prices(paths["prices"])

model_metrics = read_json(paths["model_metrics"]) if project_path(paths["model_metrics"]).exists() else {}
momentum_history = read_csv(paths["momentum_history"]) if project_path(paths["momentum_history"]).exists() else pd.DataFrame()

# =========================
# Date globale
# =========================
st.sidebar.title("Paramètres")

dates = sorted(weights["Date"].dropna().unique())
date_labels = [pd.Timestamp(d).strftime("%Y-%m-%d") for d in dates]

selected_date = pd.to_datetime(
    st.sidebar.selectbox(
        "Date d'analyse",
        date_labels,
        index=len(date_labels) - 1,
    )
)

st.sidebar.caption("La date choisie actualise la synthèse, les signaux, l'allocation et les comparaisons.")

hist_view = data_until(history, selected_date)
bench_view = data_until(benchmark, selected_date)
mom_view = data_until(momentum_history, selected_date)
signals_view = latest_at_date(signals, selected_date)
weights_view = latest_at_date(weights, selected_date)

metrics = compute_metrics(hist_view)
# =========================
# Titre
# =========================
st.title("Mini Hedge Fund IA")
st.markdown("Supervision quantitative d'un portefeuille de **13 ETF** (secteurs US, obligations, or) : "
            "stratégie hybride **momentum + Random Forest**, pondération **Markowitz**, **filtre VIX** et **stop-loss**. "
            "Version web du tableau de bord Excel / VBA.")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Synthèse",
    "Signaux",
    "État du portefeuille",
    "Comparaison stratégies",
    "Portefeuille personnalisé" 
])
# =========================
# Synthèse
# =========================
with tab1:
    st.write(f"Données affichées jusqu'au **{selected_date.date()}**")

    c1, c2, c3 = st.columns(3)
    c1.metric("Rendement annualisé", pct(metrics["annualized_return"]))
    c2.metric("Sharpe", num(metrics["sharpe_ratio"]))
    c3.metric("Accuracy Random Forest", pct(model_metrics.get("accuracy", 0)))

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Volatilité annualisée", pct(metrics["annualized_volatility"]))
    c6.metric("Max drawdown", pct(metrics["max_drawdown"]))
    c7.metric("VaR 95 %", pct(metrics["VaR_95"]))
    c8.metric("CVaR 95 %", pct(metrics["CVaR_95"]))

    c9, c10, c11 = st.columns(3)
    c9.metric("Valeur finale", num(metrics["final_equity"]))
    c10.metric("Cash moyen", pct(metrics["average_cash_weight"]))
    c11.metric("Rebalances", metrics["number_of_rebalances"])

    st.subheader("Equity curve — stratégie vs benchmark S&P 500")

    chart = hist_view[["Date", "EquityCurve"]].rename(columns={"EquityCurve": "Stratégie hybride"})

    if not bench_view.empty and "BenchmarkEquity" in bench_view.columns:
        bench_chart = bench_view[["Date", "BenchmarkEquity"]].rename(columns={"BenchmarkEquity": "Benchmark marché"})
        chart = chart.merge(bench_chart, on="Date", how="left")

    st.line_chart(chart.set_index("Date"))

    st.subheader("Répartition du portefeuille")

    if weights_view.empty:
        st.info("Aucune allocation disponible à cette date.")
    else:
        selected_w = weights_view[weights_view["Weight"] > 0].copy()
        selected_w = selected_w.sort_values("Weight", ascending=False)
        cash_w = float(weights_view["CashWeight"].iloc[0])

        pie_rows = selected_w[["Ticker", "Weight"]].rename(columns={"Ticker": "Actif", "Weight": "Poids"})
        if cash_w > 0:
            pie_rows = pd.concat(
                [pie_rows, pd.DataFrame([{"Actif": "Cash", "Poids": cash_w}])],
                ignore_index=True,
            )

        if not pie_rows.empty:
            col_pie, col_table = st.columns([1, 1])
            with col_pie:
                fig_synth = px.pie(
                    pie_rows,
                    names="Actif",
                    values="Poids",
                    title="Actifs + cash",
                    hole=0.25,
                )
                fig_synth.update_traces(textinfo="label+percent")
                st.plotly_chart(fig_synth, width="stretch")
            with col_table:
                st.write("**Détail des poids**")
                table = pie_rows.copy()
                table["Poids"] = table["Poids"].map(pct)
                st.dataframe(table.set_index("Actif"), width="stretch")
# =========================
# Signaux
# =========================
with tab2:
    st.subheader("Analyse des signaux par actif")

    assets = sorted(signals["Ticker"].unique())
    selected_asset = st.selectbox("Actif", assets)

    asset_signals = data_until(signals[signals["Ticker"] == selected_asset], selected_date)

    if asset_signals.empty:
        st.warning("Aucun signal disponible pour cet actif à cette date.")
    else:
        last = asset_signals.iloc[-1]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Dernier signal", last["Signal"])
        c2.metric("Prob. hausse", pct(last["Prob_Up"]))
        c3.metric("Prob. baisse", pct(last["Prob_Down"]))
        c4.metric("Sélectionné", int(last["Selected"]))

        c5, c6, c7 = st.columns(3)
        c5.metric("Momentum score", num(last["MomentumScore"]))
        c6.metric("RF score", num(last["RFScore"]))
        c7.metric("Final score", num(last["FinalScore"]))

        st.write("Date du dernier signal :", pd.Timestamp(last["Date"]).date())
        st.write("Raison :", last.get("DecisionReason", "n/a"))

        st.subheader(f"{selected_asset} — prix jusqu'au {selected_date.date()}")

        if selected_asset in prices.columns:
            price = prices.loc[prices.index <= selected_date, [selected_asset]].dropna()
            if price.empty:
                st.info("Pas assez de données de prix pour tracer cet actif à cette date.")
            else:
                price = price.rename(columns={selected_asset: "Prix"})
                st.line_chart(price)
        else:
            st.info("Actif absent du fichier de prix.")

        st.subheader("Historique récent des signaux")
        cols = [
            "Date", "Ticker", "Signal", "Selected", "MomentumScore",
            "Prob_Up", "Prob_Down", "RFScore", "FinalScore",
            "PositionBefore", "PositionAfter", "DecisionReason",
        ]
        cols = [c for c in cols if c in asset_signals.columns]
        st.dataframe(asset_signals[cols].tail(15), width="stretch")

# =========================
# État du portefeuille
# =========================
with tab3:
    st.subheader("État du portefeuille")

    if weights_view.empty:
        st.warning("Aucune allocation disponible à cette date.")
    else:
        allocation_date = pd.Timestamp(weights_view["Date"].iloc[0]).date()
        invested = float(weights_view["Weight"].sum())
        cash = float(weights_view["CashWeight"].iloc[0])
        n_assets = int((weights_view["Weight"] > 0).sum())

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Date d'allocation", str(allocation_date))
        c2.metric("Poids investi", pct(invested))
        c3.metric("Cash", pct(cash))
        c4.metric("Actifs investis", n_assets)

        selected = weights_view[weights_view["Weight"] > 0].copy()
        selected = selected.sort_values("Weight", ascending=False)

        st.subheader("Répartition du portefeuille")
        pie_rows = selected[["Ticker", "Weight"]].rename(columns={"Ticker": "Actif", "Weight": "Poids"})
        if cash > 0:
            pie_rows = pd.concat(
                [pie_rows, pd.DataFrame([{"Actif": "Cash", "Poids": cash}])],
                ignore_index=True,
            )

        if pie_rows.empty:
            st.info("Portefeuille vide à cette date.")
        else:
            fig = px.pie(
                pie_rows,
                names="Actif",
                values="Poids",
                title="Répartition actifs + cash",
                hole=0.25,
            )
            fig.update_traces(textinfo="label+percent")
            st.plotly_chart(fig, width="stretch")

        st.subheader("Détail de l'allocation")
        cols = [
            "Date", "InfoDate", "Ticker", "Signal", "Selected",
            "Score", "Weight", "TotalInvestedWeight", "CashWeight", "NumSelected",
        ]
        cols = [c for c in cols if c in weights_view.columns]
        st.dataframe(weights_view[cols].sort_values("Weight", ascending=False), width="stretch")

# =========================
# Comparaison stratégies
# =========================
with tab4:
    st.subheader("Comparaison des stratégies")

    rows = [
        metric_row("Stratégie hybride — Momentum + RF + Markowitz", hist_view),
        metric_row("Benchmark marché — CSPX.L / S&P 500", bench_view),
    ]

    if not mom_view.empty:
        rows.append(metric_row("Momentum pur", mom_view))

    rows = [r for r in rows if r is not None]
    comp = pd.DataFrame(rows)

    display = comp.copy()
    for col in ["Rendement annualisé", "Volatilité annualisée", "Max drawdown"]:
        display[col] = display[col].map(pct)
    display["Sharpe"] = display["Sharpe"].map(num)
    display["Valeur finale"] = display["Valeur finale"].map(num)


    st.dataframe(display, width="stretch")

    st.subheader("Évolution des trois stratégies")

    curves = hist_view[["Date", "EquityCurve"]].rename(columns={"EquityCurve": "Stratégie hybride"})

    if not bench_view.empty and "BenchmarkEquity" in bench_view.columns:
        b = bench_view[["Date", "BenchmarkEquity"]].rename(columns={"BenchmarkEquity": "Benchmark marché"})
        curves = curves.merge(b, on="Date", how="left")

    if not mom_view.empty and "EquityCurve" in mom_view.columns:
        m = mom_view[["Date", "EquityCurve"]].rename(columns={"EquityCurve": "Momentum pur"})
        curves = curves.merge(m, on="Date", how="left")

    st.line_chart(curves.set_index("Date"))

# ===========================
#  Potefeuille personnalisé
# ===========================
with tab5:
    st.subheader("Simulateur de portefeuille manuel")
    st.write("Sélectionnez vos actifs et leurs poids pour calculer les métriques sur la période choisie.")

    available_assets = sorted(prices.columns.tolist())
    user_assets = st.multiselect("Sélectionnez les actifs :", available_assets, default=available_assets[:3])

    if not user_assets:
        st.warning("Veuillez sélectionner au moins un actif.")
    else:
    
        st.write("Définissez les poids (en %) :")
        cols = st.columns(len(user_assets))
        user_weights = []
        
        for i, asset in enumerate(user_assets):
      
            weight = cols[i].number_input(f"Poids {asset}", min_value=0, max_value=100, value=100 // len(user_assets))
            user_weights.append(weight / 100) 

        total_weight = sum(user_weights)
        
        if total_weight > 1.0:
            st.error(f"Attention : Le total des poids est de {total_weight*100:.1f}%. Il ne doit pas dépasser 100%.")
        else:
          
            custom_prices = prices[user_assets].loc[prices.index <= selected_date]
            custom_returns = custom_prices.pct_change().dropna()
            
            portfolio_returns = (custom_returns * user_weights).sum(axis=1)
            custom_equity_curve = (1 + portfolio_returns).cumprod() * 100

    
            custom_hist = pd.DataFrame({
                "Date": custom_equity_curve.index,
                "EquityCurve": custom_equity_curve.values,
                "NetReturn": portfolio_returns.values,
                "CashWeight": 1.0 - total_weight, 
                "Turnover": 0 
            })

            
            custom_metrics = compute_metrics(custom_hist)

            st.divider() 
            
            c1, c2, c3 = st.columns(3)
            c1.metric("Rendement annualisé", pct(custom_metrics["annualized_return"]))
            c2.metric("Volatilité", pct(custom_metrics["annualized_volatility"]))
            c3.metric("Sharpe", num(custom_metrics["sharpe_ratio"]))

            st.subheader("Comparaison : Performance relative")
            
       
            comparison_df = hist_view[["Date", "EquityCurve"]].rename(columns={"EquityCurve": "Stratégie Hybride (IA)"})
            comparison_df["Stratégie Hybride (IA)"] = (comparison_df["Stratégie Hybride (IA)"] / comparison_df["Stratégie Hybride (IA)"].iloc[0]) * 100
            
    
            if not bench_view.empty:
                bench_plot = bench_view[["Date", "BenchmarkEquity"]].rename(columns={"BenchmarkEquity": "S&P 500 (Marché)"})
                bench_plot["S&P 500 (Marché)"] = (bench_plot["S&P 500 (Marché)"] / bench_plot["S&P 500 (Marché)"].iloc[0]) * 100
                comparison_df = comparison_df.merge(bench_plot, on="Date", how="inner")

   
            if not mom_view.empty:
                mom_plot = mom_view[["Date", "EquityCurve"]].rename(columns={"EquityCurve": "Momentum Pur"})
                mom_plot["Momentum Pur"] = (mom_plot["Momentum Pur"] / mom_plot["Momentum Pur"].iloc[0]) * 100
                comparison_df = comparison_df.merge(mom_plot, on="Date", how="inner")

            custom_plot = custom_hist[["Date", "EquityCurve"]].rename(columns={"EquityCurve": "Mon Portefeuille Perso"})
            comparison_df = comparison_df.merge(custom_plot, on="Date", how="inner")

            st.line_chart(comparison_df.set_index("Date"))
            
            st.caption("Note : Toutes les courbes sont normalisées à une base 100 au début de la période pour faciliter la comparaison.")

   
         
            st.divider()
            st.subheader("Conseil d'allocation de l'expert")
            
           
            asset_vols = custom_returns.std() * (252 ** 0.5)
  
            inv_vols = 1 / asset_vols
            recommended_weights = inv_vols / inv_vols.sum()

            col_left, col_right = st.columns(2)

            with col_left:
                st.write("**Votre répartition actuelle :**")
                pie_manual = pd.DataFrame({"Actif": user_assets, "Poids": user_weights})
                fig_manual = px.pie(pie_manual, names="Actif", values="Poids", hole=0.3, color_discrete_sequence=px.colors.sequential.RdBu)
                st.plotly_chart(fig_manual, width="stretch")

            with col_right:
                st.write("**Répartition conseillée (Optimisation Risque) :**")
                pie_rec = pd.DataFrame({"Actif": user_assets, "Poids": recommended_weights.values})
                fig_rec = px.pie(pie_rec, names="Actif", values="Poids", hole=0.3, color_discrete_sequence=px.colors.sequential.Viridis)
                st.plotly_chart(fig_rec, width="stretch")

           
            st.write("**Analyse du risque par actif :**")
            advice_df = pd.DataFrame({
                "Actif": user_assets,
                "Volatilité (Risque)": [pct(v) for v in asset_vols],
                "Poids conseillé": [pct(w) for w in recommended_weights]
            })
            st.table(advice_df.set_index("Actif"))
            
            