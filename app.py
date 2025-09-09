import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from io import BytesIO

# ======================
# PAGE CONFIG
# ======================
st.set_page_config(page_title="Financial Forecast Dashboard", layout="wide", page_icon="📊")

# ======================
# CUSTOM CSS (Dark + Vibrant)
# ======================
st.markdown("""
<style>
:root {
  --bg: #0b1220;
  --card: #141c2f;
  --muted: #94a3b8;
  --border: #253047;
  --accent-blue: #3b82f6;
  --accent-green: #22c55e;
  --accent-pink: #ec4899;
  --accent-teal: #14b8a6;
}
html, body, [data-testid="stAppViewContainer"] {
  background: radial-gradient(1200px 600px at 10% -10%, rgba(59,130,246,0.12), transparent 60%),
              radial-gradient(1200px 600px at 90% 10%, rgba(20,184,166,0.12), transparent 60%),
              var(--bg);
  color: #e2e8f0;
}
.block-container {padding-top: 1.2rem; padding-bottom: 3rem;}
header, [data-testid="stHeader"] { background: transparent !important; }

.topbar {
  position: sticky; top: 8px; z-index: 50;
  background: rgba(11,18,32,0.82);
  -webkit-backdrop-filter: blur(6px);
  backdrop-filter: blur(6px);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 10px 12px;
  margin-bottom: 14px;
}
.card {
  background: linear-gradient(180deg, rgba(20,28,47,0.9), rgba(20,28,47,0.82));
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px;
  box-shadow: 0 6px 20px rgba(0,0,0,0.35);
}
.card h3 { margin: 0 0 6px 0; font-size: 0.9rem; color: var(--muted); }
.card .value { font-size: 1.6rem; font-weight: 700; }

div.stButton > button {
  background: #0f172a;
  border: 1px solid var(--border);
  border-radius: 10px;
  color: #e2e8f0;
  padding: 0.42rem 0.8rem;
}
div.stButton > button:hover { background: var(--accent-blue); color: white; }

[data-testid="stDataFrame"] div[role="grid"] { border-radius: 8px; }

</style>
""", unsafe_allow_html=True)

# ======================
# HEADER
# ======================
st.markdown("<h1 style='text-align:center; color:#3b82f6; margin-bottom:4px'>📊 Financial Forecasting Dashboard</h1>", unsafe_allow_html=True)
st.write("")

# ======================
# UTILITIES & DATA LOADING
# ======================
@st.cache_data
def load_samples():
    hist = pd.read_csv("sample_historical.csv", parse_dates=["Date"])
    assumptions = pd.read_csv("sample_assumptions.csv")
    return hist, assumptions

def month_seasonality(series: pd.Series) -> np.ndarray:
    s = series.copy()
    s.index = s.index.to_period("M")
    by_month = s.groupby(s.index.month).mean()
    factors = by_month / by_month.mean()
    return factors.values

def apply_forecast(hist: pd.DataFrame, assumptions: pd.DataFrame, scenario: str, horizon: int, smoothing: bool, use_seasonality: bool):
    ass = assumptions.set_index("Scenario").loc[scenario]
    growth = float(ass["GrowthRate"])
    cogs_pct = float(ass.get("COGS_pct", ass.get("COGS_pct", 0.4)))
    opex_pct = float(ass.get("OPEX_pct", ass.get("OPEX_pct", 0.28)))
    seas_boost = float(ass.get("SeasonalityBoost", 0.1))

    df = hist.copy().sort_values("Date").reset_index(drop=True)
    last_date = df["Date"].iloc[-1]
    future_dates = pd.date_range(last_date + pd.offsets.MonthEnd(1), periods=horizon, freq="M")

    last_rev = float(df["Revenue"].iloc[-1])
    rev_forecast = []
    for _ in range(horizon):
        last_rev *= (1 + growth)
        rev_forecast.append(last_rev)
    f_df = pd.DataFrame({"Date": future_dates, "Revenue": rev_forecast})

    if smoothing and len(f_df) >= 3:
        f_df["Revenue"] = f_df["Revenue"].rolling(3, min_periods=1).mean()

    if use_seasonality:
        try:
            factors = month_seasonality(df.set_index("Date")["Revenue"])
            months = f_df["Date"].dt.month - 1
            f_df["Revenue"] = (f_df["Revenue"] * (1 + seas_boost * (factors[months] - 1))).values
        except Exception:
            pass

    full = pd.concat([df[["Date","Revenue"]], f_df], ignore_index=True, sort=False)
    full["COGS"] = (full["Revenue"] * cogs_pct).round(2)
    full["OPEX"] = (full["Revenue"] * opex_pct).round(2)
    full["Gross_Profit"] = full["Revenue"] - full["COGS"]
    full["EBITDA"] = full["Gross_Profit"] - full["OPEX"]
    full["EBITDA_Margin_%"] = np.where(full["Revenue"]>0, 100*full["EBITDA"]/full["Revenue"], np.nan).round(2)
    return full

