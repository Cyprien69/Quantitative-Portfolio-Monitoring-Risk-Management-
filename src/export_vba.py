import json
import sys
import numpy as np
import pandas as pd
from utils import ensure_parent, load_config, project_path


def read_csv(path):
    df = pd.read_csv(project_path(path))
    if "Date" in df.columns:
        df["Date"] = pd.to_datetime(df["Date"])
    return df


def read_json(path):
    with open(project_path(path), "r", encoding="utf-8") as f:
        return json.load(f)


def save(df, path):
    df.to_csv(ensure_parent(path), sep=";", index=False, encoding="cp1252", errors="replace")


def pct(x):
    return f"{float(x) * 100:.2f}%".replace(".", ",")


def num(x):
    return f"{float(x):.2f}".replace(".", ",")


def choose_date(hist, date_arg):
    dates = pd.DatetimeIndex(sorted(hist["Date"].dropna().unique()))
    if not date_arg:
        return pd.Timestamp(dates[-1])

    d = pd.to_datetime(date_arg)
    if d <= dates[0]:
        return pd.Timestamp(dates[0])
    if d >= dates[-1]:
        return pd.Timestamp(dates[-1])
    return pd.Timestamp(dates[dates <= d][-1])


def last_date_rows(df, date):
    x = df[df["Date"] <= date].copy()
    if x.empty:
        return x
    return x[x["Date"] == x["Date"].max()].copy()


def metrics(hist):
    if hist.empty:
        return dict(annualized_return=0, cumulative_return=0, sharpe_ratio=0,
                    max_drawdown=0, VaR_95=0, CVaR_95=0,
                    annualized_volatility=0, average_cash_weight=0,
                    final_equity=0, number_of_rebalances=0)

    h = hist.sort_values("Date")
    start = h["EquityCurve"].iloc[0]
    end = h["EquityCurve"].iloc[-1]
    n = len(h)
    ann_ret = (end / start) ** (252 / n) - 1
    ann_vol = h["NetReturn"].std() * np.sqrt(252)
    dd = h["EquityCurve"] / h["EquityCurve"].cummax() - 1
    q = h["NetReturn"].quantile(0.05)
    worst = h[h["NetReturn"] <= q]["NetReturn"]

    return dict(
        annualized_return=ann_ret,
        cumulative_return=end / start - 1,
        sharpe_ratio=ann_ret / ann_vol if ann_vol > 0 else 0,
        max_drawdown=dd.min(),
        VaR_95=max(0, -q),
        CVaR_95=max(0, -worst.mean()) if not worst.empty else 0,
        annualized_volatility=ann_vol,
        average_cash_weight=h["CashWeight"].mean(),
        final_equity=end,
        number_of_rebalances=int((h["Turnover"] > 0).sum()),
    )


def make_available_dates(hist):
    save(hist[["Date"]].drop_duplicates().sort_values("Date"), "outputs/vba/available_dates.csv")


def make_dashboard(m, rf_acc, date):
    rows = [
        ("annualized_return", "Rendement annualisé", m["annualized_return"], pct(m["annualized_return"])),
        ("cumulative_return", "Rendement cumulé", m["cumulative_return"], pct(m["cumulative_return"])),
        ("sharpe_ratio", "Sharpe", m["sharpe_ratio"], num(m["sharpe_ratio"])),
        ("max_drawdown", "Max drawdown", m["max_drawdown"], pct(m["max_drawdown"])),
        ("VaR_95", "VaR 95%", m["VaR_95"], pct(m["VaR_95"])),
        ("CVaR_95", "CVaR 95%", m["CVaR_95"], pct(m["CVaR_95"])),
        ("annualized_volatility", "Volatilité", m["annualized_volatility"], pct(m["annualized_volatility"])),
        ("average_cash_weight", "Cash moyen", m["average_cash_weight"], pct(m["average_cash_weight"])),
        ("final_equity", "Valeur finale", m["final_equity"], num(m["final_equity"])),
        ("number_of_rebalances", "Rebalances", m["number_of_rebalances"], str(m["number_of_rebalances"])),
        ("rf_accuracy", "Accuracy RF", rf_acc, pct(rf_acc)),
        ("date", "Date analyse", date, date.strftime("%Y-%m-%d")),
    ]
    save(pd.DataFrame(rows, columns=["Key", "Label", "Value", "DisplayValue"]),
         "outputs/vba/dashboard_metrics.csv")


def make_curves(hist, bench, momentum):
    curves = hist[["Date", "EquityCurve"]].rename(columns={"EquityCurve": "Stratégie hybride"})

    if not bench.empty:
        col = "BenchmarkEquity" if "BenchmarkEquity" in bench.columns else "EquityCurve"
        curves = curves.merge(bench[["Date", col]].rename(columns={col: "Benchmark marché"}), on="Date", how="left")

    if not momentum.empty:
        curves = curves.merge(momentum[["Date", "EquityCurve"]].rename(columns={"EquityCurve": "Momentum pur"}), on="Date", how="left")

    curves = curves.set_index("Date").resample("ME").last().reset_index()
    save(curves, "outputs/vba/equity_curves.csv")


