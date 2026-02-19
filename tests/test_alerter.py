"""
Integration tests for the Alerter Lambda using moto (mock AWS).
"""
import json

import boto3
import pytest
from moto import mock_aws

from tests.conftest import ALERTER_QUEUE, ALERTS_TOPIC


def _alerter_sqs_record(payload: dict) -> dict:
    return {"Records": [{"body": json.dumps(payload), "receiptHandle": "xyz"}]}


@mock_aws
def test_alerter_publishes_to_sns(aws_credentials):
    """When alert_triggered=True, alerter should publish to SNS."""
    import os, boto3

    sns = boto3.client("sns", region_name="us-east-1")
    topic = sns.create_topic(Name=ALERTS_TOPIC)
    os.environ["ALERTS_TOPIC_ARN"] = topic["TopicArn"]

    metrics = {
        "record_id": "abc-123",
        "ticker": "VALE3",
        "alert_triggered": True,
        "alert_reason": "RSI overbought (72.5); High volatility (0.45)",
        "rsi": "72.5",
        "volatility": "0.45",
        "sma_5": "71.0",
        "sma_20": "68.0",
        "vwap": "70.5",
        "window_end": "2024-01-02T15:00:00",
        "processed_at": "2024-01-02T15:01:00",
    }

    from lambdas.alerter.handler import handler

    result = handler(_alerter_sqs_record(metrics), context=None)

    assert result["statusCode"] == 200
    assert result["alerts_sent"] == 1
    assert result["skipped"] == 0


@mock_aws
def test_alerter_skips_non_alerts(aws_credentials):
    """When alert_triggered=False, no SNS message should be sent."""
    import os, boto3

    sns = boto3.client("sns", region_name="us-east-1")
    topic = sns.create_topic(Name=ALERTS_TOPIC)
    os.environ["ALERTS_TOPIC_ARN"] = topic["TopicArn"]

    metrics = {
        "record_id": "def-456",
        "ticker": "ITUB4",
        "alert_triggered": False,
        "alert_reason": "",
        "rsi": "55.0",
        "volatility": "0.20",
        "processed_at": "2024-01-02T15:01:00",
    }

    from lambdas.alerter.handler import handler

    result = handler(_alerter_sqs_record(metrics), context=None)

    assert result["statusCode"] == 200
    assert result["alerts_sent"] == 0
    assert result["skipped"] == 1


@mock_aws
def test_alerter_mixed_batch(aws_credentials):
    """Multiple records in batch: only those with alert_triggered get published."""
    import os, boto3

    sns = boto3.client("sns", region_name="us-east-1")
    topic = sns.create_topic(Name=ALERTS_TOPIC)
    os.environ["ALERTS_TOPIC_ARN"] = topic["TopicArn"]

    records = [
        {"record_id": "1", "ticker": "A", "alert_triggered": True, "alert_reason": "RSI overbought (75.0)", "rsi": "75.0"},
        {"record_id": "2", "ticker": "B", "alert_triggered": False, "alert_reason": ""},
        {"record_id": "3", "ticker": "C", "alert_triggered": True, "alert_reason": "High volatility (0.50)", "volatility": "0.50"},
    ]

    from lambdas.alerter.handler import handler

    event = {"Records": [{"body": json.dumps(r), "receiptHandle": f"h{i}"} for i, r in enumerate(records)]}
    result = handler(event, context=None)

    assert result["alerts_sent"] == 2
    assert result["skipped"] == 1
