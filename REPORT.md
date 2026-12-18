# Cost Analysis and Optimization Report

Marcel Wrzecionek

## Scenario

The company has a cloud budget of $5,000 a month. Spending keeps going up, and management wants to cut it by at least 15% without making the applications slower or less reliable.

All the numbers in this report come from the simulated sample data, because Floci doesn't produce real bills. They are estimates, not real AWS costs.

## Current spending

Monthly spend from June to November 2026:

- June: $4,986
- July: $5,203
- August: $5,493
- September: $5,726
- October: $6,289
- November: $6,706

Spending went up every month, about 35% in total since June. November was $1,706 over the budget. If nothing changes, my forecast says it will reach about $6,940 in December and $7,630 by February.

EC2 is the biggest cost ($3,066 in November, almost half of the bill), followed by S3 ($1,003) and RDS ($997). Most of the money (70%) is spent in us-east-1.

There was one unusual day: on 14 October the cost was $433, about double a normal day, because of a big Athena query in Analytics. Late November was also high because of Black Friday traffic.

## Budgets

In November, two departments went over their budgets:

- Development: $1,115 of $1,000 (112%)
- E-commerce: $3,319 of $3,000 (111%)

Analytics is at 86%, which is a warning. Customer Services (62%) and IT Operations (69%) are fine.

The department budgets add up to $7,000, which is more than the company budget of $5,000, so they should be adjusted.

## What I found

Servers:
- 5 of the 10 servers are too big. Their CPU and memory use are low, even at peak times.
- 2 servers (dev-test-01 and reporting-01) are basically idle.
- etl-01 has low CPU but high memory use (78%), so I did not recommend making it smaller.

Workload growth: when traffic grows from 1 million to 25 million requests a month, the cost grows much more slowly, because things like the database and load balancer are shared.

Auto scaling: running 8 web servers all the time costs $596 a month. Auto scaling between 2 and 8 servers costs $314, which is 47% less. On promotion days, 8 servers weren't enough for a few hours, so the maximum should be raised during sales.

Storage and backups: 4 of the 6 types of stored data are rarely used and could move to cheaper storage. Keeping backups for 35 days instead of up to 90 cuts the backup cost from $207 to $117 a month.

## Recommendations

1. Make the 5 oversized servers one size smaller - saves $394/month
2. Use a 1-year reserved price for the E-commerce database - saves $309/month
3. Stop the 2 idle servers (after checking with the owners) - saves $131/month
4. Run the nightly ETL jobs on Spot servers - saves $129/month (they could get interrupted, but the jobs can restart)
5. Use reserved prices for the two busy web servers - saves $104/month
6. Keep backups for 35 days - saves $90/month
7. Turn the development servers off at night and on weekends - saves $78/month
8. Move rarely used S3 data to cheaper storage - saves $29/month

Total: about $1,264 a month.

I didn't add auto scaling ($281) to the total because it overlaps with resizing one of the web servers. Missing tags on some resources should also be fixed, but that doesn't save money by itself.

## Result

Spending goes from $6,706 to about $5,442 a month, which is an 18.8% cut. The target was 15% ($1,006), so it is met.

Performance and availability should stay the same: the busy servers and the memory-heavy server are not made smaller, and the other changes only affect pricing, storage or non-production servers. Even without the Spot change, the saving is still about 17%. Each change should still be tested before it goes live.

$5,442 is still about $440 over the budget. To get the rest of the way, the company could add auto scaling to the web servers and review the department budgets with management.
