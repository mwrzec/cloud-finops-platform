"""
Helper for connecting to Floci (local AWS emulator) with boto3.

Floci listens on http://localhost:4566 by default. You can change it with the
FLOCI_ENDPOINT environment variable.
Credentials don't matter for Floci, so we just use dummy "test" keys.
"""
import json
import os
import socket
import time
from urllib.parse import urlparse

import boto3
from botocore.config import Config

FLOCI_ENDPOINT = os.environ.get("FLOCI_ENDPOINT", "http://localhost:4566")
REGION = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
ACCOUNT_ID = "000000000000"  # default account id used by local emulators

# short timeouts so the dashboard doesn't hang if Floci isn't running
_cfg = Config(connect_timeout=2, read_timeout=5, retries={"max_attempts": 1})


def get_client(service, region=REGION):
    return boto3.client(
        service,
        endpoint_url=FLOCI_ENDPOINT,
        region_name=region,
        aws_access_key_id="test",
        aws_secret_access_key="test",
        config=_cfg,
    )


_last_check = {"time": 0.0, "up": False}


def port_open():
    """
    Fast check that something listens on the Floci port. Cached for 30 seconds.
    (Without this, every boto3 call to a stopped Floci waits ~9 s on Windows before failing.)
    """
    if time.time() - _last_check["time"] < 30:
        return _last_check["up"]
    url = urlparse(FLOCI_ENDPOINT)
    host = "127.0.0.1" if url.hostname == "localhost" else url.hostname
    try:
        with socket.create_connection((host, url.port or 4566), timeout=0.5):
            up = True
    except OSError:
        up = False
    _last_check.update(time=time.time(), up=up)
    return up


def is_floci_running():
    """Port is open and Floci answers a cheap call (STS get-caller-identity)."""
    if not port_open():
        return False
    try:
        get_client("sts").get_caller_identity()
        return True
    except Exception:
        return False


def try_call(service, operation, **kwargs):
    """
    Call an API operation and return (ok, response_or_error_message).
    We use this to test which operations our Floci version supports.
    """
    if not port_open():
        return False, f"Floci is not running at {FLOCI_ENDPOINT}"
    try:
        client = get_client(service)
        resp = getattr(client, operation)(**kwargs)
        resp.pop("ResponseMetadata", None)
        return True, resp
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


# ---------------------------------------------------------------- Pricing API

def parse_price_list(price_list):
    """
    The Pricing API returns PriceList as a list of JSON *strings*.
    Each one has product.attributes and terms.OnDemand / terms.Reserved.
    This turns them into flat rows we can put in a DataFrame.
    """
    rows = []
    for item in price_list:
        if isinstance(item, str):
            item = json.loads(item)
        attrs = item.get("product", {}).get("attributes", {})
        terms = item.get("terms", {})
        for term_type, term_group in terms.items():
            for term in term_group.values():
                term_attrs = term.get("termAttributes", {})
                for dim in term.get("priceDimensions", {}).values():
                    usd = dim.get("pricePerUnit", {}).get("USD")
                    if usd is None:
                        continue
                    rows.append({
                        "instanceType": attrs.get("instanceType", ""),
                        "location": attrs.get("location", attrs.get("regionCode", "")),
                        "operatingSystem": attrs.get("operatingSystem", ""),
                        "vcpu": attrs.get("vcpu", ""),
                        "memory": attrs.get("memory", ""),
                        "storageClass": attrs.get("storageClass", attrs.get("volumeApiName", "")),
                        "termType": term_type,
                        "leaseContractLength": term_attrs.get("LeaseContractLength", ""),
                        "purchaseOption": term_attrs.get("PurchaseOption", ""),
                        "unit": dim.get("unit", ""),
                        "description": dim.get("description", ""),
                        "price_usd": float(usd),
                    })
    return rows


def get_products(service_code, filters=None, max_results=100):
    """Returns (ok, rows or error). Pricing API only lives in us-east-1."""
    if not port_open():
        return False, f"Floci is not running at {FLOCI_ENDPOINT}"
    try:
        client = get_client("pricing", region="us-east-1")
        kwargs = {"ServiceCode": service_code, "MaxResults": max_results}
        if filters:
            kwargs["Filters"] = [
                {"Type": "TERM_MATCH", "Field": k, "Value": v} for k, v in filters.items()
            ]
        resp = client.get_products(**kwargs)
        return True, parse_price_list(resp.get("PriceList", []))
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"
