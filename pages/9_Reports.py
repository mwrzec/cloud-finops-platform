"""Module 8 - Cost Reporting and Visualization"""
from datetime import date

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from finops import analysis as A
from finops.ui import sidebar, badge, money

st.set_page_config(page_title="Reports", layout="wide")
sidebar()
st.title("Module 8 - Management Cost Report")
badge("simulated")

bill = A.billing()
months = sorted(bill.month.unique())
month = st.selectbox("Report month", months, index=len(months) - 1)
cur = bill[bill.month == month]
total = cur.cost_usd.sum()
recs = A.recommendations()
counted = recs[recs.counted]
saving = counted.saving.sum()
budgets = A.budget_table(bill, month)

# bonus: forecast next 3 months with linear regression on monthly totals
monthly = bill.groupby("month").cost_usd.sum()
x = np.arange(len(monthly))
slope, intercept = np.polyfit(x, monthly.values, 1)
future = [pd.Period(months[-1], "M") + i for i in range(1, 4)]
forecast = pd.DataFrame({"month": [str(p) for p in future],
                         "forecast_usd": [slope * (len(monthly) - 1 + i) + intercept for i in range(1, 4)]})

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Monthly expenditure", money(total))
k2.metric("Annual estimate", money(total * 12))
k3.metric("Budget utilization", f"{total / A.ORG_BUDGET * 100:.0f}%")
k4.metric("Estimated savings / month", money(saving), f"{saving / total * 100:.1f}%")
k5.metric(f"Forecast {forecast.month[2]}", money(forecast.forecast_usd[2]), help="Linear trend, no optimization applied")

c1, c2 = st.columns(2)
c1.plotly_chart(px.bar(cur.groupby("service", as_index=False).cost_usd.sum().sort_values("cost_usd"),
                       x="cost_usd", y="service", orientation="h", title="Service-level cost"), width="stretch")
c2.plotly_chart(px.pie(cur.groupby("region", as_index=False).cost_usd.sum(), names="region", values="cost_usd",
                       title="Regional expenditure"), width="stretch")
c3, c4 = st.columns(2)
c3.plotly_chart(px.bar(budgets, x="department", y=["budget_usd", "spent_usd"], barmode="group",
                       title="Department spend vs budget"), width="stretch")
trend = monthly.reset_index().rename(columns={"cost_usd": "actual_usd"}).merge(forecast, how="outer", on="month")
c4.plotly_chart(px.line(trend, x="month", y=["actual_usd", "forecast_usd"], markers=True, title="Cost trend + 3-month forecast"),
                width="stretch")

st.subheader("Budget status")
st.dataframe(budgets, hide_index=True, width="stretch")
st.subheader("Top optimization recommendations")
st.dataframe(recs[["priority", "rule", "recommendation", "saving", "risk", "counted"]], hide_index=True, width="stretch")

conclusion = (f"Spend in {month} was {money(total)}, {total / A.ORG_BUDGET * 100:.0f}% of the {money(A.ORG_BUDGET)} budget, "
              f"and has grown every month. The engine found {len(counted)} recommendations worth {money(saving)}/month "
              f"({saving / total * 100:.1f}%), which {'meets' if saving >= total * 0.15 else 'does NOT meet'} the 15% reduction target. "
              f"The biggest items are rightsizing under-used EC2 instances, Reserved Instances for the 24/7 RDS database and "
              f"stopping idle servers; all of these keep at least the same capacity for production peaks, so performance and "
              f"availability are not reduced. Spend after optimization ({money(total - saving)}) is still above the $5,000 budget, "
              f"so we recommend also reviewing the E-commerce and Development budgets.")
st.subheader("Conclusion")
st.write(conclusion)

# ---------------------------------------------------------------- exports
st.subheader("Download")
html = f"""<html><head><meta charset='utf-8'><title>Cloud FinOps Report {month}</title>
<style>body{{font-family:Arial;margin:40px}} table{{border-collapse:collapse}} td,th{{border:1px solid #ccc;padding:4px 8px}}</style></head><body>
<h1>Cloud FinOps Management Report - {month}</h1>
<p><i>Generated {date.today()} · Data source: SIMULATED billing dataset (not actual AWS charges)</i></p>
<h2>Summary</h2><ul>
<li>Monthly expenditure: <b>{money(total)}</b> (budget {money(A.ORG_BUDGET)})</li>
<li>Annual estimate: {money(total * 12)}</li>
<li>Estimated savings: <b>{money(saving)}/month ({saving / total * 100:.1f}%)</b></li>
<li>3-month forecast: {", ".join(f"{m}: {money(v)}" for m, v in zip(forecast.month, forecast.forecast_usd))}</li></ul>
<h2>Service breakdown</h2>{cur.groupby("service").cost_usd.sum().round(2).sort_values(ascending=False).to_frame().to_html()}
<h2>Regional breakdown</h2>{cur.groupby("region").cost_usd.sum().round(2).to_frame().to_html()}
<h2>Department budgets</h2>{budgets.to_html(index=False)}
<h2>Recommendations</h2>{recs[["priority", "rule", "finding", "recommendation", "saving", "risk"]].to_html(index=False)}
<h2>Conclusion</h2><p>{conclusion}</p>
<p><small>Estimates use static list prices and documented assumptions (730 h/month, us-east-1 base prices). Taxes, data transfer and
discounts may change the real bill.</small></p></body></html>"""

html = html.replace("\\$", "$")  # undo the markdown escaping for the HTML file

d1, d2 = st.columns(2)
d1.download_button("Report (HTML - open and Print → Save as PDF)", html, f"finops_report_{month}.html", "text/html")
d2.download_button("Recommendations (CSV)", recs.to_csv(index=False), f"recommendations_{month}.csv", "text/csv")
