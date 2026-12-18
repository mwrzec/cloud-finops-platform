"""Module 6 - Cloud Workload Simulator"""
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from finops import prices as P
from finops.ui import sidebar, badge, money

st.set_page_config(page_title="Workload Simulator", layout="wide")
sidebar()
st.title("Module 6 - Cloud Workload Simulator")
st.caption("How does the e-commerce platform's monthly cost change as customer requests grow?")
badge("static")

st.subheader("Assumptions")
c1, c2, c3, c4 = st.columns(4)
itype = c1.selectbox("Web instance type", list(P.EC2_ON_DEMAND), index=list(P.EC2_ON_DEMAND).index("m5.large"))
cap = c2.number_input("Requests one instance handles / month (millions)", 0.5, 20.0, 2.5, 0.5)
min_i = c3.number_input("Minimum instances (high availability)", 1, 10, 2)
kb = c4.number_input("Avg response size (KB)", 10, 2000, 60)
c5, c6, c7, c8 = st.columns(4)
s3_gb = c5.number_input("S3 storage per 1M requests (GB)", 0.0, 100.0, 8.0)
region = c6.selectbox("Region", list(P.REGION_FACTOR))
db_switch = c7.number_input("Upgrade DB above (M req/month)", 1, 100, 10)
dt_price = c8.number_input("Data transfer out $/GB", 0.0, 0.2, 0.09)

st.subheader("Monthly workload (edit the table)")
default = pd.DataFrame({
    "period": ["January", "February", "March", "April", "May", "June"],
    "monthly_requests_m": [1, 2, 5, 8, 15, 25],
})
wl = st.data_editor(default, num_rows="dynamic", width="stretch", hide_index=True)
scale = st.slider("What-if: multiply all workloads by", 0.5, 3.0, 1.0, 0.1)

f = P.REGION_FACTOR[region]


def level(m):
    return "Low" if m < 3 else "Medium" if m < 10 else "High" if m < 20 else "Very high"


rows = []
for r in wl.dropna().itertuples():
    req = r.monthly_requests_m * scale
    inst = max(min_i, math.ceil(req / cap))
    db = "db.t3.medium" if req < db_switch else "db.m5.large"
    ec2 = inst * P.EC2_ON_DEMAND[itype] * f * P.HOURS_PER_MONTH
    rds = P.RDS_ON_DEMAND[db] * f * P.HOURS_PER_MONTH * 2   # Multi-AZ = 2x
    lcu = max(1, req * 1e6 / P.HOURS_PER_MONTH / 25000)
    alb = (P.ALB_HOURLY + lcu * P.ALB_LCU_HOURLY) * P.HOURS_PER_MONTH
    s3 = req * s3_gb * P.S3_STORAGE["S3 Standard"]
    dt = req * 1e6 * kb / 1024 / 1024 * dt_price
    rows.append({"period": r.period, "requests_m": req, "workload": level(req), "instances": inst, "database": db,
                 "EC2": ec2, "RDS (Multi-AZ)": rds, "ALB": alb, "S3": s3, "Data transfer": dt})
res = pd.DataFrame(rows)
cost_cols = ["EC2", "RDS (Multi-AZ)", "ALB", "S3", "Data transfer"]
res["total"] = res[cost_cols].sum(axis=1)
res["cost_per_1M_req"] = res.total / res.requests_m

fig = go.Figure()
for c in cost_cols:
    fig.add_bar(x=res.period, y=res[c], name=c)
fig.add_scatter(x=res.period, y=res.requests_m, name="Requests (M)", yaxis="y2", mode="lines+markers", line=dict(color="black"))
fig.update_layout(barmode="stack", title="Workload growth vs monthly cost",
                  yaxis=dict(title="USD / month"), yaxis2=dict(title="Requests (M)", overlaying="y", side="right"))
st.plotly_chart(fig, width="stretch")

st.dataframe(res.round(2), hide_index=True, width="stretch")

st.subheader("Low vs medium vs high")
by_level = res.groupby("workload", sort=False).agg(avg_requests_m=("requests_m", "mean"), avg_instances=("instances", "mean"),
                                                   avg_monthly_cost=("total", "mean")).round(2)
st.dataframe(by_level, width="stretch")
if len(res) >= 2:
    first, last = res.iloc[0], res.iloc[-1]
    st.write(f"Requests grow **{last.requests_m / first.requests_m:.0f}x** ({first.period} → {last.period}) "
             f"but cost grows only **{last.total / first.total:.1f}x**, because the fixed parts (minimum instances, database, ALB) "
             f"are shared. Cost per million requests falls from {money(first.cost_per_1M_req)} to {money(last.cost_per_1M_req)}.")

with st.expander("Assumptions used"):
    st.markdown(f"""
- Pricing source: static On-Demand table (`finops/prices.py`), region factor {f} for **{region}**
- {P.HOURS_PER_MONTH} hours per month, instances run 24/7
- One **{itype}** handles {cap}M requests/month at ~60% CPU; minimum {min_i} instances for availability
- RDS runs Multi-AZ (2× instance price); upgraded to db.m5.large above {db_switch}M requests
- 1 ALB LCU ≈ 25,000 requests/hour; data transfer {money(dt_price)}/GB for {kb} KB average responses
- Excludes: taxes, support plans, EBS, CloudFront, free tier
""")
