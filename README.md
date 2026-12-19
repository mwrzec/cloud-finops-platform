# Cloud FinOps Platform

Term project - Marcel Wrzecionek

I created a Streamlit dashboard to analyze AWS costs and cost optimization ideas.

The app uses Floci, which runs AWS APIs on Docker, instead of real AWS. It connects to it with Boto3.

The report can be found in REPORT.md and screenshots in the screenshots directory.

## Modules

The modules I’ve implemented are:

- Pricing Explorer
- Cost Explorer
- Workload Simulator
- Cost Optimization Engine
- Reports
- Budget Management
- Resource Utilization / Rightsizing
- Scaling Analysis
- Storage and Backup

I’ve prioritized modules relevant for the final presentation ($5,000 budget and 15% cost reduction).

In addition to those modules I’ve also implemented basic forecasting and anomaly detection of costs as well as workload scenario simulations.

## Running the application

The prerequisites are Docker Desktop and Python.

To run the application do:

```
docker compose up -d
pip install -r requirements.txt
streamlit run app.py
```

The app will be available on localhost:8501.

There’s also an indicator on the sidebar showing if Floci is running. If not, the dashboard still functions and displays some sample data.

Note: Windows Docker Desktop was crashing on start-up on my machine. Fixed it by deleting the files in `%LOCALAPPDATA%\Docker\run\` and restarting docker.

## Files

- app.py - home page
- pages/ - all other pages of the app
- finops/ - connection to floci, prices, analysis of the data (analysis.py)
- data/ - sample csv files
- docker-compose.yml - floci setup

## Data

Since floci doesn’t provide sample billing or usage data, I have provided some sample data in the ‘data’ folder. To generate more of this data you can run `python -m finops.data_gen`.

Each page displays the source of the data used: LIVE (floci), SIMULATED (my sample data), STATIC (price table).

Floci features implemented: pricing, cost explorer, budgets, cloudwatch, auto scaling, s3 lifecycle and backup. Since Floci does not have get_cost_forecast, I forecasted usage with linear regression.

## Assumptions

- Floci prices used first, then estimate of AWS us-east-1 price (finops/prices.py)
- eu-west-1 price +10%, ap-southeast-1 +20%
- 730 hours per month
- Savings Plan 28% off, 1 year reserved 37%, 3 year reserved 57%, spot 70% off
- Backups price $0.05 per GB month
- Taxes, support cost and free tier are ignored

This is an estimate and not an actual AWS bill.

## Results

Spend for November was $6,706 with a budget of $5,000.

The recommended actions would save approximately $1,264 per month (18.8%) exceeding the target of 15%. More details can be found in the REPORT.md file.