def make_tables(weights, signals):
    alloc = weights[weights["Weight"] > 0][["Ticker", "Weight"]].rename(columns={"Ticker": "Actif", "Weight": "PoidsValue"})
    cash = weights["CashWeight"].iloc[0] if not weights.empty and "CashWeight" in weights.columns else 1
    alloc = pd.concat([alloc, pd.DataFrame([{"Actif": "Cash", "PoidsValue": cash}])], ignore_index=True)
    alloc["Poids"] = alloc["PoidsValue"].map(pct)
    save(alloc, "outputs/vba/latest_allocation.csv")

    p = weights.copy()
    if not signals.empty:
        cols = [c for c in ["Ticker", "MomentumScore", "RFScore", "FinalScore", "Prob_Up", "Prob_Down"] if c in signals.columns]
        p = p.merge(signals[cols], on="Ticker", how="left")

    p = p[p["Weight"] > 0]
    cols = [c for c in ["Ticker", "Signal", "Weight", "MomentumScore", "RFScore", "FinalScore", "Prob_Up", "Prob_Down"] if c in p.columns]
    p = p[cols].rename(columns={
        "Weight": "Poids",
        "MomentumScore": "Score momentum",
        "RFScore": "Score ML",
        "FinalScore": "Score final",
        "Prob_Up": "Prob. hausse",
        "Prob_Down": "Prob. baisse",
    })

    for c in ["Poids", "Prob. hausse", "Prob. baisse"]:
        if c in p:
            p[c] = p[c].map(pct)
    for c in ["Score momentum", "Score ML", "Score final"]:
        if c in p:
            p[c] = p[c].map(num)
    save(p, "outputs/vba/latest_portfolio.csv")

    w_cols = [c for c in ["Date", "InfoDate", "Ticker", "Signal", "Selected", "Score", "Weight", "CashWeight", "TotalInvestedWeight", "NumSelected"] if c in weights.columns]
    w = weights[w_cols].copy()
    for c in ["Weight", "CashWeight", "TotalInvestedWeight"]:
        if c in w:
            w[c] = w[c].map(pct)
    if "Score" in w:
        w["Score"] = w["Score"].map(num)
    save(w, "outputs/vba/latest_weights.csv")

    s_cols = [c for c in ["Date", "Ticker", "Signal", "Selected", "MomentumScore", "Prob_Up", "Prob_Down", "RFScore", "FinalScore", "DecisionReason"] if c in signals.columns]
    s = signals[s_cols].copy()
    for c in ["Prob_Up", "Prob_Down"]:
        if c in s:
            s[c] = s[c].map(pct)
    for c in ["MomentumScore", "RFScore", "FinalScore"]:
        if c in s:
            s[c] = s[c].map(num)
    save(s, "outputs/vba/latest_signals.csv")


def make_comparison(items):
    rows = []
    for name, m in items:
        rows.append({
            "Stratégie": name,
            "Rendement cumulé": pct(m["cumulative_return"]),
            "Rendement annualisé": pct(m["annualized_return"]),
            "Volatilité annualisée": pct(m["annualized_volatility"]),
            "Sharpe": num(m["sharpe_ratio"]),
            "Max drawdown": pct(m["max_drawdown"]),
            "Valeur finale": num(m["final_equity"]),
        })
    save(pd.DataFrame(rows), "outputs/vba/comparison.csv")


def main():
    cfg = load_config()["paths"]
    date_arg = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].strip() else ""

    hist = read_csv(cfg["portfolio_history"])
    bench = read_csv(cfg["benchmark_history"])
    momentum = read_csv(cfg["momentum_history"])
    weights_all = read_csv(cfg["weights_raw"])
    signals_all = read_csv(cfg["signals"])
    rf_acc = read_json(cfg["model_metrics"]).get("accuracy", 0)

    date = choose_date(hist, date_arg)
    make_available_dates(hist)

    hist = hist[hist.Date <= date]
    bench = bench[bench.Date <= date]
    momentum = momentum[momentum.Date <= date]
    weights = last_date_rows(weights_all, date)
    signals = last_date_rows(signals_all, date)

    m_strategy = metrics(hist)
    m_bench = metrics(bench)
    m_mom = metrics(momentum)

    make_dashboard(m_strategy, rf_acc, date)
    make_curves(hist, bench, momentum)
    make_tables(weights, signals)
    make_comparison([("Stratégie hybride", m_strategy), ("Benchmark marché", m_bench), ("Momentum pur", m_mom)])

    info_date = weights["Date"].max().date() if not weights.empty else "aucune"
    print(f"Exports VBA prêts pour la date : {date.date()} | allocation/signaux utilisés : {info_date}")


if __name__ == "__main__":
    main()
