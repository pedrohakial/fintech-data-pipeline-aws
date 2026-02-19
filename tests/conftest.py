"""
Shared pytest fixtures.
"""
import os
import sys
import boto3
import pytest

# Ensure shared/ and lambdas/ are importable
ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

# Must set dummy credentials BEFORE any boto3 client is created
os.environ.setdefault("AWS_ACCESS_KEY_ID", "test")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "test")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

# ── AWS resource names used across tests ───────────────────────────────────
BUCKET_NAME = "raw-market-data-test"
PROCESSOR_QUEUE = "processor-queue-test.fifo"
ALERTER_QUEUE = "alerter-queue-test"
METRICS_TABLE = "market-metrics-test"
ALERTS_TOPIC = "market-alerts-test"

# Inject into env so Lambda handlers can read them
os.environ["PROCESSOR_QUEUE_URL"] = f"https://sqs.us-east-1.amazonaws.com/123456789012/{PROCESSOR_QUEUE}"
os.environ["ALERTER_QUEUE_URL"] = f"https://sqs.us-east-1.amazonaws.com/123456789012/{ALERTER_QUEUE}"
os.environ["METRICS_DYNAMODB_TABLE"] = METRICS_TABLE
os.environ["ALERTS_TOPIC_ARN"] = f"arn:aws:sns:us-east-1:123456789012:{ALERTS_TOPIC}"


@pytest.fixture()
def aws_credentials(monkeypatch):
    """Ensure boto3 never hits real AWS."""
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
