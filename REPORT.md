# Cost Analysis and Optimization Report

Marcel Wrzecionek

## Scenario

The company has a $5,000 monthly cloud budget. Spend on cloud services is increasing and management would like to decrease costs by at least 15% without impacting performance of the applications.

The figures used throughout this report are based on simulated data as Floci does not have actual cloud billing statements. Therefore they should be considered estimates and not actual AWS costs.

## Current spending

The company's monthly spend from June to November of 2026:

- June: $4,986
- July: $5,203
- August: $5,493
- September: $5,726
- October: $6,289
- November: $6,706

From June to November the company's monthly spending increased about 35% overall. The company's spending in November was $1,706 over the monthly budget limit. Based on this, I predict spending will increase to about $6,940 in December and $7,630 in February.

The largest monthly expense is EC2 which was $3,066 in November. The other two major expenses are S3 which was $1,003 and RDS which was $997. Approximately 70% of the cost is associated with the company's use of us-east-1.

An outlier to note is on 14 October, cost spiked to $433 due to some heavy Athena queries, also in November, specifically late November, costs spiked again due to heavy Black Friday traffic.

## Budgets

Two departments went over budget in November:

- Development spent $1,115 of their $1,000 budget (112%).
- E-commerce spent $3,319 of their $3,000 budget (111%).

Analytics is currently at 86%, which is a concern. Customer Service is at 62% and IT Operations is at 69%.

The total budget for all departments is $7,000 which is more than the total company budget of $5,000. These must be adjusted.

## What I found

Servers:

- 5 of the 10 servers are way too large. Even during peak times CPU and memory usage is low.
- 2 servers (dev-test-01 and reporting-01) are unused.
- etl-01 has low CPU usage and high memory usage (78%) so I didn't recommend to scale it down.

Workload growth: as monthly request volume increases from 1 million to 25 million, cost doesn't scale linearly as database and load balancer cost is shared among all servers.

Auto scaling: cost to keep 8 web servers running 24/7 is $596/month. With auto scaling cost is $314/month for 2 to 8 web servers. On sales days 8 web servers are not enough to handle the workload so the max count should be increased during those days.

Storage and backups: 4 out of 6 types of storage can be moved to a cheaper storage as they are hardly used. Reducing the backup retention from 90 to 35 days saves $90 per month ($207 down to $117).

## Recommendations

1. Decrease 5 oversized servers to next smaller size - save $394/month
2. Set database used by E-commerce to 1-year reserved price - save $309/month
3. Check with owners to stop 2 idle servers - save $131/month
4. Execute nightly ETL jobs using Spot servers - save $129/month (they can be interrupted, as long as they can restart)
5. Set the 2 web servers with high traffic to reserved price - save $104/month
6. Change backups to delete after 35 days - save $90/month
7. Turn off development servers on weekends and nights - save $78/month
8. Move files on S3 that are accessed infrequently to less expensive storage - save $29/month

Total savings: about $1,264 a month.

I didn’t include auto scaling ($281) because I’m also resizing one of the web servers. Some resources need tagging as well, although that will not save any money.

## Result

Monthly spend decreases from $6,706 to $5,442, an 18.8% reduction. The goal was 15% reduction ($1,006), so this target is achieved.

No reduction in size is made to busy servers and the server using more memory, thus no impact to performance and availability. Changes made to non-production servers and to storage of other servers have no impact to the application. Savings in this scenario would be about 17% without the Spot instances. All changes must be tested.

The monthly spend of $5,442 is still above the budget by $440. To achieve the goal the company would also have to implement auto scaling for web servers, as well as work with department managers to reduce spend.
