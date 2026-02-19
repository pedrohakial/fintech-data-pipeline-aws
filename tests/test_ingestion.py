"""
Integration tests for the Ingestion Lambda using moto (mock AWS).
"""
import json
import textwrap

import boto3
import pytest
from moto import mock_aws

from tests.conftest import BUCKET_NAME, PROCESSOR_QUEUE


CSV_CONTENT = textwrap.dedent("""\
    ticker,timestamp,open,high,low,close,volume
    PETR4,2024-01-02T10:00:00,30.50,31.00,30.20,30.80,1500000
    PETR4,2024-01-02T10:30:00,30.80,31.20,30.70,31.10,1200000
    VALE3,2024-01-02T10:00:00,70.00,71.50,69.80,71.00,900000
""")

BAD_CSV = textwrap.dedent("""\
    ticker,timestamp,open,high,low,close,volume
    ,,,,,, 
    BAD_ROW_without_proper_data
""")


@pytest.fixture()
def s3_bucket(aws_credentials):
    with mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=BUCKET_NAME)
        yield s3


@pytest.fixture()
def processor_queue(aws_credentials):
    with mock_aws():
        sqs = boto3.client("sqs", region_name="us-east-1")
        sqs.create_queue(
            QueueName=PROCESSOR_QUEUE,
            Attributes={
                "FifoQueue": "true",
                "ContentBasedDeduplication": "true",
            },
        )
        yield sqs


@mock_aws
def test_ingestion_happy_path(aws_credentials):
    """CSV uploaded to S3 → Ingestion Lambda → message in SQS."""
    import boto3

    s3 = boto3.client("s3", region_name="us-east-1")
    sqs = boto3.client("sqs", region_name="us-east-1")

    s3.create_bucket(Bucket=BUCKET_NAME)
    queue = sqs.create_queue(
        QueueName=PROCESSOR_QUEUE,
        Attributes={
            "FifoQueue": "true",
            "ContentBasedDeduplication": "true",
        },
    )
    queue_url = queue["QueueUrl"]

    import os
    os.environ["PROCESSOR_QUEUE_URL"] = queue_url

    s3.put_object(Bucket=BUCKET_NAME, Key="raw/2024-01-02.csv", Body=CSV_CONTENT)

    s3_event = {
        "Records": [
            {
                "s3": {
                    "bucket": {"name": BUCKET_NAME},
                    "object": {"key": "raw/2024-01-02.csv"},
                }
            }
        ]
    }

    from lambdas.ingestion.handler import handler
    result = handler(s3_event, context=None)

    assert result["statusCode"] == 200
    assert result["processed"] == 3  # 3 valid CSV rows

    messages = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10)
    assert "Messages" in messages
    body = json.loads(messages["Messages"][0]["Body"])
    assert body["source_key"] == "raw/2024-01-02.csv"
    assert len(body["records"]) == 3
    tickers = {r["ticker"] for r in body["records"]}
    assert tickers == {"PETR4", "VALE3"}


@mock_aws
def test_ingestion_bad_csv_skips_rows(aws_credentials):
    """Malformed CSV rows are skipped; no exception raised."""
    import boto3, os

    s3 = boto3.client("s3", region_name="us-east-1")
    sqs = boto3.client("sqs", region_name="us-east-1")

    s3.create_bucket(Bucket=BUCKET_NAME)
    queue = sqs.create_queue(
        QueueName=PROCESSOR_QUEUE,
        Attributes={
            "FifoQueue": "true",
            "ContentBasedDeduplication": "true",
        },
    )
    os.environ["PROCESSOR_QUEUE_URL"] = queue["QueueUrl"]

    s3.put_object(Bucket=BUCKET_NAME, Key="raw/bad.csv", Body=BAD_CSV)

    s3_event = {
        "Records": [
            {"s3": {"bucket": {"name": BUCKET_NAME}, "object": {"key": "raw/bad.csv"}}}
        ]
    }

    from lambdas.ingestion.handler import handler
    result = handler(s3_event, context=None)
    # All rows are bad → 0 processed; handler should not crash
    assert result["statusCode"] == 200


@mock_aws
def test_ingestion_parse_csv_unit(aws_credentials):
    """parse_csv() returns correct PriceRecord objects."""
    from lambdas.ingestion.handler import parse_csv

    records = parse_csv(CSV_CONTENT)
    assert len(records) == 3
    assert records[0].ticker == "PETR4"
    assert records[0].close == records[0].close.__class__("30.80")
