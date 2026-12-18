"""
Generates the SIMULATED datasets used by the platform.

Floci emulates the Cost Explorer API but it doesn't create real billing
records, so we generate our own synthetic billing data (and utilization,
storage and backup data). Everything here is labelled "SIMULATED" in the app.

Run `python -m finops.data_gen` to regenerate the CSV files in data/.
A fixed random seed is used so the numbers are the same every time.
"""
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from finops.prices import EC2_ON_DEMAND, HOURS_PER_MONTH

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SEED = 42

START = date(2026, 6, 1)
END = date(2026, 11, 30)   # 6 months of history

# Department -> (monthly cost in June, monthly growth rate, {service: share})
DEPARTMENTS = {
    "Development": (880, 0.055, {"Amazon EC2": 0.78, "Amazon S3": 0.22}),
    "E-commerce": (2350, 0.045, {"Amazon EC2": 0.45, "Amazon RDS": 0.30, "Amazon S3": 0.10, "Elastic Load Balancing": 0.15}),
    "Analytics": (1000, 0.050, {"Amazon EC2": 0.55, "Amazon S3": 0.25, "Amazon Athena": 0.20}),
    "Customer Services": (420, 0.035, {"AWS Lambda": 0.35, "Amazon DynamoDB": 0.45, "Amazon S3": 0.20}),
    "IT Operations": (360, 0.060, {"Amazon CloudWatch": 0.40, "AWS Backup": 0.60}),
}
PROJECTS = {
    "Development": "DevPlatform", "E-commerce": "ECommerce", "Analytics": "DataLake",
    "Customer Services": "SupportDesk", "IT Operations": "OpsMonitoring",
}
# share of each department's spend per region
REGIONS = {"us-east-1": 0.70, "eu-west-1": 0.20, "ap-southeast-1": 0.10}


def generate_billing():
    rng = np.random.default_rng(SEED)
    rows = []
    d = START
    while d <= END:
        month_idx = (d.year - START.year) * 12 + d.month - START.month
        days_in_month = pd.Period(d, "M").days_in_month
        weekend = d.weekday() >= 5
        for dept, (base, growth, services) in DEPARTMENTS.items():
            monthly = base * (1 + growth) ** month_idx
            daily = monthly / days_in_month
            if dept == "Development" and weekend:
                daily *= 0.9   # dev boxes are left running on weekends (waste!)
            if dept == "E-commerce" and d.month == 11 and 24 <= d.day <= 30:
                daily *= 1.6   # Black Friday traffic
            for svc, share in services.items():
                for region, rshare in REGIONS.items():
                    cost = daily * share * rshare * rng.normal(1.0, 0.06)
                    rows.append({
                        "date": d.isoformat(),
                        "service": svc,
                        "region": region,
                        "department": dept,
                        "project": PROJECTS[dept],
                        "environment": "Development" if dept == "Development" else "Production",
                        "cost_usd": round(max(cost, 0), 4),
                    })
        d += timedelta(days=1)

    df = pd.DataFrame(rows)
    # one anomaly: Analytics accidentally ran a huge Athena scan on 2026-10-14
    mask = (df.date == "2026-10-14") & (df.service == "Amazon Athena") & (df.region == "us-east-1")
    df.loc[mask, "cost_usd"] += 240
    df["data_source"] = "SIMULATED"
    return df


# ------------------------------------------------------------ EC2 utilization

INSTANCES = [
    # id, name, department, type, avg_cpu, peak_cpu, avg_mem, net_mbps, env
    ("i-0a01", "dev-build-01", "Development", "t3.xlarge", 9, 35, 22, 3, "Development"),
    ("i-0a02", "dev-build-02", "Development", "t3.xlarge", 12, 41, 25, 4, "Development"),
    ("i-0a03", "dev-test-01", "Development", "t3.large", 2, 6, 8, 0.2, "Development"),
    ("i-0a04", "web-01", "E-commerce", "m5.xlarge", 58, 92, 61, 85, "Production"),
    ("i-0a05", "web-02", "E-commerce", "m5.xlarge", 55, 90, 63, 80, "Production"),
    ("i-0a06", "web-03", "E-commerce", "m5.xlarge", 21, 48, 30, 25, "Production"),
    ("i-0a07", "api-01", "E-commerce", "m5.2xlarge", 18, 44, 35, 40, "Production"),
    ("i-0a08", "etl-01", "Analytics", "r5.xlarge", 24, 95, 78, 60, "Production"),
    ("i-0a09", "etl-02", "Analytics", "c5.xlarge", 15, 38, 20, 12, "Production"),
    ("i-0a10", "reporting-01", "Analytics", "m5.large", 3, 9, 12, 0.5, "Production"),
]


