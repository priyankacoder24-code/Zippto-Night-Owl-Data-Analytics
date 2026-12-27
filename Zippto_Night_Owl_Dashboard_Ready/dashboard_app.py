
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path

st.set_page_config(page_title="Zippto Night Owl | Analytics", page_icon="🌙", layout="wide")

# Theme
st.markdown("""
<style>
    .stApp {background: #0b1020; color: #eef2ff;}
    [data-testid="stMetric"] {background: linear-gradient(135deg,#171f38,#202b4b); padding: 18px; border: 1px solid #344269; border-radius: 14px;}
    [data-testid="stMetricLabel"] {color:#aebce0;}
    [data-testid="stMetricValue"] {color:#ffffff;}
    h1,h2,h3 {color:#f4f6ff;}
    .subtitle {color:#aebce0; font-size:1rem;}
    .insight {background:#172440; border-left:4px solid #8b7cff; padding:14px 18px; border-radius:8px; margin:8px 0 16px;}
    div[data-testid="stTabs"] button {font-weight:600;}
</style>
""", unsafe_allow_html=True)

ROOT = Path(__file__).resolve().parent
SEARCH_ROOTS = [ROOT, ROOT/"outputs", ROOT/"data", ROOT/"data"/"processed", ROOT/"data"/"raw"]

def find_csv(filename):
    for folder in SEARCH_ROOTS:
        p = folder / filename
        if p.exists():
            try:
                return pd.read_csv(p)
            except Exception:
                pass
    # Also search nested folders
    for folder in [ROOT/"outputs", ROOT/"data"]:
        if folder.exists():
            matches = list(folder.rglob(filename))
            if matches:
                try:
                    return pd.read_csv(matches[0])
                except Exception:
                    pass
    return pd.DataFrame()

def first_existing(*names):
    for n in names:
        df = find_csv(n)
        if not df.empty:
            return df
    return pd.DataFrame()

def money(x):
    return f"₹{x:,.2f}"

st.title("🌙 Zippto Night Owl")
st.markdown('<div class="subtitle">Data Analytics Dashboard · Night-time delivery performance, customer behaviour & profitability</div>', unsafe_allow_html=True)
st.caption("Project analytics | Prepared by Priyanka Yadav")

# Verified aggregate project findings
night_share = 16.89
night_aov, day_aov = 475.08, 575.30
night_ontime, day_ontime = 80.31, 66.58
night_contribution, day_contribution = -21.52, 97.17
repeat_rate = 85.72
night_refund, day_refund = 2.72, 1.81
free_delivery_lift = 14.85
delivered_orders = 316981

# Optional project output files
city_df = first_existing("city_net_gmv_ranking.csv", "city_net_gmv.csv")
night_city_df = first_existing("city_night_contribution.csv")
refund_df = first_existing("refund_fact.csv")
customer_df = first_existing("night_customer_summary.csv")
experiment_df = first_existing("experiment_summary.csv")
clean_df = first_existing("cleaning_summary.csv", "cleaning_summary.xlsx")

tabs = st.tabs(["Executive Overview", "Night vs Day", "City Profitability", "Customers & Refunds", "Experiment"])

with tabs[0]:
    st.subheader("Executive Overview")
    st.markdown('<div class="insight">The analysis covers 316,981 delivered orders. Night orders represent 16.89% of delivered volume. Night delivery has a stronger on-time rate, but lower average order value and negative contribution per order.</div>', unsafe_allow_html=True)
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Delivered orders", f"{delivered_orders:,}")
    c2.metric("Night order share", f"{night_share:.2f}%")
    c3.metric("Night AOV", money(night_aov))
    c4.metric("Day AOV", money(day_aov))
    c5,c6,c7,c8 = st.columns(4)
    c5.metric("Night on-time rate", f"{night_ontime:.2f}%")
    c6.metric("Day on-time rate", f"{day_ontime:.2f}%")
    c7.metric("Night contribution / order", money(night_contribution))
    c8.metric("Day contribution / order", money(day_contribution))
    comp = pd.DataFrame({
        "Metric":["Average order value","On-time rate","Contribution per order","Refund rate"],
        "Night":[night_aov,night_ontime,night_contribution,night_refund],
        "Day":[day_aov,day_ontime,day_contribution,day_refund]
    })
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Night", x=comp["Metric"], y=comp["Night"]))
    fig.add_trace(go.Bar(name="Day", x=comp["Metric"], y=comp["Day"]))
    fig.update_layout(barmode="group", template="plotly_dark", title="Night vs Day — key operating metrics", height=420)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Metrics use the project's consolidated analysis results. Refund rates are percentages; other measures retain their native units.")
    st.markdown('<div class="insight"><b>Business takeaway:</b> Night operations show better on-time performance, but profitability needs attention because contribution per order is negative.</div>', unsafe_allow_html=True)

