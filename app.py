"""
Intelligent Cloud FinOps Platform - Home page
Run with:  streamlit run app.py
"""
import plotly.express as px
import streamlit as st

from finops import analysis as A
from finops.ui import sidebar, badge, money

st.set_page_config(page_title="Cloud FinOps Platform", layout="wide")
sidebar()

st.title("Intelligent Cloud FinOps Platform")
st.caption("Cost visibility, budgeting and optimization for the company's AWS workloads (emulated locally with Floci)")

bill = A.billing()
month = A.latest_month(bill)
months = sorted(bill.month.unique())
prev = months[-2]
cur_total = bill[bill.month == month].cost_usd.sum()
prev_total = bill[bill.month == prev].cost_usd.sum()
recs = A.recommendations()
savings = recs[recs.counted].saving.sum()

badge("simulated")

c1, c2, c3, c4 = st.columns(4)
c1.metric(f"Spend {month}", money(cur_total), f"{(cur_total / prev_total - 1) * 100:+.1f}% vs {prev}", delta_color="inverse")
c2.metric("Monthly budget", money(A.ORG_BUDGET), f"{cur_total / A.ORG_BUDGET * 100:.0f}% used", delta_color="off")
c3.metric("Identified savings / month", money(savings), f"{savings / cur_total * 100:.1f}% of spend")
c4.metric("Annual run-rate", money(cur_total * 12))

target = cur_total * 0.15
if savings >= target:
    st.success(f"The recommendations ({money(savings)}/month) meet management's 15% reduction target ({money(target)}/month).")
else:
    st.error(f"Recommendations ({money(savings)}) do not reach the 15% target ({money(target)}).")

left, right = st.columns(2)
with left:
    monthly = bill.groupby("month", as_index=False).cost_usd.sum()
    fig = px.bar(monthly, x="month", y="cost_usd", title="Monthly spend vs $5,000 budget", text_auto=".0f")
    fig.add_hline(y=A.ORG_BUDGET, line_dash="dash", line_color="red", annotation_text="Budget")
    st.plotly_chart(fig, width="stretch")
with right:
    by_dept = bill[bill.month == month].groupby("department", as_index=False).cost_usd.sum()
    st.plotly_chart(px.pie(by_dept, names="department", values="cost_usd", hole=0.4,
                           title=f"Spend by department ({month})"), width="stretch")

st.subheader("Modules in this project")
st.markdown("""
We picked these **9 modules** from the brief (they line up with the final demo scenario):

| # | Module | Page |
|---|--------|------|
| 1 | Cloud Service Pricing Explorer | Pricing Explorer |
| 2 | Cloud Cost Explorer | Cost Explorer |
| 6 | Cloud Workload Simulator | Workload Simulator |
| 7 | Intelligent Cost Optimization Engine | Cost Optimizer |
| 8 | Cost Reporting and Visualization | Reports |
| 9 | Cloud Budget Management | Budget Management |
| 10 | Resource Utilization and Rightsizing | Resource Utilization |
| 12 | Infrastructure Scaling / Auto Scaling Cost Analysis | Scaling Analysis |
| 13 | Storage Lifecycle and Backup Optimization | Storage and Backup |

Use the sidebar to move between pages.
""")
