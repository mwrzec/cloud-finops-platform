"""Module 2 - Cloud Cost Explorer"""
import pandas as pd
import plotly.express as px
import streamlit as st

from finops import analysis as A
from finops import floci_client as fc
from finops.ui import sidebar, badge, money

st.set_page_config(page_title="Cost Explorer", layout="wide")
sidebar()
st.title("Module 2 - Cloud Cost Explorer")

# ---- 1. test the real Floci Cost Explorer API first
with st.expander("Floci Cost Explorer API test (actual API response)", expanded=False):
    st.write("We call `ce.get_cost_and_usage` on Floci. Floci emulates the API but doesn't generate "
             "realistic billing records, so the result is shown here separately from the simulated data.")
    if st.button("Call get_cost_and_usage"):
        ok, resp = fc.try_call("ce", "get_cost_and_usage",
                               TimePeriod={"Start": "2026-06-01", "End": "2026-12-01"},
                               Granularity="MONTHLY", Metrics=["UnblendedCost"],
                               GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}])
        if ok:
            badge("live")
            st.json(resp)
            n = sum(len(r.get("Groups", [])) for r in resp.get("ResultsByTime", []))
            st.write(f"Groups returned: **{n}** → " + ("enough data" if n > 5 else "not enough real records, so we use the simulated dataset below"))
        else:
            st.error(resp)
        for op, kw in [("get_dimension_values", dict(TimePeriod={"Start": "2026-06-01", "End": "2026-12-01"}, Dimension="SERVICE")),
                       ("get_cost_forecast", dict(TimePeriod={"Start": "2026-12-19", "End": "2027-01-01"}, Metric="UNBLENDED_COST", Granularity="MONTHLY"))]:
            ok, r = fc.try_call("ce", op, **kw)
            if ok:
                st.write(f"`{op}`:", "OK")
            elif "UnknownOperation" in str(r):
                st.write(f"`{op}`: not supported by Floci (we use our own forecast on the Reports page)")
            else:
                st.write(f"`{op}`:", f"FAILED: {r}")

# ---- 2. simulated billing data
badge("simulated")
bill = A.billing()

c1, c2, c3 = st.columns(3)
dates = c1.date_input("Date range", (bill.date.min().date(), bill.date.max().date()),
                           min_value=bill.date.min().date(), max_value=bill.date.max().date())
if len(dates) != 2:
    st.stop()   # wait until the user picks both start and end date
start, end = dates
regions = c2.multiselect("Region", sorted(bill.region.unique()), default=sorted(bill.region.unique()))
depts = c3.multiselect("Department", sorted(bill.department.unique()), default=sorted(bill.department.unique()))
f = bill[(bill.date.dt.date >= start) & (bill.date.dt.date <= end) & bill.region.isin(regions) & bill.department.isin(depts)]

months = sorted(f.month.unique())
total = f.cost_usd.sum()
last = f[f.month == months[-1]].cost_usd.sum() if months else 0
prev = f[f.month == months[-2]].cost_usd.sum() if len(months) > 1 else 0
top = f.groupby("service").cost_usd.sum().sort_values(ascending=False)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total expenditure", money(total))
k2.metric(f"Last month ({months[-1] if months else '-'})", money(last), f"{(last / prev - 1) * 100:+.1f}%" if prev else None, delta_color="inverse")
k3.metric("Most expensive service", top.index[0] if len(top) else "-", money(top.iloc[0]) if len(top) else None, delta_color="off")
k4.metric("Avg daily cost", money(f.groupby("date").cost_usd.sum().mean() if len(f) else 0))

t1, t2, t3, t4, t5 = st.tabs(["Monthly", "Services", "Regions", "Daily trend & anomalies", "Compare periods"])
with t1:
    m = f.groupby(["month", "service"], as_index=False).cost_usd.sum()
    st.plotly_chart(px.bar(m, x="month", y="cost_usd", color="service", title="Monthly expenditure by service"), width="stretch")
    mt = f.groupby("month").cost_usd.sum()
    growth = mt.pct_change().mean() * 100
    st.write(f"Average month-over-month growth: **{growth:+.1f}%** → spending is " + ("**increasing**." if growth > 0 else "decreasing."))
with t2:
    s = top.reset_index()
    s["share_pct"] = (s.cost_usd / total * 100).round(1)
    st.plotly_chart(px.bar(s, x="cost_usd", y="service", orientation="h", title="Top expensive services"), width="stretch")
    st.dataframe(s.round(2), hide_index=True, width="stretch")
    if len(months) > 1:
        a = f[f.month == months[-2]].groupby("service").cost_usd.sum()
        b = f[f.month == months[-1]].groupby("service").cost_usd.sum()
        inc = (b - a).sort_values(ascending=False).round(2).reset_index(name="increase_usd")
        st.write(f"**Which services contribute most to the increase** ({months[-2]} → {months[-1]})")
        st.dataframe(inc, hide_index=True, width="stretch")
with t3:
    r = f.groupby("region", as_index=False).cost_usd.sum()
    st.plotly_chart(px.pie(r, names="region", values="cost_usd", title="Expenditure by region"), width="stretch")
with t4:
    d = f.groupby("date", as_index=False).cost_usd.sum()
    d["rolling_7d"] = d.cost_usd.rolling(7, min_periods=1).mean()
    d["anomaly"] = d.cost_usd > d.rolling_7d.shift(1) * 1.3   # bonus: simple anomaly detection
    fig = px.line(d, x="date", y=["cost_usd", "rolling_7d"], title="Daily cost trend")
    anom = d[d.anomaly]
    fig.add_scatter(x=anom.date, y=anom.cost_usd, mode="markers", marker=dict(color="red", size=10), name="anomaly")
    st.plotly_chart(fig, width="stretch")
    st.write(f"Days flagged (>30% above the 7-day average): **{len(anom)}**")
    st.dataframe(anom[["date", "cost_usd", "rolling_7d"]].round(2), hide_index=True)
with t5:
    a_m, b_m = st.columns(2)
    pa = a_m.selectbox("Period A", months, index=max(len(months) - 2, 0))
    pb = b_m.selectbox("Period B", months, index=len(months) - 1)
    comp = f[f.month.isin([pa, pb])].pivot_table(index="service", columns="month", values="cost_usd", aggfunc="sum").fillna(0)
    if pa in comp and pb in comp and pa != pb:
        comp["change_usd"] = comp[pb] - comp[pa]
        comp["change_pct"] = comp.change_usd / comp[pa].replace(0, pd.NA) * 100
    st.dataframe(comp.round(2), width="stretch")

st.download_button("Export cost analysis (CSV)", f.groupby(["month", "department", "service", "region"]).cost_usd.sum().round(2).reset_index().to_csv(index=False),
                   "cost_analysis_SIMULATED.csv", "text/csv")
