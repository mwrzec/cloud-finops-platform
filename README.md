# Cloud FinOps Platform - Term Project

Marcel Wrzecionek (individual project)

This is a Streamlit app that shows a company's AWS costs and suggests ways to reduce them. AWS is emulated on my laptop with Floci (https://github.com/floci-io/floci), and the Python code talks to it with boto3.

The cost analysis report is in REPORT.md and the screenshots are in the screenshots folder.

## Modules

I did 9 of the 13 modules:

- Module 1 - Pricing Explorer
- Module 2 - Cost Explorer
- Module 6 - Workload Simulator
- Module 7 - Cost Optimization Engine
- Module 8 - Reporting
- Module 9 - Budget Management
- Module 10 - Resource Utilization and Rightsizing
- Module 12 - Scaling Analysis
- Module 13 - Storage and Backup Optimization

I picked these because together they cover the final demo scenario (the $5,000 budget and the 15% cost cut).

I also added a simple cost forecast (Reports page), anomaly detection (Cost Explorer, daily trend) and a what-if slider for the workload.

## How to run it

You need Python 3.10 or newer and Docker Desktop.

1. Start Floci: `docker compose up -d`
2. Install the packages: `pip install -r requirements.txt`
3. Run the app: `streamlit run app.py`

The app opens at http://localhost:8501. The sidebar shows if Floci is connected. If Floci isn't running the app still works, but it uses the sample data and the built-in price table.

If Floci runs on a different address, set the `FLOCI_ENDPOINT` environment variable.

To make new sample data, run `python -m finops.data_gen`.

## Files

- `app.py` - home page
- `pages/` - one file for each page
- `finops/floci_client.py` - connects to Floci
- `finops/prices.py` - price table used when Floci has no price
- `finops/data_gen.py` - makes the sample data
- `finops/analysis.py` - the calculations (budgets, rightsizing, storage, backups, scaling, recommendations)
- `data/` - sample data (CSV files)
- `docker-compose.yml` - starts Floci

## Floci and simulated data

Floci copies the AWS APIs but it doesn't produce real bills or real server usage. So I used Floci where it works and made up realistic sample data for the rest. Every page says where its data comes from:

- LIVE - came from Floci
- SIMULATED - made-up sample data, not real AWS costs
- STATIC - from the price table in `finops/prices.py`

These Floci APIs worked in my testing: Pricing, Cost Explorer (cost and usage), Budgets, CloudWatch metrics, EC2 launch templates, Auto Scaling groups, S3 lifecycle rules and AWS Backup. The Cost Explorer forecast is not supported by Floci, so I made my own forecast instead.

The sample data:

- `billing_simulated.csv` - daily costs from June to November 2026 for 5 departments in 3 regions. Costs grow about 5% a month, with a Black Friday spike and one unusual day (14 October).
- `ec2_inventory.csv` and `ec2_utilization_simulated.csv` - 10 servers with 30 days of CPU, memory and network usage
- `storage_simulated.csv` - the storage types from the brief
- `backups_simulated.csv` - 5 backups with size and retention

## Cost assumptions

- Prices come from Floci if it has them. Otherwise I used approximate AWS prices for us-east-1 (Linux, On-Demand).
- Other regions cost a bit more: eu-west-1 is 10% more, ap-southeast-1 is 20% more.
- A month is 730 hours.
- Discounts compared with On-Demand: Savings Plan 28%, 1-year Reserved 37%, 3-year Reserved 57%, Spot 70%.
- S3 per GB per month: Standard $0.023, Standard-IA $0.0125, Glacier Instant $0.004, Glacier Flexible $0.0036, Deep Archive $0.00099.
- Backups: one full copy plus the daily changes for each day kept, at $0.05 per GB per month.
- Load balancer: $0.0225 per hour plus usage.
- Not included: taxes, support plans, free tier and most data transfer.

These are estimates, not a real AWS bill.

## Results

- November spend was $6,706, which is 134% of the $5,000 budget.
- E-commerce and Development went over their budgets.
- The recommendations save about $1,264 a month (18.8%), so the 15% target is met.
- Auto scaling the web servers could save about $281 more.

More detail is in REPORT.md.
