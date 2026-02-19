"""
Integration tests for the Processor Lambda using moto (mock AWS).
"""
import json
from decimal import Decimal

import boto3
import pytest
from moto import mock_aws

from tests.conftest import ALERTER_QUEUE, METRICS_TABLE

# 25 rows of PETR4 data to ensure all metrics compute
_BASE_PRICES = [30.0 + i * 0.5 for i in range(25)]
_RECORDS = [
    {
        "ticker": "PETR4",
        "timestamp": f"2024-01-02T{10 + i // 2:02d}:{(i % 2) * 30:02d}:00",
        "open": str(_BASE_PRICES[i]),
        "high": str(_BASE_PRICES[i] + 0.3),
        "low": str(_BASE_PRICES[i] - 0.2),
        "close": str(_BASE_PRICES[i]),
        "volume": 1_000_000 + i * 50_000,
    }
    for i in range(25)
]


def _make_sqs_event(records: list[dict], source_key: str = "raw/test.csv") -> dict:
    return {
        "Records": [
            {
                "body": json.dumps({"source_key": source_key, "records": records}),
                "receiptHandle": "abc123",
            }
        ]
    }


@mock_aws
def test_processor_writes_to_dynamodb(aws_credentials):
    """Processor should compute metrics and persist to DynamoDB."""
    import os
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    sqs = boto3.client("sqs", region_name="us-east-1")

    # Create DynamoDB table
    table = dynamodb.create_table(
        TableName=METRICS_TABLE,
        KeySchema=[{"AttributeName": "record_id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "record_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    # Create SQS alerter queue
    alerter = sqs.create_queue(QueueName=ALERTER_QUEUE)
    os.environ["ALERTER_QUEUE_URL"] = alerter["QueueUrl"]
    os.environ["METRICS_DYNAMODB_TABLE"] = METRICS_TABLE

    from lambdas.processor.handler import handler

    event = _make_sqs_event(_RECORDS)
    result = handler(event, context=None)

    assert result["statusCode"] == 200
    assert result["metrics_saved"] == 1  # 1 ticker

    # Verify DynamoDB item
    scan = table.scan()
    assert scan["Count"] == 1
    item = scan["Items"][0]
    assert item["ticker"] == "PETR4"
    assert "sma_5" in item
    assert "sma_20" in item
    assert "volatility" in item
    assert "vwap" in item


@mock_aws
def test_processor_queues_to_alerter(aws_credentials):
    """Processor should forward metrics envelope to alerter queue."""
    import os
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    sqs = boto3.client("sqs", region_name="us-east-1")

    dynamodb.create_table(
        TableName=METRICS_TABLE,
        KeySchema=[{"AttributeName": "record_id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "record_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    alerter = sqs.create_queue(QueueName=ALERTER_QUEUE)
    queue_url = alerter["QueueUrl"]
    os.environ["ALERTER_QUEUE_URL"] = queue_url
    os.environ["METRICS_DYNAMODB_TABLE"] = METRICS_TABLE

    from lambdas.processor.handler import handler

    handler(_make_sqs_event(_RECORDS), context=None)

    msgs = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10)
    assert "Messages" in msgs
    body = json.loads(msgs["Messages"][0]["Body"])
    assert body["ticker"] == "PETR4"
    assert "record_id" in body


@mock_aws
def test_processor_alert_detection(aws_credentials):
    """RSI overbought condition should set alert_triggered = True."""
    import os
    import boto3

    # Monotonically rising prices → RSI near 100 → overbought
    from datetime import datetime, timedelta as _td
    _ts0 = datetime(2024, 1, 2, 9, 0)
    rising = [
        {
            "ticker": "OVERBOUGHT",
            "timestamp": (_ts0 + _td(minutes=30 * i)).isoformat(),
            "open": str(50.0 + i),
            "high": str(51.0 + i),
            "low": str(49.5 + i),
            "close": str(50.0 + i),
            "volume": 1_000_000,
        }
        for i in range(30)
    ]

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    sqs = boto3.client("sqs", region_name="us-east-1")

    dynamodb.create_table(
        TableName=METRICS_TABLE,
        KeySchema=[{"AttributeName": "record_id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "record_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    alerter = sqs.create_queue(QueueName=ALERTER_QUEUE)
    os.environ["ALERTER_QUEUE_URL"] = alerter["QueueUrl"]
    os.environ["METRICS_DYNAMODB_TABLE"] = METRICS_TABLE

    from lambdas.processor.handler import handler

    handler(_make_sqs_event(rising), context=None)

    table = dynamodb.Table(METRICS_TABLE)
    scan = table.scan()
    item = scan["Items"][0]
    assert item["alert_triggered"] is True
    assert "RSI overbought" in item["alert_reason"]
