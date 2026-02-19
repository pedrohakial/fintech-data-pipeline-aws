"""
Lambda: Alerter
===============
Triggered by SQS (Alerter queue, fed by Processor).
- Reads MarketMetrics envelopes
- If alert_triggered == True, publishes an SNS notification
- Logs all events to CloudWatch (structured JSON)
"""
import json
import os
import sys

sys.path.insert(0, "/var/task")

from shared.aws_clients import get_sns_client
from shared.logger import get_logger

log = get_logger("alerter")

ALERTS_TOPIC_ARN = os.environ["ALERTS_TOPIC_ARN"]


def build_message(metrics: dict) -> str:
    ticker = metrics.get("ticker", "UNKNOWN")
    reason = metrics.get("alert_reason", "")
    rsi = metrics.get("rsi", "n/a")
    vol = metrics.get("volatility", "n/a")
    sma5 = metrics.get("sma_5", "n/a")
    sma20 = metrics.get("sma_20", "n/a")
    vwap = metrics.get("vwap", "n/a")
    period_end = metrics.get("window_end", "n/a")

    return (
        f"🚨 MARKET ALERT — {ticker}\n"
        f"──────────────────────────\n"
        f"Reason   : {reason}\n"
        f"RSI      : {rsi}\n"
        f"Volatility: {vol}\n"
        f"SMA-5    : {sma5}\n"
        f"SMA-20   : {sma20}\n"
        f"VWAP     : {vwap}\n"
        f"Period end: {period_end}\n"
        f"Record ID : {metrics.get('record_id', '')}\n"
    )


def build_subject(metrics: dict) -> str:
    ticker = metrics.get("ticker", "UNKNOWN")
    reason = metrics.get("alert_reason", "Alert")[:80]
    return f"[fintech-pipeline] Alert: {ticker} — {reason}"


def handler(event: dict, context) -> dict:
    sns = get_sns_client()
    alerts_sent = 0
    skipped = 0

    for sqs_record in event.get("Records", []):
        body = json.loads(sqs_record["body"])

        ticker = body.get("ticker", "?")
        record_id = body.get("record_id", "?")
        alert_triggered = body.get("alert_triggered", False)

        log.info({
            "event": "record_received",
            "ticker": ticker,
            "record_id": record_id,
            "alert_triggered": alert_triggered,
        })

        if not alert_triggered:
            skipped += 1
            continue

        message = build_message(body)
        subject = build_subject(body)

        try:
            sns.publish(
                TopicArn=ALERTS_TOPIC_ARN,
                Message=message,
                Subject=subject,
                MessageAttributes={
                    "ticker": {"DataType": "String", "StringValue": ticker},
                    "alert_reason": {
                        "DataType": "String",
                        "StringValue": body.get("alert_reason", ""),
                    },
                },
            )
            log.info({
                "event": "alert_sent",
                "ticker": ticker,
                "record_id": record_id,
                "reason": body.get("alert_reason"),
            })
            alerts_sent += 1
        except Exception as exc:
            log.error({
                "event": "sns_publish_error",
                "ticker": ticker,
                "error": str(exc),
            })
            raise

    return {
        "statusCode": 200,
        "alerts_sent": alerts_sent,
        "skipped": skipped,
    }
