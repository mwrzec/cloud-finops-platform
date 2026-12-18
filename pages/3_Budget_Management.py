"""Module 9 - Cloud Budget Management"""
import plotly.express as px
import streamlit as st

from finops import analysis as A
from finops import floci_client as fc
from finops.ui import sidebar, badge, money

st.set_page_config(page_title="Budget Management", layout="wide")
sidebar()
st.title("Module 9 - Cloud Budget Management")

bill = A.billing()
months = sorted(bill.month.unique())
month = st.selectbox("Month", months, index=len(months) - 1)

st.subheader("Departmental monthly budgets")
cols = st.columns(len(A.DEPT_BUDGETS))
budgets = {d: cols[i].number_input(d, value=b, step=100, min_value=0) for i, (d, b) in enumerate(A.DEPT_BUDGETS.items())}
org_budget = st.number_input("Organization-wide monthly budget ($)", value=A.ORG_BUDGET, step=500)

# ---- Floci Budgets API
with st.expander("Create these budgets in Floci (AWS Budgets API)"):
    st.caption(f"Uses `budgets.create_budget` with 50% / 80% / 100% notifications on account {fc.ACCOUNT_ID}.")
    if st.button("Create / update budgets in Floci"):
        for dept, amount in budgets.items():
            name = f"{dept.replace(' ', '')}-Monthly"
            fc.try_call("budgets", "delete_budget", AccountId=fc.ACCOUNT_ID, BudgetName=name)
            ok, resp = fc.try_call("budgets", "create_budget", AccountId=fc.ACCOUNT_ID,
                Budget={"BudgetName": name, "BudgetLimit": {"Amount": str(amount), "Unit": "USD"},
                        "TimeUnit": "MONTHLY", "BudgetType": "COST",
                        "CostFilters": {"TagKeyValue": [f"user:Department${dept}"]}},
                NotificationsWithSubscribers=[{
                    "Notification": {"NotificationType": "ACTUAL", "ComparisonOperator": "GREATER_THAN",
                                     "Threshold": t, "ThresholdType": "PERCENTAGE"},
                    "Subscribers": [{"SubscriptionType": "EMAIL", "Address": "finops-team@example.com"}]}
                    for t in (50.0, 80.0, 100.0)])
            st.write(f"{name}: " + ("created" if ok else f"FAILED: {resp}"))
    if st.button("List budgets from Floci"):
        ok, resp = fc.try_call("budgets", "describe_budgets", AccountId=fc.ACCOUNT_ID)
        if ok:
            badge("live")
            st.json(resp)
        else:
            st.error(resp)

# ---- monitoring against simulated spend
badge("simulated")
st.caption("Spend comes from the simulated billing dataset (Floci budgets don't track real spend).")
tbl = A.budget_table(bill, month, budgets)
total_spent = tbl.spent_usd.sum()

k1, k2, k3 = st.columns(3)
k1.metric("Organization spend", money(total_spent), f"{total_spent / org_budget * 100:.0f}% of {money(org_budget)}", delta_color="off")
k2.metric("Departments over budget", int((tbl.status == "Budget exceeded").sum()))
k3.metric("Departments in warning", int((tbl.status == "Warning").sum()))

fig = px.bar(tbl, x="department", y=["budget_usd", "spent_usd"], barmode="group",
             title=f"Budget vs actual (simulated) - {month}")
st.plotly_chart(fig, width="stretch")

st.dataframe(tbl, hide_index=True, width="stretch")

st.write("**Thresholds:** below 80% = Normal, 80% = Warning, 100% = Budget reached, above 100% = Budget exceeded")

st.subheader("Budget warnings")
for r in tbl.itertuples():
    if r.status == "Budget exceeded":
        st.error(f"**{r.department}** exceeded its budget by {money(-r.remaining_usd)} ({r.utilization_pct}%).")
    elif r.status in ("Warning", "Budget reached"):
        st.warning(f"**{r.department}** is at {r.utilization_pct}% of its budget.")
if total_spent > org_budget:
    st.error(f"Organization total {money(total_spent)} is over the {money(org_budget)} company budget by {money(total_spent - org_budget)}.")

# how budget use changed over the months
st.subheader("Budget utilization trend")
hist = bill.groupby(["month", "department"], as_index=False).cost_usd.sum()
hist["budget"] = hist.department.map(budgets)
hist["utilization_pct"] = hist.cost_usd / hist.budget * 100
fig2 = px.line(hist, x="month", y="utilization_pct", color="department", markers=True)
fig2.add_hline(y=100, line_dash="dash", line_color="red")
st.plotly_chart(fig2, width="stretch")
