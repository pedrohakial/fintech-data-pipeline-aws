# 📈 fintech-data-pipeline-aws

[![CI](https://github.com/pedrohakial/fintech-data-pipeline-aws/actions/workflows/ci.yml/badge.svg)](https://github.com/pedrohakial/fintech-data-pipeline-aws/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/release/python-3120/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Code style: ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

> **Event-driven financial market data pipeline on AWS** — the type of system powering real-time investment decisions at scale.

Production-grade serverless pipeline that ingests raw OHLCV (Open/High/Low/Close/Volume) data, computes key technical indicators, persists results to DynamoDB, and fires alerts via SNS when market signals trigger — all with full observability through CloudWatch and X-Ray.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           AWS Cloud (us-east-1)                             │
│                                                                             │
│  ┌──────────────┐   S3 Event    ┌─────────────────┐                        │
│  │   S3 Bucket  │ ──────────►  │ Lambda: Ingestion│                        │
│  │  raw/*.csv   │              │                  │                        │
│  └──────────────┘              │ • Parse CSV      │                        │
│                                │ • Validate rows  │                        │
│                                │ • Batch records  │                        │
│                                └────────┬─────────┘                        │
│                                         │ SQS FIFO                         │
│                                         ▼                                  │
│                                ┌─────────────────┐    ┌──────────────────┐ │
│                                │ Lambda: Processor│    │    DynamoDB      │ │
│                                │                  │───►│  market-metrics  │ │
│                                │ • SMA-5 / SMA-20 │    │                  │ │
│                                │ • EMA-12         │    │ PK: record_id    │ │
│                                │ • Volatility     │    │ GSI: ticker+time │ │
│                                │ • VWAP           │    └──────────────────┘ │
│                                │ • RSI-14         │                        │
│                                │ • Alert check    │                        │
│                                └────────┬─────────┘                        │
│                                         │ SQS Standard                     │
│                                         ▼                                  │
│                                ┌─────────────────┐    ┌──────────────────┐ │
│                                │ Lambda: Alerter  │    │    SNS Topic     │ │
│                                │                  │───►│  market-alerts   │ │
│                                │ • Filter alerts  │    │                  │ │
│                                │ • Format message │    │ Email / Webhook  │ │
│                                │ • Publish to SNS │    └──────────────────┘ │
│                                └──────────────────┘                        │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  Observability: CloudWatch Logs + Metrics + Dashboards + X-Ray      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 🔄 Data Flow

1. **Ingest** — Partner/feed drops a CSV (`raw/YYYY-MM-DD.csv`) into S3 with OHLCV rows per ticker
2. **Parse** — Ingestion Lambda validates, parses rows, batches them into an SQS FIFO message
3. **Process** — Processor Lambda computes financial metrics per ticker from the batch
4. **Persist** — Results land in DynamoDB (queryable by ticker + time via GSI)
5. **Alert** — Alerter Lambda reads processed envelopes; fires SNS notifications on signal triggers
6. **Observe** — Structured JSON logs in CloudWatch, distributed traces in X-Ray

## 📊 Financial Indicators

| Indicator | Description | Alert Threshold |
|-----------|-------------|-----------------|
| **SMA-5** | 5-period Simple Moving Average | Golden/Death cross vs SMA-20 |
| **SMA-20** | 20-period Simple Moving Average | ±2% divergence from SMA-5 |
| **EMA-12** | 12-period Exponential Moving Average | — |
| **Volatility** | Annualised historical volatility | > 40% |
| **VWAP** | Volume-Weighted Average Price | — |
| **RSI-14** | Relative Strength Index | > 70 (overbought) / < 30 (oversold) |

## 🛠️ Stack

- **Runtime:** Python 3.12
- **Compute:** AWS Lambda
- **Storage:** S3 (raw) + DynamoDB (processed, w/ TTL + PITR)
- **Messaging:** SQS FIFO (ingestion→processor) + SQS Standard (processor→alerter) + SNS
- **Observability:** CloudWatch Logs + Metrics + Dashboards + X-Ray
- **IaC:** Terraform ≥ 1.7 (S3 backend, remote state)
- **CI/CD:** GitHub Actions (lint → test → security → deploy w/ OIDC)
- **Data:** pandas 2.2 + numpy 1.26
- **Testing:** pytest + moto (100% mock AWS, no real infra needed)

## 📁 Project Structure

```
fintech-data-pipeline-aws/
├── lambdas/
│   ├── ingestion/          # S3-triggered CSV ingestor
│   │   ├── handler.py
│   │   └── requirements.txt
│   ├── processor/          # Metric calculator (SMA, EMA, RSI, Vol, VWAP)
│   │   ├── handler.py
│   │   └── requirements.txt
│   └── alerter/            # SQS consumer → SNS publisher
│       ├── handler.py
│       └── requirements.txt
├── shared/
│   ├── models.py           # PriceRecord, MarketMetrics dataclasses
│   ├── metrics.py          # Pure-Python financial metric functions
│   ├── aws_clients.py      # Centralised boto3 factory
│   └── logger.py           # Structured JSON logger (CloudWatch-friendly)
├── terraform/
│   ├── main.tf             # Provider + backend config
│   ├── variables.tf        # Input variables
│   ├── s3.tf               # S3 bucket + notification
│   ├── sqs_sns.tf          # SQS queues + DLQs + SNS topic
│   ├── dynamodb.tf         # Metrics table + GSI + PITR
│   ├── iam.tf              # Lambda execution role + least-privilege policies
│   ├── lambdas.tf          # Lambda functions + event source mappings + layer
│   ├── cloudwatch.tf       # Log groups + alarms + dashboard
│   └── outputs.tf          # ARNs, URLs, table names
├── tests/
│   ├── conftest.py         # Shared fixtures + env setup
│   ├── test_metrics.py     # Unit tests: SMA, EMA, RSI, Vol, VWAP
│   ├── test_ingestion.py   # Integration: S3 → Lambda → SQS (moto)
│   ├── test_processor.py   # Integration: SQS → Lambda → DynamoDB (moto)
│   └── test_alerter.py     # Integration: SQS → Lambda → SNS (moto)
├── sample_data/
│   ├── generate_sample.py  # Generates realistic OHLCV CSV
│   └── market_data_sample.csv
├── .github/workflows/
│   ├── ci.yml              # Lint + Test + Security + Terraform validate
│   └── deploy.yml          # Build + Terraform apply (OIDC, prod only)
├── pyproject.toml          # Ruff, pytest, mypy config
├── requirements-dev.txt    # Dev + test dependencies
└── README.md
```

## 🚀 Quick Start

### Prerequisites

- Python 3.12+
- AWS CLI configured (`aws configure`)
- Terraform ≥ 1.7
- `gh` CLI (for GitHub repo setup)

### Local Development & Testing

```bash
# Clone and set up
git clone https://github.com/pedrohakial/fintech-data-pipeline-aws
cd fintech-data-pipeline-aws

# Create virtual environment
python3.12 -m venv .venv && source .venv/bin/activate

# Install dev dependencies (includes moto for mock AWS)
pip install -r requirements-dev.txt

# Run all tests (no AWS credentials required — moto mocks everything)
pytest tests/ -v --cov=lambdas --cov=shared

# Generate sample data
python3 sample_data/generate_sample.py
```

### Deploy to AWS

```bash
# Build Lambda layer
mkdir -p .build/layer/python
pip install pandas numpy boto3 -t .build/layer/python
cd .build && zip -r deps-layer.zip layer/ && cd ..

# Package Lambda code
zip -r .build/ingestion.zip lambdas/ shared/ -x "**/__pycache__/*"
cp .build/ingestion.zip .build/processor.zip
cp .build/ingestion.zip .build/alerter.zip

# Deploy via Terraform
cd terraform
terraform init \
  -backend-config="bucket=your-tfstate-bucket" \
  -backend-config="key=fintech-pipeline/terraform.tfstate" \
  -backend-config="region=us-east-1"

terraform plan -var="alert_email=your@email.com"
terraform apply -var="alert_email=your@email.com"
```

### Trigger the Pipeline

```bash
# Upload a CSV to S3 → triggers the full pipeline
BUCKET=$(terraform -chdir=terraform output -raw raw_data_bucket)
aws s3 cp sample_data/market_data_sample.csv "s3://$BUCKET/raw/$(date +%Y-%m-%d).csv"

# Query processed metrics
TABLE=$(terraform -chdir=terraform output -raw metrics_table_name)
aws dynamodb scan --table-name "$TABLE" \
  --filter-expression "ticker = :t" \
  --expression-attribute-values '{":t":{"S":"PETR4"}}'
```

## 📐 Design Decisions

### Why SQS FIFO for ingestion→processor?
Ensures ordered, exactly-once processing of batches from the same source file. Prevents double-processing if S3 fires duplicate events.

### Why DynamoDB over RDS?
Pipeline is write-heavy and query patterns are simple (by `record_id` or `ticker+time`). DynamoDB's PAY_PER_REQUEST billing + TTL + PITR is optimal for this workload — no connection pooling or VPC overhead.

### Why separate Alerter Lambda?
Decouples alert logic from metric calculation. The Processor can scale independently from notification delivery, and the Alerter's DLQ ensures no alert is silently dropped.

### Least-privilege IAM
Each Lambda role uses fine-grained inline policies — no `*` actions, resources scoped to specific ARNs. S3, SQS, DynamoDB, and SNS permissions are all separate statements.

---

## 🧪 Test Coverage

Tests use **moto** to mock all AWS services locally — no real AWS account needed for CI.

| Module | Coverage |
|--------|----------|
| `shared/metrics.py` | SMA, EMA, RSI, Volatility, VWAP — all edge cases |
| `lambdas/ingestion` | Happy path, malformed CSV, empty files |
| `lambdas/processor` | DynamoDB write, SQS forward, alert detection |
| `lambdas/alerter` | SNS publish, skip non-alerts, mixed batches |

---

## 📄 License

MIT — see [LICENSE](LICENSE).

---

*Built as part of Pedro's fintech portfolio — showcasing the kind of event-driven, cloud-native data infrastructure used in production at Brazilian asset management firms.*
