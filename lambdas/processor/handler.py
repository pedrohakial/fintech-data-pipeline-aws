"""
Lambda: Processor
=================
Triggered by SQS (batch from Ingestion Lambda).
- Receives price records for one or more tickers
- Computes SMA-5, SMA-20, EMA-12, Volatility, VWAP, RSI-14
- Writes MarketMetrics to DynamoDB
- Publishes result envelope to the Alerter SQS queue
"""
import json
import os
import sys
from decimal import Decimal
from typing import Any

sys.path.insert(0, "/var/task")

import pandas as pd

from shared.aws_clients import get_dynamodb_table, get_sqs_client
from shared.logger import get_logger
from shared.metrics import (
    compute_ema,
    compute_rsi,
    compute_sma,
    compute_volatility,
    compute_vwap,
)
from shared.models import MarketMetrics, PriceRecord

log = get_logger("processor")

METRICS_TABLE = os.environ["METRICS_DYNAMODB_TABLE"]
ALERTER_QUEUE_URL = os.environ["ALERTER_QUEUE_URL"]

# Alert thresholds
RSI_OVERBOUGHT = Decimal(os.environ.get("RSI_OVERBOUGHT", "70"))
RSI_OVERSOLD = Decimal(os.environ.get("RSI_OVERSOLD", "30"))
VOLATILITY_THRESHOLD = Decimal(os.environ.get("VOLATILITY_THRESHOLD", "0.4"))  # 40% ann.


def build_dataframe(raw_records: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(raw_records)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)
    for col in ("open", "high", "low", "close"):
        df[col] = df[col].astype(float)
    df["volume"] = df["volume"].astype(int)
    return df


def check_alerts(m: MarketMetrics) -> tuple[bool, str]:
    reasons = []
    if m.rsi is not None:
        if m.rsi >= RSI_OVERBOUGHT:
            reasons.append(f"RSI overbought ({m.rsi})")
        elif m.rsi <= RSI_OVERSOLD:
            reasons.append(f"RSI oversold ({m.rsi})")
    if m.volatility is not None and m.volatility >= VOLATILITY_THRESHOLD:
        reasons.append(f"High volatility ({m.volatility:.2%})")
    if m.sma_5 is not None and m.sma_20 is not None:
        if m.sma_5 > m.sma_20 * Decimal("1.02"):
            reasons.append("Golden cross (SMA5 > SMA20 +2%)")
        elif m.sma_5 < m.sma_20 * Decimal("0.98"):
            reasons.append("Death cross (SMA5 < SMA20 -2%)")
    triggered = bool(reasons)
    return triggered, "; ".join(reasons)


def process_ticker(ticker: str, df: pd.DataFrame) -> MarketMetrics:
    close = df["close"]
    volume = df["volume"]

    m = MarketMetrics(ticker=ticker)
    m.window_start = df["timestamp"].iloc[0].to_pydatetime()
    m.window_end = df["timestamp"].iloc[-1].to_pydatetime()
    m.sma_5 = compute_sma(close, 5)
    m.sma_20 = compute_sma(close, 20)
    m.ema_12 = compute_ema(close, 12)
    m.volatility = compute_volatility(close)
    m.vwap = compute_vwap(close, volume)
    m.rsi = compute_rsi(close)
    m.alert_triggered, m.alert_reason = check_alerts(m)
    return m


def write_to_dynamodb(table: Any, metrics: MarketMetrics) -> None:
    item = metrics.to_dynamodb_item()
    # DynamoDB requires Decimal for numbers; nulls must be omitted
    clean = {k: Decimal(v) if isinstance(v, str) and _is_numeric(v) else v
             for k, v in item.items() if v is not None}
    table.put_item(Item=clean)


def _is_numeric(value: str) -> bool:
    try:
        Decimal(value)
        return True
    except Exception:
        return False


def handler(event: dict, context) -> dict:
    table = get_dynamodb_table(METRICS_TABLE)
    sqs = get_sqs_client()
    saved = 0

    for sqs_record in event.get("Records", []):
        body = json.loads(sqs_record["body"])
        source_key = body.get("source_key", "unknown")
        raw_records: list[dict] = body.get("records", [])

        log.info({"event": "batch_received", "source_key": source_key, "count": len(raw_records)})

        if not raw_records:
            continue

        df_all = build_dataframe(raw_records)

        for ticker, df_ticker in df_all.groupby("ticker"):
            try:
                metrics = process_ticker(str(ticker), df_ticker.reset_index(drop=True))
                write_to_dynamodb(table, metrics)

                # Forward to alerter queue
                sqs.send_message(
                    QueueUrl=ALERTER_QUEUE_URL,
                    MessageBody=json.dumps(metrics.to_dynamodb_item()),
                )

                log.info({
                    "event": "ticker_processed",
                    "ticker": ticker,
                    "record_id": metrics.record_id,
                    "alert": metrics.alert_triggered,
                    "rsi": str(metrics.rsi),
                    "volatility": str(metrics.volatility),
                })
                saved += 1
            except Exception as exc:
                log.error({"event": "ticker_error", "ticker": ticker, "error": str(exc)})
                raise

    return {"statusCode": 200, "metrics_saved": saved}
