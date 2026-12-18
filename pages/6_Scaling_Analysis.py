"""Module 12 - Infrastructure Scaling and Auto Scaling Cost Analysis"""
import plotly.graph_objects as go
import streamlit as st

from finops import analysis as A
from finops import floci_client as fc
from finops import prices as P
from finops.ui import sidebar, badge, money

st.set_page_config(page_title="Scaling Analysis", layout="wide")
sidebar()
st.title("Module 12 - Fixed vs Auto Scaling Cost Analysis")
st.caption("E-commerce web tier during a month with promotional campaigns (hourly simulation, 30 days).")
badge("simulated")

st.subheader("Workload")
c1, c2, c3, c4 = st.columns(4)
base = c1.number_input("Night-time requests / hour", 1000, 500000, 40000, 5000)
peak = c2.number_input("Daytime peak requests / hour", 1000, 1000000, 160000, 10000)
promo = c3.slider("Promotion traffic multiplier", 1.0, 4.0, 2.0, 0.1)
promo_days = c4.multiselect("Promotion days", list(range(1, 31)), default=[10, 11, 24, 25, 26])

st.subheader("Infrastructure")
d1, d2, d3, d4, d5 = st.columns(5)
itype = d1.selectbox("Instance type", list(P.EC2_ON_DEMAND), index=list(P.EC2_ON_DEMAND).index("m5.large"))
capacity = d2.number_input("Requests / hour per instance", 1000, 500000, 40000, 5000)
min_i = d3.number_input("ASG minimum", 1, 20, 2)
max_i = d4.number_input("ASG maximum", 1, 50, 8)
buffer = d5.slider("Headroom buffer %", 0, 50, 20)
fixed = st.number_input("Fixed fleet size (0 = size for peak, capped at max)", 0, 50, 0)

demand = A.demand_profile(base_rph=base, peak_rph=peak, promo_days=tuple(promo_days), promo_mult=promo)
d, r = A.scaling_comparison(demand, capacity, itype, min_i, max_i, buffer, fixed or None)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Fixed infrastructure", money(r["fixed_cost"]), f"{r['fixed_instances']} instances 24/7", delta_color="off")
k2.metric("Auto scaling", money(r["auto_cost"]), f"avg {r['avg_auto_instances']:.1f} instances", delta_color="off")
k3.metric("Monthly saving", money(r["saving"]), f"{r['saving'] / r['fixed_cost'] * 100:.0f}%")
k4.metric("Hours demand > capacity", r["hours_capped"], help="Hours where even the max ASG size is below the requirement")
st.caption(f"Both include the load balancer: {money(r['alb_cost'])} (ALB hours + LCUs).")

fig = go.Figure()
fig.add_scatter(x=d.hour / 24 + 1, y=d.needed, name="Instances needed", line=dict(color="gray", dash="dot"))
fig.add_scatter(x=d.hour / 24 + 1, y=d.auto_instances, name="Auto scaling", line=dict(shape="hv", color="green"))
fig.add_scatter(x=d.hour / 24 + 1, y=d.fixed_instances, name="Fixed", line=dict(color="red"))
fig.update_layout(title="Instances over the month", xaxis_title="Day", yaxis_title="Instances")
st.plotly_chart(fig, width="stretch")

st.plotly_chart(go.Figure(go.Scatter(x=d.hour / 24 + 1, y=d.requests_per_hour, fill="tozeroy")).update_layout(
    title="Simulated demand (requests / hour)", xaxis_title="Day"), width="stretch")

st.subheader("Required instances per workload level")
lv = d.assign(level=d.requests_per_hour.apply(lambda x: "Low" if x < 60000 else "Medium" if x < 120000 else "High" if x < 200000 else "Very high"))
st.dataframe(lv.groupby("level").agg(hours=("hour", "count"), avg_requests=("requests_per_hour", "mean"),
                                     instances_needed=("needed", "max")).round(0), width="stretch")

if r["hours_capped"]:
    st.warning(f"During {r['hours_capped']} hours the ASG max ({max_i}) is lower than the instances needed → raise the max for promotion days.")

with st.expander("Create this Auto Scaling group in Floci"):
    if st.button("Create launch template + ASG"):
        ok1, r1 = fc.try_call("ec2", "create_launch_template", LaunchTemplateName="ecommerce-web",
                              LaunchTemplateData={"ImageId": "ami-12345678", "InstanceType": itype})
        st.write("create_launch_template:", "OK" if ok1 else f"FAILED: {r1}")
        ok2, r2 = fc.try_call("autoscaling", "create_auto_scaling_group", AutoScalingGroupName="ecommerce-web-asg",
                              LaunchTemplate={"LaunchTemplateName": "ecommerce-web"}, MinSize=int(min_i),
                              MaxSize=int(max_i), DesiredCapacity=int(min_i), AvailabilityZones=["us-east-1a", "us-east-1b"],
                              Tags=[{"Key": "Department", "Value": "E-commerce", "PropagateAtLaunch": True}])
        st.write("create_auto_scaling_group:", "OK" if ok2 else f"FAILED: {r2}")
        ok3, r3 = fc.try_call("autoscaling", "describe_auto_scaling_groups", AutoScalingGroupNames=["ecommerce-web-asg"])
        if ok3:
            badge("live")
            st.json(r3)

st.info("Auto scaling needs a health check, warm-up time and a scaling policy (e.g. target 60% CPU). "
        "The buffer above accounts for scale-out lag.")
