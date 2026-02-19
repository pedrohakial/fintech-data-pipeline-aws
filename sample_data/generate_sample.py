"""
Generate sample market data CSVs for local testing.
Run: python sample_data/generate_sample.py
"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

TICKERS = ["PETR4", "VALE3", "ITUB4", "BBDC4", "WEGE3"]
ROWS_PER_TICKER = 30
START_DATE = datetime(2024, 1, 2, 10, 0)
INTERVAL_MINUTES = 30


def generate(ticker: str, seed: int) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    price = rng.uniform(20.0, 120.0)
    timestamp = START_DATE
    for _ in range(ROWS_PER_TICKER):
        change = rng.gauss(0, 0.015) * price
        open_p = round(price, 2)
        close_p = round(max(price + change, 0.01), 2)
        high_p = round(max(open_p, close_p) * rng.uniform(1.0, 1.01), 2)
        low_p = round(min(open_p, close_p) * rng.uniform(0.99, 1.0), 2)
        volume = rng.randint(10_000, 5_000_000)
        rows.append({
            "ticker": ticker,
            "timestamp": timestamp.isoformat(),
            "open": open_p,
            "high": high_p,
            "low": low_p,
            "close": close_p,
            "volume": volume,
        })
        price = close_p
        timestamp += timedelta(minutes=INTERVAL_MINUTES)
    return rows


def main():
    out_dir = Path(__file__).parent
    all_rows: list[dict] = []
    for i, ticker in enumerate(TICKERS):
        all_rows.extend(generate(ticker, seed=i * 42))

    out_file = out_dir / "market_data_sample.csv"
    fieldnames = ["ticker", "timestamp", "open", "high", "low", "close", "volume"]
    with open(out_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"Generated {len(all_rows)} rows → {out_file}")


if __name__ == "__main__":
    main()
