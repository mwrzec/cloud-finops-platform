"""
Static fallback price table + assumptions.

These are approximate public AWS us-east-1 list prices (Linux, USD) that we
looked up for the project. They are ONLY used when the Floci Pricing API does
not return a price for something. Every page shows which source was used.
"""

HOURS_PER_MONTH = 730   # AWS standard assumption (24 * 365 / 12)
DAYS_PER_MONTH = 30.4

# EC2 On-Demand $/hour (Linux, us-east-1)
EC2_ON_DEMAND = {
    "t3.micro": 0.0104,
    "t3.small": 0.0208,
    "t3.medium": 0.0416,
    "t3.large": 0.0832,
    "t3.xlarge": 0.1664,
    "m5.large": 0.096,
    "m5.xlarge": 0.192,
    "m5.2xlarge": 0.384,
    "c5.large": 0.085,
    "c5.xlarge": 0.17,
    "r5.large": 0.126,
    "r5.xlarge": 0.252,
}

EC2_SPECS = {  # vCPU, memory GiB
    "t3.micro": (2, 1), "t3.small": (2, 2), "t3.medium": (2, 4), "t3.large": (2, 8),
    "t3.xlarge": (4, 16), "m5.large": (2, 8), "m5.xlarge": (4, 16), "m5.2xlarge": (8, 32),
    "c5.large": (2, 4), "c5.xlarge": (4, 8), "r5.large": (2, 16), "r5.xlarge": (4, 32),
}

# one size smaller in the same family (used for rightsizing)
DOWNSIZE = {
    "t3.small": "t3.micro", "t3.medium": "t3.small", "t3.large": "t3.medium",
    "t3.xlarge": "t3.large", "m5.xlarge": "m5.large", "m5.2xlarge": "m5.xlarge",
    "c5.xlarge": "c5.large", "r5.xlarge": "r5.large",
}

# regional multiplier compared with us-east-1 (rough average)
REGION_FACTOR = {
    "us-east-1": 1.00,
    "us-west-2": 1.00,
    "eu-west-1": 1.10,
    "ap-southeast-1": 1.20,
}

# Pricing model discounts vs On-Demand (assumptions, typical published ranges)
PRICING_MODELS = {
    "On-Demand": 1.00,
    "Savings Plan (1yr, no upfront)": 0.72,
    "Reserved Instance (1yr, no upfront)": 0.63,
    "Reserved Instance (3yr, all upfront)": 0.43,
    "Spot (average)": 0.30,
}

# S3 storage $/GB-month (first 50 TB tier)
S3_STORAGE = {
    "S3 Standard": 0.023,
    "S3 Standard-IA": 0.0125,
    "S3 Glacier Instant Retrieval": 0.004,
    "S3 Glacier Flexible Retrieval": 0.0036,
    "S3 Glacier Deep Archive": 0.00099,
}
# retrieval cost $/GB (approx)
S3_RETRIEVAL = {
    "S3 Standard": 0.0,
    "S3 Standard-IA": 0.01,
    "S3 Glacier Instant Retrieval": 0.03,
    "S3 Glacier Flexible Retrieval": 0.01,
    "S3 Glacier Deep Archive": 0.02,
}

RDS_ON_DEMAND = {"db.t3.medium": 0.068, "db.t3.large": 0.136, "db.m5.large": 0.171, "db.m5.xlarge": 0.342}

ALB_HOURLY = 0.0225        # per ALB-hour
ALB_LCU_HOURLY = 0.008     # per LCU-hour
EBS_GP3_GB = 0.08          # per GB-month
BACKUP_WARM_GB = 0.05      # AWS Backup warm storage per GB-month
BACKUP_COLD_GB = 0.01      # cold storage per GB-month
LAMBDA_PER_M_REQ = 0.20
DYNAMODB_PER_M_READ = 0.125
DYNAMODB_PER_M_WRITE = 0.625