def generate_utilization(days=30):
    rng = np.random.default_rng(SEED + 1)
    rows = []
    end = END
    for (iid, name, dept, itype, cpu, peak, mem, net, env) in INSTANCES:
        for i in range(days):
            d = end - timedelta(days=days - 1 - i)
            busy = 1.15 if d.weekday() < 5 else 0.75
            avg = np.clip(cpu * busy * rng.normal(1, 0.15), 0.5, 100)
            mx = np.clip(max(avg, peak * rng.normal(0.9, 0.1)), avg, 100)
            rows.append({
                "date": d.isoformat(), "instance_id": iid, "name": name, "department": dept,
                "instance_type": itype, "environment": env,
                "cpu_avg_pct": round(avg, 1), "cpu_max_pct": round(mx, 1),
                "mem_avg_pct": round(np.clip(mem * rng.normal(1, 0.08), 1, 100), 1),
                "network_mbps": round(max(net * rng.normal(1, 0.2), 0), 2),
                "data_source": "SIMULATED",
            })
    return pd.DataFrame(rows)


def instance_inventory():
    rows = []
    for (iid, name, dept, itype, *_rest) in INSTANCES:
        env = _rest[-1]
        rows.append({
            "instance_id": iid, "name": name, "department": dept, "instance_type": itype,
            "environment": env, "hourly_usd": EC2_ON_DEMAND[itype],
            "monthly_usd": round(EC2_ON_DEMAND[itype] * HOURS_PER_MONTH, 2),
        })
    return pd.DataFrame(rows)


# ------------------------------------------------------------ storage + backup

def generate_storage():
    """Storage categories from the project brief + some extra detail."""
    rows = [
        # category, size GB, access pattern, avg age days, GB read per month
        ("Application files", 200, "Frequent", 20, 400),
        ("Current reports", 100, "Frequent", 15, 150),
        ("Historical reports", 500, "Infrequent", 400, 20),
        ("Old logs", 300, "Rare", 250, 2),
        ("Database backups (S3 copies)", 400, "Periodic", 60, 10),
        ("Analytics raw data", 650, "Infrequent", 180, 60),
    ]
    df = pd.DataFrame(rows, columns=["category", "size_gb", "access_pattern", "avg_age_days", "gb_read_per_month"])
    df["current_class"] = "S3 Standard"
    df["monthly_growth_pct"] = [3, 5, 2, 8, 4, 6]
    df["data_source"] = "SIMULATED"
    return df


def generate_backups():
    """Daily RDS + EBS backups. Full size + daily change rate."""
    rows = [
        # resource, department, full size GB, daily change %, current retention days, frequency
        ("rds-ecommerce-prod", "E-commerce", 250, 4, 90, "Daily"),
        ("ebs-web-volumes", "E-commerce", 120, 2, 90, "Daily"),
        ("ebs-dev-volumes", "Development", 200, 6, 60, "Daily"),
        ("dynamodb-support", "Customer Services", 40, 3, 35, "Daily"),
        ("ebs-analytics", "Analytics", 300, 5, 90, "Daily"),
    ]
    df = pd.DataFrame(rows, columns=["resource", "department", "full_size_gb", "daily_change_pct",
                                     "retention_days", "frequency"])
    df["data_source"] = "SIMULATED"
    return df


def save_all():
    DATA_DIR.mkdir(exist_ok=True)
    generate_billing().to_csv(DATA_DIR / "billing_simulated.csv", index=False)
    generate_utilization().to_csv(DATA_DIR / "ec2_utilization_simulated.csv", index=False)
    instance_inventory().to_csv(DATA_DIR / "ec2_inventory.csv", index=False)
    generate_storage().to_csv(DATA_DIR / "storage_simulated.csv", index=False)
    generate_backups().to_csv(DATA_DIR / "backups_simulated.csv", index=False)


def load(name):
    """Load a dataset from data/, generating everything first if missing."""
    path = DATA_DIR / name
    if not path.exists():
        save_all()
    return pd.read_csv(path)


if __name__ == "__main__":
    save_all()
    b = pd.read_csv(DATA_DIR / "billing_simulated.csv")
    b["month"] = b.date.str[:7]
    print(b.groupby("month").cost_usd.sum().round(2))
    print(b[b.month == "2026-11"].groupby("department").cost_usd.sum().round(2))
