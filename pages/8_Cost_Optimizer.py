"""Module 7 - Intelligent Cost Optimization Engine"""
import plotly.express as px
import pandas as pd
import streamlit as st

from finops import analysis as A
from finops.ui import sidebar, badge, money

st.set_page_config(page_title="Cost Optimizer", layout="wide")
sidebar()
st.title("Module 7 - Intelligent Cost Optimization Engine")
badge("simulated")
st.caption("Rule-based engine that combines the utilization, billing, storage, backup and scaling modules.")

bill = A.billing()
month = A.latest_month(bill)
current = bill[bill.month == month].cost_usd.sum()
recs = A.recommendations()

with st.expander("Optimization rules"):
    st.table(recs[["rule", "category", "risk"]].set_index("rule"))

st.subheader("Choose which recommendations to apply")
selected = []
for r in recs.itertuples():
    label = f"**#{r.priority} {r.rule}** - {money(r.saving)}/month  ·  risk: {r.risk}"
    if not r.counted:
        label += "  ·  _(not added to total - overlaps / no direct saving)_"
    if st.checkbox(label, value=bool(r.counted), key=f"rec{r.priority}"):
        selected.append(r.priority)
    st.caption(f"Finding: {r.finding}  →  {r.recommendation}")

chosen = recs[recs.priority.isin(selected)]
saving = chosen.saving.sum()
optimized = current - saving
target = current * 0.15

st.subheader("Original vs optimized")
k1, k2, k3, k4 = st.columns(4)
k1.metric(f"Current monthly spend ({month})", money(current))
k2.metric("Optimized monthly spend", money(optimized), f"-{saving / current * 100:.1f}%")
k3.metric("Annual saving", money(saving * 12))
k4.metric("vs $5,000 budget", money(optimized - A.ORG_BUDGET), "over" if optimized > A.ORG_BUDGET else "under",
          delta_color="inverse" if optimized > A.ORG_BUDGET else "normal")

if saving >= target:
    st.success(f"15% target reached: {money(saving)} ≥ {money(target)}")
else:
    st.error(f"Short of the 15% target by {money(target - saving)}")

c1, c2 = st.columns(2)
with c1:
    compare = pd.DataFrame({"": ["Current", "Optimized", "15% target", "Budget"],
                            "usd_per_month": [current, optimized, current * 0.85, A.ORG_BUDGET]})
    st.plotly_chart(px.bar(compare, x="", y="usd_per_month", text_auto=".0f", title="Current vs optimized spend"),
                    width="stretch")
with c2:
    st.plotly_chart(px.bar(recs, x="saving", y="rule", orientation="h", title="Savings by recommendation"),
                    width="stretch")

st.dataframe(recs.rename(columns={"saving": "monthly_saving_usd"}), hide_index=True, width="stretch")
st.download_button("Download recommendations (CSV)", recs.to_csv(index=False), "recommendations.csv", "text/csv")

st.info("All savings are hypothetical estimates. Each change has to be checked for performance and availability impact "
        "(load test, peak traffic, failover) before it is rolled out. Even after the savings, spend is still above $5,000, "
        "so budgets should also be revisited with management.")