def to_excel_bytes(df: pd.DataFrame) -> bytes:
    import io
    from pandas import ExcelWriter
    output = io.BytesIO()
    with ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Forecast")
    return output.getvalue()

# ======================
# TOP CONTROLS BAR
# ======================
with st.container():
    st.markdown('<div class="topbar">', unsafe_allow_html=True)
    c1, c2, c3, c4, c5 = st.columns([1.4,1.1,1.1,1.2,1.0])
    with c1:
        scenario = st.selectbox("Scenario", ["Base","Best","Worst"], index=0)
    with c2:
        horizon = st.slider("Horizon (months)", 3, 36, 12, step=1)
    with c3:
        smoothing = st.checkbox("Smoothing", value=True)
    with c4:
        use_seasonality = st.checkbox("Seasonality", value=True)
    with c5:
        run = st.button("▶ Run Forecast")
    st.markdown('</div>', unsafe_allow_html=True)

# Uploaders (optional)
u1, u2 = st.columns([1,1])
with u1:
    hist_file = st.file_uploader("Upload historical CSV (Date,Revenue,COGS,OPEX)", type=["csv"])
with u2:
    ass_file = st.file_uploader("Upload assumptions CSV (Scenario,GrowthRate,COGS_pct,OPEX_pct,SeasonalityBoost)", type=["csv"])

sample_hist, sample_ass = load_samples()
if hist_file is not None:
    try:
        historical = pd.read_csv(hist_file, parse_dates=["Date"])
    except Exception:
        historical = sample_hist.copy()
else:
    historical = sample_hist.copy()
if ass_file is not None:
    try:
        assumptions = pd.read_csv(ass_file)
    except Exception:
        assumptions = sample_ass.copy()
else:
    assumptions = sample_ass.copy()

# ACTION
if 'run' not in locals():
    run = False

if run:
    df = apply_forecast(historical, assumptions, scenario, horizon, smoothing, use_seasonality)

    k1, k2, k3, k4 = st.columns(4)
    latest = df.iloc[-1]
    color_map = {"Base":"#3b82f6","Best":"#22c55e","Worst":"#ec4899"}
    base_color = color_map.get(scenario, "#3b82f6")
    with k1:
        st.markdown(f"<div class='card'><h3>Scenario</h3><div class='value' style='color:{base_color}'>{scenario}</div></div>", unsafe_allow_html=True)
    with k2:
        st.markdown(f"<div class='card'><h3>Revenue (last)</h3><div class='value'>₹ {latest['Revenue']:,.0f}</div></div>", unsafe_allow_html=True)
    with k3:
        st.markdown(f"<div class='card'><h3>EBITDA (last)</h3><div class='value'>₹ {latest['EBITDA']:,.0f}</div></div>", unsafe_allow_html=True)
    with k4:
        margin_color = '#ef4444' if latest['EBITDA_Margin_%'] < 0 else '#22c55e'
        st.markdown(f"<div class='card'><h3>EBITDA Margin</h3><div class='value' style='color:{margin_color}'>{latest['EBITDA_Margin_%']:.1f}%</div></div>", unsafe_allow_html=True)

    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        fig = px.line(df, x="Date", y="Revenue", title="Revenue Trend", template="plotly_dark",
                      markers=True, color_discrete_sequence=["#3b82f6"])
        fig.update_layout(height=420, margin=dict(l=8,r=8,t=40,b=8))
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        latest_breakdown = pd.DataFrame({
            "Category":["COGS","OPEX","EBITDA"],
            "Value":[latest["COGS"], latest["OPEX"], latest["EBITDA"]]
        })
        fig2 = px.bar(latest_breakdown, x="Category", y="Value", title="Latest Period Breakdown", template="plotly_dark",
                      text_auto=".2s", color="Category",
                      color_discrete_map={"COGS":"#ef4444","OPEX":"#f59e0b","EBITDA":"#22c55e"})
        fig2.update_layout(height=420, margin=dict(l=8,r=8,t=40,b=8))
        st.plotly_chart(fig2, use_container_width=True)

    with st.expander("📑 Monthly Forecast Table"):
        st.dataframe(df, use_container_width=True)

    with st.expander("🗓️ Annual Summary"):
        annual = df.copy()
        annual["Year"] = annual["Date"].dt.year
        summary = annual.groupby("Year")[["Revenue","COGS","OPEX","EBITDA"]].sum().round(2)
        summary["EBITDA_Margin_%"] = (summary["EBITDA"]/summary["Revenue"]*100).round(2)
        st.dataframe(summary, use_container_width=True)

    with st.expander("⬇ Downloads"):
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("Download CSV", csv, file_name=f"forecast_{scenario.lower()}.csv", mime="text/csv")
        xls = to_excel_bytes(df)
        st.download_button("Download Excel", xls, file_name=f"forecast_{scenario.lower()}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

else:
    st.info("Use the controls above and click ▶ Run Forecast. Upload your own CSVs or use the samples bundled with the project.")
