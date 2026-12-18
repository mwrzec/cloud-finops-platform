"""Module 1 - Cloud Service Pricing Explorer"""
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from finops import floci_client as fc
from finops import prices as P
from finops.ui import sidebar, badge
from finops.data_gen import DATA_DIR

st.set_page_config(page_title="Pricing Explorer", layout="wide")
sidebar()
st.title("Module 1 - Cloud Service Pricing Explorer")
st.caption("Retrieves prices from the Floci Pricing API (boto3 `pricing` client). Falls back to a static table if Floci returns nothing.")

c1, c2, c3 = st.columns(3)
service = c1.selectbox("Service", list(P.SERVICE_CODES.keys()))
region = c2.selectbox("Region", list(P.REGION_NAMES.keys()))
os_name = c3.selectbox("Operating system (EC2)", ["Linux", "Windows"], disabled=service != "EC2")

with st.expander("Which Pricing API operations does our Floci version support?"):
    if st.button("Test Pricing API"):
        ok, resp = fc.try_call("pricing", "describe_services", MaxResults=20)
        st.write("`describe_services`:", "OK" if ok else "FAILED: " + str(resp))
        if ok:
            st.json(resp)
        ok2, resp2 = fc.try_call("pricing", "get_attribute_values", ServiceCode="AmazonEC2", AttributeName="instanceType", MaxResults=20)
        st.write("`get_attribute_values`:", "OK" if ok2 else "FAILED: " + str(resp2))

filters = {"location": P.REGION_NAMES[region]}
if service == "EC2":
    filters.update({"operatingSystem": os_name, "tenancy": "Shared"})

if st.button("Get prices", type="primary") or "price_rows" not in st.session_state:
    ok, rows = fc.get_products(P.SERVICE_CODES[service], filters)
    if ok and rows:
        st.session_state.price_rows = (pd.DataFrame(rows), "live", service, region)
    else:
        if not ok:
            st.session_state.price_err = rows
        st.session_state.price_rows = (pd.DataFrame(P.fallback_prices(service, region)), "static", service, region)

df, source, svc, reg = st.session_state.price_rows
if (svc, reg) != (service, region):
    st.info("Press **Get prices** to load the selected service/region.")
badge(source)
if source == "static" and st.session_state.get("price_err"):
    st.caption(f"Floci response: {st.session_state.price_err}")

st.subheader(f"{svc} prices - {reg}")
search = st.text_input("Filter rows (e.g. t3, Standard, Reserved)")
view = df
if search:
    view = df[df.astype(str).apply(lambda r: r.str.contains(search, case=False)).any(axis=1)]
st.dataframe(view, width="stretch", hide_index=True)

if "price_usd" in view and len(view) > 1:
    label = "item" if "item" in view else "instanceType"
    chart = view.copy()
    if "pricing_model" in chart:
        st.plotly_chart(px.bar(chart, x=label, y="price_usd", color="pricing_model", barmode="group",
                               title="Price comparison"), width="stretch")
    else:
        st.plotly_chart(px.bar(chart, x=label, y="price_usd", title="Price comparison"), width="stretch")

# store retrieved prices for later analysis (task: "Store retrieved pricing information")
c1, c2 = st.columns(2)
if c1.button("Save to data/pricing_history.csv"):
    out = df.copy()
    out["service"], out["region"], out["source"] = svc, reg, source.upper()
    out["retrieved_at"] = datetime.now().isoformat(timespec="seconds")
    path = DATA_DIR / "pricing_history.csv"
    out.to_csv(path, mode="a", header=not path.exists(), index=False)
    st.success(f"Saved {len(out)} rows")
c2.download_button("Download CSV", df.to_csv(index=False), f"prices_{svc}_{reg}.csv", "text/csv")
