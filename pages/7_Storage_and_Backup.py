"""Module 13 - Storage Lifecycle and Backup Cost Optimization"""
import pandas as pd
import plotly.express as px
import streamlit as st

from finops import analysis as A
from finops import floci_client as fc
from finops import prices as P
from finops.data_gen import load
from finops.ui import sidebar, badge, money

st.set_page_config(page_title="Storage and Backup", layout="wide")
sidebar()
st.title("Module 13 - Storage Lifecycle & Backup Optimization")
badge("simulated")

tab1, tab2, tab3 = st.tabs(["S3 storage classes", "Lifecycle policy simulation", "Backup retention"])

# ------------------------------------------------------------------ scenario 1
with tab1:
    st.subheader("Scenario 1 - move data to the right storage class")
    s = A.storage_analysis()
    k1, k2, k3 = st.columns(3)
    k1.metric("Total stored", f"{s.size_gb.sum():,} GB")
    k2.metric("Current monthly cost", money(s.current_monthly_usd.sum()))
    k3.metric("Optimized monthly cost", money(s.optimized_monthly_usd.sum()),
              f"-{money(s.monthly_saving_usd.sum())}/month")
    st.dataframe(s[["category", "size_gb", "access_pattern", "avg_age_days", "gb_read_per_month", "current_class",
                    "suggested_class", "current_monthly_usd", "optimized_monthly_usd", "monthly_saving_usd"]],
                 hide_index=True, width="stretch")
    st.plotly_chart(px.bar(s.melt(id_vars="category", value_vars=["current_monthly_usd", "optimized_monthly_usd"]),
                           x="category", y="value", color="variable", barmode="group", title="Storage cost per category"),
                    width="stretch")

    st.markdown("**Cost of one category in every class** (storage + retrieval)")
    cat = st.selectbox("Category", s.category)
    r = s[s.category == cat].iloc[0]
    comp = pd.DataFrame([{"class": c, "storage": r.size_gb * p, "retrieval": r.gb_read_per_month * P.S3_RETRIEVAL[c]}
                         for c, p in P.S3_STORAGE.items()])
    comp["total"] = comp.storage + comp.retrieval
    st.plotly_chart(px.bar(comp, x="class", y=["storage", "retrieval"], title=f"{cat}: monthly cost by class"), width="stretch")
    st.caption("Glacier Flexible/Deep Archive take minutes to hours to restore and have minimum storage durations (90/180 days) - "
               "only use them where the business can accept that.")

# ------------------------------------------------------------------ scenario 2
with tab2:
    st.subheader("Scenario 2 - lifecycle rule over 12 months (with data growth)")
    c1, c2, c3 = st.columns(3)
    ia_days = c1.number_input("Move to Standard-IA after (days)", 30, 365, 30)
    gl_days = c2.number_input("Move to Glacier Flexible after (days)", 60, 730, 90)
    expire = c3.number_input("Delete after (days, 0 = never)", 0, 3650, 730)
    st.caption("Simulation: each month new data arrives in S3 Standard and ages through the tiers.")

    new_gb_per_month = float((load("storage_simulated.csv").eval("size_gb * monthly_growth_pct / 100")).sum())
    start_gb = float(s.size_gb.sum())
    rows = []
    for month in range(1, 13):
        # cohorts: initial data is "old", monthly cohorts are age (month - i) * 30 days
        cohorts = [(start_gb, 400 + month * 30)] + [(new_gb_per_month, (month - i) * 30) for i in range(1, month + 1)]
        no_rule = sum(gb for gb, _ in cohorts) * P.S3_STORAGE["S3 Standard"]
        with_rule = 0
        for gb, age in cohorts:
            if expire and age > expire:
                continue
            cls = "S3 Glacier Flexible Retrieval" if age >= gl_days else "S3 Standard-IA" if age >= ia_days else "S3 Standard"
            with_rule += gb * P.S3_STORAGE[cls]
        rows.append({"month": month, "No lifecycle rule": no_rule, "With lifecycle rule": with_rule})
    lc = pd.DataFrame(rows)
    st.plotly_chart(px.line(lc, x="month", y=["No lifecycle rule", "With lifecycle rule"], markers=True,
                            title="Monthly S3 cost over the next 12 months"), width="stretch")
    saved = (lc["No lifecycle rule"] - lc["With lifecycle rule"]).sum()
    st.metric("Saving over 12 months", money(saved))
    st.caption("Assumes the existing data is on average ~400 days old and growth from the dataset. Ignores transition request fees "
               "($0.01–0.05 per 1,000 objects).")

    with st.expander("Apply this lifecycle rule to a bucket in Floci"):
        if st.button("Create bucket + put lifecycle configuration"):
            fc.try_call("s3", "create_bucket", Bucket="finops-reports-archive")
            rule = {"ID": "finops-tiering", "Status": "Enabled", "Filter": {"Prefix": ""},
                    "Transitions": [{"Days": int(ia_days), "StorageClass": "STANDARD_IA"},
                                    {"Days": int(gl_days), "StorageClass": "GLACIER"}]}
            if expire:
                rule["Expiration"] = {"Days": int(expire)}
            ok, resp = fc.try_call("s3", "put_bucket_lifecycle_configuration", Bucket="finops-reports-archive",
                                   LifecycleConfiguration={"Rules": [rule]})
            st.write("put_bucket_lifecycle_configuration:", "OK" if ok else f"FAILED: {resp}")
            ok, resp = fc.try_call("s3", "get_bucket_lifecycle_configuration", Bucket="finops-reports-archive")
            if ok:
                badge("live")
                st.json(resp)

