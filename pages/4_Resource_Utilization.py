"""Module 10 - Resource Utilization and Rightsizing Analysis"""
from datetime import datetime, timedelta

import plotly.express as px
import streamlit as st

from finops import analysis as A
from finops import floci_client as fc
from finops.data_gen import load
from finops.ui import sidebar, badge, money

st.set_page_config(page_title="Resource Utilization", layout="wide")
sidebar()
st.title("Module 10 - Resource Utilization & Rightsizing")
badge("simulated")
st.caption("CPU / memory / network data is generated (30 days, daily). Optionally pushed to Floci CloudWatch below.")

util = load("ec2_utilization_simulated.csv")

with st.expander("Push the simulated CPU metrics into Floci CloudWatch and read them back"):
    if st.button("Push + read back"):
        cw = fc.get_client("cloudwatch")
        try:
            base = datetime.utcnow() - timedelta(days=1)
            for iid, g in util.groupby("instance_id"):
                cw.put_metric_data(Namespace="FinOps/Simulated", MetricData=[{
                    "MetricName": "CPUUtilization", "Dimensions": [{"Name": "InstanceId", "Value": iid}],
                    "Timestamp": base + timedelta(minutes=i), "Value": float(v), "Unit": "Percent"}
                    for i, v in enumerate(g.cpu_avg_pct.tail(20))])
            resp = cw.get_metric_statistics(Namespace="FinOps/Simulated", MetricName="CPUUtilization",
                                            Dimensions=[{"Name": "InstanceId", "Value": "i-0a01"}],
                                            StartTime=base - timedelta(hours=1), EndTime=datetime.utcnow(),
                                            Period=3600, Statistics=["Average", "Maximum"])
            badge("live")
            st.write("Read back from Floci for i-0a01 (values are our simulated metrics):")
            st.json(resp.get("Datapoints", []), expanded=False)
        except Exception as e:
            st.error(f"CloudWatch call failed: {e}")

st.subheader("Rules")
c1, c2, c3, c4 = st.columns(4)
cpu_low = c1.slider("Avg CPU below (%)", 5, 60, 30)
peak = c2.slider("p95 CPU below (%)", 20, 90, 60)
mem = c3.slider("Avg memory below (%)", 20, 90, 60)
idle = c4.slider("Idle if avg CPU below (%)", 1, 15, 5)
st.caption("We never flag an instance on CPU alone: peak CPU, memory and network traffic must also be low.")

rs = A.rightsizing(cpu_low, peak, mem, idle)
k1, k2, k3 = st.columns(3)
k1.metric("Instances analysed", len(rs))
k2.metric("Rightsizing opportunities", int((rs.monthly_saving_usd > 0).sum()))
k3.metric("Potential monthly saving", money(rs.monthly_saving_usd.sum()), f"{money(rs.monthly_saving_usd.sum() * 12)} / year", delta_color="off")

fig = px.scatter(rs, x="cpu_avg", y="mem_avg", size="monthly_usd", color="recommendation", hover_name="name",
                 title="Avg CPU vs memory (bubble size = monthly cost)", labels={"cpu_avg": "Avg CPU %", "mem_avg": "Avg memory %"})
fig.add_vline(x=cpu_low, line_dash="dash")
fig.add_hline(y=mem, line_dash="dash")
st.plotly_chart(fig, width="stretch")

st.dataframe(rs[["name", "department", "environment", "instance_type", "cpu_avg", "cpu_p95", "mem_avg", "net_avg",
                 "monthly_usd", "recommendation", "monthly_saving_usd", "reason"]],
             hide_index=True, width="stretch")

st.subheader("Utilization over time")
pick = st.multiselect("Instances", rs.name.tolist(), default=["dev-build-01", "web-01", "reporting-01"])
metric = st.radio("Metric", ["cpu_avg_pct", "cpu_max_pct", "mem_avg_pct", "network_mbps"], horizontal=True)
st.plotly_chart(px.line(util[util.name.isin(pick)], x="date", y=metric, color="name"), width="stretch")

st.info("Recommendations are hypothetical: load-test the smaller size and check workload peaks before changing production.")