# Service list for the Pricing Explorer (Floci service codes)
SERVICE_CODES = {
    "EC2": "AmazonEC2",
    "S3": "AmazonS3",
    "RDS": "AmazonRDS",
    "Lambda": "AWSLambda",
    "DynamoDB": "AmazonDynamoDB",
    "EBS": "AmazonEC2",
    "ELB": "AWSELB",
    "CloudFront": "AmazonCloudFront",
    "Athena": "AmazonAthena",
    "SQS": "AWSQueueService",
    "SNS": "AmazonSNS",
    "AWS Backup": "AWSBackup",
}

REGION_NAMES = {
    "us-east-1": "US East (N. Virginia)",
    "us-west-2": "US West (Oregon)",
    "eu-west-1": "EU (Ireland)",
    "ap-southeast-1": "Asia Pacific (Singapore)",
}


def fallback_prices(service, region="us-east-1"):
    """Return the static price rows for a service so the explorer still works offline."""
    f = REGION_FACTOR.get(region, 1.0)
    rows = []
    if service in ("EC2",):
        for it, p in EC2_ON_DEMAND.items():
            vcpu, mem = EC2_SPECS[it]
            for model, mult in PRICING_MODELS.items():
                rows.append({"item": it, "vcpu": vcpu, "memory_gib": mem, "pricing_model": model,
                             "unit": "Hrs", "price_usd": round(p * f * mult, 5)})
    elif service == "S3":
        for c, p in S3_STORAGE.items():
            rows.append({"item": c, "pricing_model": "On-Demand", "unit": "GB-Mo", "price_usd": round(p * f, 5)})
    elif service == "RDS":
        for it, p in RDS_ON_DEMAND.items():
            rows.append({"item": it, "pricing_model": "On-Demand", "unit": "Hrs", "price_usd": round(p * f, 4)})
    elif service == "EBS":
        rows.append({"item": "gp3", "pricing_model": "On-Demand", "unit": "GB-Mo", "price_usd": EBS_GP3_GB * f})
    elif service == "ELB":
        rows.append({"item": "ALB hour", "pricing_model": "On-Demand", "unit": "Hrs", "price_usd": ALB_HOURLY * f})
        rows.append({"item": "ALB LCU", "pricing_model": "On-Demand", "unit": "LCU-Hrs", "price_usd": ALB_LCU_HOURLY * f})
    elif service == "Lambda":
        rows.append({"item": "Requests", "pricing_model": "On-Demand", "unit": "1M requests", "price_usd": LAMBDA_PER_M_REQ})
        rows.append({"item": "Duration", "pricing_model": "On-Demand", "unit": "GB-second", "price_usd": 0.0000166667})
    elif service == "DynamoDB":
        rows.append({"item": "Read request units", "pricing_model": "On-Demand", "unit": "1M RRU", "price_usd": DYNAMODB_PER_M_READ})
        rows.append({"item": "Write request units", "pricing_model": "On-Demand", "unit": "1M WRU", "price_usd": DYNAMODB_PER_M_WRITE})
        rows.append({"item": "Storage", "pricing_model": "On-Demand", "unit": "GB-Mo", "price_usd": 0.25})
    elif service == "AWS Backup":
        rows.append({"item": "Warm storage", "pricing_model": "On-Demand", "unit": "GB-Mo", "price_usd": BACKUP_WARM_GB})
        rows.append({"item": "Cold storage", "pricing_model": "On-Demand", "unit": "GB-Mo", "price_usd": BACKUP_COLD_GB})
    elif service == "Athena":
        rows.append({"item": "Data scanned", "pricing_model": "On-Demand", "unit": "TB", "price_usd": 5.0})
    elif service == "SQS":
        rows.append({"item": "Standard requests", "pricing_model": "On-Demand", "unit": "1M requests", "price_usd": 0.40})
    elif service == "SNS":
        rows.append({"item": "Publishes", "pricing_model": "On-Demand", "unit": "1M requests", "price_usd": 0.50})
    elif service == "CloudFront":
        rows.append({"item": "Data transfer out (first 10 TB)", "pricing_model": "On-Demand", "unit": "GB", "price_usd": 0.085})
    return rows