# ------------------------------------------------------------------ backups
with tab3:
    st.subheader("Scenario 3 - backup retention periods")
    b0 = load("backups_simulated.csv")
    st.dataframe(b0, hide_index=True, width="stretch")
    options = [7, 14, 30, 35, 60, 90]
    comp = []
    for ret in options:
        b = A.backup_analysis(ret)
        comp.append({"retention_days": ret, "storage_gb": b.new_gb.sum(), "monthly_cost": b.new_monthly_usd.sum()})
    comp = pd.DataFrame(comp)
    current = A.backup_analysis(999)
    st.plotly_chart(px.bar(comp, x="retention_days", y="monthly_cost", text_auto=".0f",
                           title="Backup storage cost by retention period (all resources)").update_xaxes(type="category"),
                    width="stretch")
    target = st.select_slider("Proposed retention (days)", options, value=35)
    b = A.backup_analysis(target)
    k1, k2, k3 = st.columns(3)
    k1.metric("Current backup cost", money(current.current_monthly_usd.sum()))
    k2.metric(f"With {target}-day retention", money(b.new_monthly_usd.sum()))
    k3.metric("Monthly saving", money(b.monthly_saving_usd.sum()))
    st.dataframe(b[["resource", "department", "retention_days", "new_retention_days", "current_gb", "new_gb",
                    "current_monthly_usd", "new_monthly_usd", "monthly_saving_usd"]], hide_index=True, width="stretch")
    st.caption(f"Model: one full copy + daily incremental changes for every retained day, warm storage at "
               f"{money(P.BACKUP_WARM_GB)}/GB-month. Check compliance requirements before shortening retention.")

    with st.expander("Check AWS Backup support in Floci"):
        if st.button("Create backup vault + plan"):
            ok, r = fc.try_call("backup", "create_backup_vault", BackupVaultName="finops-vault")
            if ok or "AlreadyExists" in str(r):
                st.write("create_backup_vault: OK")
            else:
                st.write("create_backup_vault:", f"FAILED: {r}")
            ok, r = fc.try_call("backup", "create_backup_plan", BackupPlan={"BackupPlanName": "daily-35d", "Rules": [{
                "RuleName": "daily", "TargetBackupVaultName": "finops-vault", "ScheduleExpression": "cron(0 3 * * ? *)",
                "Lifecycle": {"DeleteAfterDays": int(target)}}]})
            st.write("create_backup_plan:", "OK" if ok else f"FAILED: {r}")
            if ok:
                badge("live")
                st.json(r)
