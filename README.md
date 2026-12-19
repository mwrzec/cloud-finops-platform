# Cloud FinOps Platform

Term project - Marcel Wrzecionek

Streamlit dashboard for looking at AWS costs and finding ways to save money. It uses Floci instead of real AWS (Floci runs a local copy of the AWS APIs in docker) and boto3 to talk to it.

Report is in REPORT.md, screenshots are in the screenshots folder.

## Modules

I did modules 1, 2, 6, 7, 8, 9, 10, 12 and 13:
- Pricing Explorer
- Cost Explorer
- Workload Simulator
- Cost Optimization Engine
- Reports
- Budget Management
- Resource Utilization / Rightsizing
- Scaling Analysis
- Storage and Backup

I went with these because they're what you need for the final demo (the $5000 budget and 15% cut). Also added a basic forecast, anomaly detection and a workload slider for what-if.

## Running it

Need python and docker desktop.

```
docker compose up -d
pip install -r requirements.txt
streamlit run app.py
```

then go to localhost:8501. The sidebar says if Floci is connected. If its not running the app still works but just uses the sample data.

Note: docker desktop kept crashing on startup for me on windows. Fixed it by deleting the files in `%LOCALAPPDATA%\Docker\run\` and restarting docker.

## Files

- app.py - home page
- pages/ - all the other pages
- finops/ - floci connection, prices, sample data generator and the calculations (analysis.py)
- data/ - sample data csv files
- docker-compose.yml - starts floci

## Data

Floci doesn't create any real billing or usage data so I generated sample data for that (data folder, you can remake it with `python -m finops.data_gen`). Every page has a label saying where the data is from: LIVE (floci), SIMULATED (my sample data) or STATIC (my price table).

Stuff that worked in Floci: pricing, cost explorer, budgets, cloudwatch, auto scaling, s3 lifecycle and backup. get_cost_forecast doesnt exist in floci so I just did my own forecast with linear regression.

## Assumptions

- prices from floci when available, otherwise approx AWS us-east-1 prices (in finops/prices.py)
- eu-west-1 +10%, ap-southeast-1 +20%
- 730 hrs per month
- savings plan 28% off, 1yr reserved 37%, 3yr reserved 57%, spot 70%
- backups $0.05/GB-month
- no taxes, support, free tier or most data transfer

So it's all estimates, not a real bill.

## Results

Nov spend $6,706 vs $5,000 budget. The recommendations save about $1,264/month (18.8%) so the 15% target is reached. More in REPORT.md.
