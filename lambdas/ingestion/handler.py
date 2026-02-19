"""
Lambda: Ingestion
=================
Triggered by S3 ObjectCreated events.
- Downloads the CSV from S3
- Validates & parses price records
- Forwards a batch message to the Processor SQS queue
"""
import csv
import io
import json
import os
import sys

# Allow imports from repo root when running inside Lambda zip
sys.path.insert(0, "/var/task")

from shared.aws_clients import get_s3_client, get_sqs_client
from shared.logger import get_logger
from shared.models import PriceRecord

log = get_logger("ingestion")

PROCESSOR_QUEUE_URL = os.environ["PROCESSOR_QUEUE_URL"]
MAX_BATCH_SIZE = int(os.environ.get("INGESTION_BATCH_SIZE", "500"))


def parse_csv(content: str) -> list[PriceRecord]:
    """Parse CSV content into a list of PriceRecord objects."""
    reader = csv.DictReader(io.StringIO(content))
    records: list[PriceRecord] = []
    for i, row in enumerate(reader):
        try:
            records.append(PriceRecord.from_dict(row))
        except (KeyError, ValueError, TypeError) as exc:
            log.warning({"event": "row_skipped", "row": i, "reason": str(exc)})
    return records


def send_to_queue(sqs, records: list[PriceRecord], source_key: str) -> int:
    """Send records in batches of 10 (SQS limit) and return total sent."""
    payload = {
        "source_key": source_key,
        "records": [
            {
                "ticker": r.ticker,
                "timestamp": r.timestamp.isoformat(),
                "open": str(r.open),
                "high": str(r.high),
                "low": str(r.low),
                "close": str(r.close),
                "volume": r.volume,
            }
            for r in records
        ],
    }
    sqs.send_message(
        QueueUrl=PROCESSOR_QUEUE_URL,
        MessageBody=json.dumps(payload),
        MessageGroupId="ingestion",           # for FIFO queues
        MessageDeduplicationId=source_key.replace("/", "_"),
    )
    return len(records)


def handler(event: dict, context) -> dict:
    s3 = get_s3_client()
    sqs = get_sqs_client()
    processed = 0

    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]

        log.info({"event": "file_received", "bucket": bucket, "key": key})

        try:
            response = s3.get_object(Bucket=bucket, Key=key)
            content = response["Body"].read().decode("utf-8")
        except Exception as exc:
            log.error({"event": "s3_read_error", "key": key, "error": str(exc)})
            raise

        records = parse_csv(content)
        if not records:
            log.warning({"event": "empty_file", "key": key})
            continue

        # Truncate to avoid oversized SQS messages
        batch = records[:MAX_BATCH_SIZE]
        count = send_to_queue(sqs, batch, source_key=key)
        processed += count

        log.info({
            "event": "batch_queued",
            "key": key,
            "total_rows": len(records),
            "queued": count,
        })

    return {"statusCode": 200, "processed": processed}