with tabs[1]:
    st.subheader("Night vs Day Analysis")
    left,right = st.columns(2)
    with left:
        fig = px.bar(pd.DataFrame({"Period":["Night","Day"],"AOV":[night_aov,day_aov]}), x="Period", y="AOV", color="Period", title="Average Order Value (₹)", template="plotly_dark")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        fig = px.bar(pd.DataFrame({"Period":["Night","Day"],"On-time rate":[night_ontime,day_ontime]}), x="Period", y="On-time rate", color="Period", title="On-time delivery rate (%)", template="plotly_dark")
        st.plotly_chart(fig, use_container_width=True)
    fig = px.bar(pd.DataFrame({"Period":["Night","Day"],"Contribution/order":[night_contribution,day_contribution]}), x="Period", y="Contribution/order", color="Period", title="Contribution per order (₹)", template="plotly_dark")
    fig.add_hline(y=0, line_dash="dash", line_color="white")
    st.plotly_chart(fig, use_container_width=True)
    st.markdown('<div class="insight">Night AOV is ₹100.22 lower than day AOV. Night on-time rate is 13.73 percentage points higher, while contribution per order is ₹118.69 lower.</div>', unsafe_allow_html=True)

with tabs[2]:
    st.subheader("City-wise Profitability")
    if not city_df.empty:
        st.write("City net GMV ranking — loaded from the project output file.")
        st.dataframe(city_df, use_container_width=True, hide_index=True)
        numeric_cols = city_df.select_dtypes(include="number").columns.tolist()
        text_cols = city_df.select_dtypes(exclude="number").columns.tolist()
        if numeric_cols and text_cols:
            fig = px.bar(city_df, x=text_cols[0], y=numeric_cols[0], title="City-wise net GMV", template="plotly_dark")
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("City ranking chart will populate automatically when city_net_gmv_ranking.csv is placed in this app folder or its outputs/ folder.")
    if not night_city_df.empty:
        st.write("Night contribution by city — project output")
        st.dataframe(night_city_df, use_container_width=True, hide_index=True)
    st.markdown('<div class="insight"><b>Finding from the completed analysis:</b> Hyderabad was identified as the weakest city in the project’s city-level profitability review. Use the detailed city output files to inspect the underlying ranking and contribution values.</div>', unsafe_allow_html=True)

with tabs[3]:
    st.subheader("Customer Behaviour & Refunds")
    a,b,c = st.columns(3)
    a.metric("Night repeat customer rate", f"{repeat_rate:.2f}%")
    b.metric("Night refund rate", f"{night_refund:.2f}%")
    c.metric("Day refund rate", f"{day_refund:.2f}%")
    fig = px.bar(pd.DataFrame({"Period":["Night","Day"],"Refund rate (%)":[night_refund,day_refund]}), x="Period", y="Refund rate (%)", color="Period", title="Refund rate comparison", template="plotly_dark")
    st.plotly_chart(fig, use_container_width=True)
    if not customer_df.empty:
        st.write("Customer summary data")
        st.dataframe(customer_df, use_container_width=True, hide_index=True)
    if not refund_df.empty:
        st.write("Refund detail data")
        st.dataframe(refund_df.head(100), use_container_width=True, hide_index=True)
    st.markdown('<div class="insight">The repeat customer rate in the night segment is 85.72%. The night refund rate (2.72%) is higher than the day refund rate (1.81%), so refund drivers should be monitored.</div>', unsafe_allow_html=True)

with tabs[4]:
    st.subheader("Experiment Analysis")
    st.metric("Free-delivery experiment lift", f"+{free_delivery_lift:.2f}%")
    st.markdown('<div class="insight">The project analysis reports a +14.85% lift associated with free delivery. Validate the experiment population, assignment balance and outcome definition before treating the lift as a causal business impact.</div>', unsafe_allow_html=True)
    if not experiment_df.empty:
        st.write("Experiment summary — loaded from project output")
        st.dataframe(experiment_df, use_container_width=True, hide_index=True)
        numeric_cols = experiment_df.select_dtypes(include="number").columns.tolist()
        text_cols = experiment_df.select_dtypes(exclude="number").columns.tolist()
        if numeric_cols and text_cols:
            fig = px.bar(experiment_df, x=text_cols[0], y=numeric_cols[0], title="Experiment summary", template="plotly_dark")
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Detailed experiment chart will populate when experiment_summary.csv is placed in this app folder or outputs/.")

st.divider()
with st.expander("Data & methodology notes"):
    st.write("This dashboard uses the consolidated project findings supplied with the Zippto Night Owl analysis. Where detailed CSV outputs are available beside the app or in outputs/, the City, Customer and Experiment tabs load them automatically.")
    st.write("Reported data-cleaning summary: 340,249 raw rows; 3,702 duplicates removed; 316,981 delivered orders. The source project also notes 102,224 UTC timestamp rows.")
    st.write("The dashboard is an interactive Streamlit app, not a native Power BI .pbix file. It should be run with the project's CSV outputs in the same folder structure.")
st.caption("Zippto Night Owl · Data Analytics Project")
