"""
Calculations shared by several pages (so the Optimizer and the Reports page
use exactly the same numbers as the individual modules).
"""
import math

import numpy as np
import pandas as pd

from finops import prices as P
from finops.data_gen import load

# --------------------------------------------------------------- billing

def billing():
    df = load("billing_simulated.csv")
    df["date"] = pd.to_datetime(df["date"])
    df["month"] = df["date"].dt.strftime("%Y-%m")
    return df


def latest_month(df):
    return sorted(df["month"].unique())[-1]


# --------------------------------------------------------------- budgets

ORG_BUDGET = 5000
DEPT_BUDGETS = {
    "Development": 1000,
    "E-commerce": 3000,
    "Analytics": 1500,
    "Customer Services": 800,
    "IT Operations": 700,
}


def budget_status(pct):
    if pct > 100:
        return "Budget exceeded"
    if pct >= 100:
        return "Budget reached"
    if pct >= 80:
        return "Warning"
    return "Normal"


def budget_table(df, month, budgets=None):
    budgets = budgets or DEPT_BUDGETS
    spent = df[df.month == month].groupby("department")["cost_usd"].sum()
    rows = []
    for dept, b in budgets.items():
        s = float(spent.get(dept, 0))
        pct = s / b * 100 if b else 0
        rows.append({"department": dept, "budget_usd": b, "spent_usd": round(s, 2),
                     "remaining_usd": round(b - s, 2), "utilization_pct": round(pct, 1),
                     "status": budget_status(pct)})
    return pd.DataFrame(rows)


# --------------------------------------------------------------- rightsizing

def utilization_summary():
    u = load("ec2_utilization_simulated.csv")
    inv = load("ec2_inventory.csv")
    s = u.groupby("instance_id").agg(
        cpu_avg=("cpu_avg_pct", "mean"), cpu_p95=("cpu_max_pct", lambda x: np.percentile(x, 95)),
        mem_avg=("mem_avg_pct", "mean"), net_avg=("network_mbps", "mean")).round(1).reset_index()
    return inv.merge(s, on="instance_id")


def rightsizing(cpu_low=30, peak_limit=60, mem_limit=60, idle_cpu=5):
    """
    Rules (we don't decide on CPU alone - we also check peak CPU, memory and network):
      - IDLE:        avg CPU < idle_cpu, peak < 10%, network < 1 Mbps -> verify then stop
      - DOWNSIZE:    avg CPU < cpu_low, p95 CPU < peak_limit, memory < mem_limit -> one size smaller
      - KEEP:        everything else
    """
    s = utilization_summary()
    out = []
    for _, r in s.iterrows():
        action, new_type, saving, reason = "Keep", r.instance_type, 0.0, "Utilization is reasonable"
        if r.cpu_avg < idle_cpu and r.cpu_p95 < 10 and r.net_avg < 1:
            action, new_type = "Stop after verification", "-"
            saving = r.monthly_usd
            reason = f"Avg CPU {r.cpu_avg}%, peak {r.cpu_p95}%, almost no network traffic"
        elif r.cpu_avg < cpu_low and r.cpu_p95 < peak_limit and r.mem_avg < mem_limit and r.instance_type in P.DOWNSIZE:
            new_type = P.DOWNSIZE[r.instance_type]
            action = f"Downsize to {new_type}"
            saving = r.monthly_usd - P.EC2_ON_DEMAND[new_type] * P.HOURS_PER_MONTH
            reason = f"Avg CPU {r.cpu_avg}%, p95 {r.cpu_p95}%, memory {r.mem_avg}%"
        elif r.mem_avg >= mem_limit and r.cpu_avg < cpu_low:
            reason = f"Low CPU but memory is {r.mem_avg}% - downsizing could hurt performance"
        out.append({**r.to_dict(), "recommendation": action, "new_type": new_type,
                    "monthly_saving_usd": round(saving, 2), "reason": reason})
    return pd.DataFrame(out)


# --------------------------------------------------------------- storage

def storage_cost(size_gb, cls, gb_read):
    return size_gb * P.S3_STORAGE[cls] + gb_read * P.S3_RETRIEVAL[cls]


def suggest_class(access_pattern, age_days):
    if access_pattern == "Frequent":
        return "S3 Standard"
    if access_pattern in ("Infrequent", "Periodic"):
        return "S3 Standard-IA" if age_days < 90 else "S3 Glacier Instant Retrieval"
    return "S3 Glacier Flexible Retrieval" if age_days < 365 else "S3 Glacier Deep Archive"


def storage_analysis():
    s = load("storage_simulated.csv")
    s["current_monthly_usd"] = [storage_cost(r.size_gb, r.current_class, r.gb_read_per_month) for r in s.itertuples()]
    s["suggested_class"] = [suggest_class(r.access_pattern, r.avg_age_days) for r in s.itertuples()]
    s["optimized_monthly_usd"] = [storage_cost(r.size_gb, r.suggested_class, r.gb_read_per_month) for r in s.itertuples()]
    s["monthly_saving_usd"] = (s.current_monthly_usd - s.optimized_monthly_usd).round(2)
    return s.round(2)


def backup_storage_gb(full_gb, change_pct, retention_days):
    # 1 full copy + incremental changes for each retained day (AWS Backup is incremental)
    return full_gb + full_gb * change_pct / 100 * retention_days


def backup_analysis(target_retention=35, cold_after_days=None):
    b = load("backups_simulated.csv")
    b["current_gb"] = [backup_storage_gb(r.full_size_gb, r.daily_change_pct, r.retention_days) for r in b.itertuples()]
    b["current_monthly_usd"] = b.current_gb * P.BACKUP_WARM_GB
    new_ret = b.retention_days.clip(upper=target_retention)
    b["new_retention_days"] = new_ret
    b["new_gb"] = [backup_storage_gb(r.full_size_gb, r.daily_change_pct, r.new_retention_days) for r in b.itertuples()]
    b["new_monthly_usd"] = b.new_gb * P.BACKUP_WARM_GB
    b["monthly_saving_usd"] = b.current_monthly_usd - b.new_monthly_usd
    return b.round(2)


# --------------------------------------------------------------- scaling

# how busy the shop is at each hour of the day (0 = quietest, 1 = busiest)
HOURLY_TRAFFIC = [0.05, 0.0, 0.0, 0.0, 0.05, 0.1, 0.2, 0.35, 0.5, 0.6, 0.7, 0.8,
                  0.85, 0.9, 0.95, 1.0, 0.95, 0.9, 0.85, 0.8, 0.6, 0.4, 0.25, 0.1]


def demand_profile(days=30, base_rph=40000, peak_rph=160000, promo_days=(10, 11, 24, 25, 26), promo_mult=2.0, seed=7):
    """Requests per hour for a 30 day month: quiet at night, busy in the afternoon, extra traffic on promo days."""
    rng = np.random.default_rng(seed)
    rows = []
    for day in range(1, days + 1):
        for hour in range(24):
            requests = base_rph + (peak_rph - base_rph) * HOURLY_TRAFFIC[hour]
            if day in promo_days:
                requests = requests * promo_mult
            requests = requests * rng.normal(1, 0.05)   # a bit of random noise
            rows.append({"hour": (day - 1) * 24 + hour, "day": day, "hour_of_day": hour,
                         "requests_per_hour": round(requests)})
    return pd.DataFrame(rows)


def scaling_comparison(demand, capacity_rph=40000, itype="m5.large", min_i=2, max_i=8, buffer_pct=20, fixed_count=None):
    price = P.EC2_ON_DEMAND[itype]
    need = np.ceil(demand.requests_per_hour * (1 + buffer_pct / 100) / capacity_rph).astype(int)
    auto = need.clip(lower=min_i, upper=max_i)
    fixed = fixed_count if fixed_count else int(min(max(need.max(), min_i), max_i))
    d = demand.copy()
    d["needed"] = need
    d["auto_instances"] = auto
    d["fixed_instances"] = fixed
    d["unserved"] = (need > auto).astype(int)
    hours = len(d)
    # both setups use one ALB; LCUs roughly follow traffic (assume 25k requests/hour ~ 1 LCU)
    lcu_cost = (d.requests_per_hour / 25000).clip(lower=1).sum() * P.ALB_LCU_HOURLY
    alb = hours * P.ALB_HOURLY + lcu_cost
    fixed_cost = fixed * hours * price + alb
    auto_cost = auto.sum() * price + alb
    return d, {
        "hours": hours, "fixed_instances": fixed, "fixed_cost": fixed_cost, "auto_cost": auto_cost,
        "alb_cost": alb, "saving": fixed_cost - auto_cost,
        "avg_auto_instances": auto.mean(), "hours_capped": int(d.unserved.sum()),
    }


# --------------------------------------------------------------- optimizer

def recommendations():
    """Rule-based optimization engine. Returns a ranked DataFrame."""
    recs = []
    bill = billing()
    m = latest_month(bill)
    cur = bill[bill.month == m]

    rs = rightsizing()
    down = rs[rs.recommendation.str.startswith("Downsize")]
    if len(down):
        recs.append(dict(
            rule="Underutilized EC2 instances", category="Compute",
            finding=f"{len(down)} instances have low CPU, low peak and low memory: " + ", ".join(down.name),
            recommendation="Downsize each one by one instance size after a load test",
            saving=down.monthly_saving_usd.sum(), risk="Low", counted=True))

    idle = rs[rs.recommendation.str.startswith("Stop")]
    if len(idle):
        recs.append(dict(
            rule="Unused EC2 instances", category="Compute",
            finding="Idle instances: " + ", ".join(idle.name),
            recommendation="Confirm with the owner, snapshot the volume, then stop/terminate",
            saving=idle.monthly_saving_usd.sum(), risk="Low", counted=True))

    # dev instances left on 24/7 -> schedule them for office hours only (12h x 5 days = 36% of the week)
    dev = rs[(rs.environment == "Development") & ~rs.recommendation.str.startswith("Stop")]
    dev_cost_after = sum(P.EC2_ON_DEMAND[t if t != "-" else it] * P.HOURS_PER_MONTH
                         for t, it in zip(dev.new_type, dev.instance_type))
    if len(dev):
        recs.append(dict(
            rule="Non-production running 24/7", category="Compute",
            finding=f"{len(dev)} development instances run nights and weekends",
            recommendation="Use Instance Scheduler: run Mon-Fri 08:00-20:00 only",
            saving=dev_cost_after * (1 - 60 / 168), risk="Low", counted=True))

    # steady production -> commitment pricing
    steady = rs[(rs.environment == "Production") & (rs.cpu_avg >= 40) & (rs.recommendation == "Keep")]
    if len(steady):
        od = steady.monthly_usd.sum()
        recs.append(dict(
            rule="Continuous high-cost workloads (EC2)", category="Pricing model",
            finding=f"{', '.join(steady.name)} run 24/7 with steady load",
            recommendation="Buy a 1-year Compute Savings Plan / Reserved Instances",
            saving=od * (1 - P.PRICING_MODELS["Reserved Instance (1yr, no upfront)"]), risk="Low (1-year commitment)", counted=True))
    rds = cur[cur.service == "Amazon RDS"].cost_usd.sum()
    if rds > 0:
        recs.append(dict(
            rule="Continuous high-cost workloads (RDS)", category="Pricing model",
            finding=f"E-commerce RDS costs ${rds:,.0f}/month and runs 24/7",
            recommendation="Buy 1-year Reserved DB Instances (~31% cheaper than On-Demand)",
            saving=rds * 0.31, risk="Low (1-year commitment)", counted=True))

    # batch analytics -> spot
    etl = rs[(rs.department == "Analytics") & (rs.name == "etl-01")]
    if len(etl):
        recs.append(dict(
            rule="Interruptible batch workloads", category="Pricing model",
            finding="etl-01 runs restartable nightly ETL jobs",
            recommendation="Move the ETL job to Spot instances with checkpointing",
            saving=float(etl.monthly_usd.iloc[0]) * (1 - P.PRICING_MODELS["Spot (average)"]), risk="Medium (interruptions)", counted=True))

    st = storage_analysis()
    st_save = st.monthly_saving_usd.sum()
    recs.append(dict(
        rule="Infrequently accessed S3 data", category="Storage",
        finding=f"{(st.suggested_class != 'S3 Standard').sum()} data categories sit in S3 Standard but are rarely read",
        recommendation="Add S3 lifecycle rules (Standard-IA / Glacier) - check retrieval times first",
        saving=st_save, risk="Low", counted=True))

    bk = backup_analysis(35)
    recs.append(dict(
        rule="Unnecessary backups", category="Backup",
        finding=f"Backups kept up to {bk.retention_days.max()} days; policy only requires 35",
        recommendation="Reduce retention to 35 days (keep monthly copies in cold storage if needed)",
        saving=bk.monthly_saving_usd.sum(), risk="Low (check compliance)", counted=True))

    _, sc = scaling_comparison(demand_profile())
    recs.append(dict(
        rule="High compute demand at specific times", category="Compute",
        finding=f"Web tier sized for peak: {sc['fixed_instances']} instances 24/7, average need is {sc['avg_auto_instances']:.1f}",
        recommendation="Use an Auto Scaling group (min 2 / max 8) behind the ALB",
        saving=sc["saving"], risk="Medium", counted=False))   # overlaps with web rightsizing, so not added to the total

    recs.append(dict(
        rule="Missing resource tags", category="Governance",
        finding="Some resources missing Owner / CostCenter tags",
        recommendation="Enforce tagging with a tag policy so costs can be allocated",
        saving=0.0, risk="None", counted=False))

    df = pd.DataFrame(recs)
    df["saving"] = df.saving.round(2)
    df = df.sort_values("saving", ascending=False).reset_index(drop=True)
    df.insert(0, "priority", range(1, len(df) + 1))
    return df
