#!/bin/bash
# Run Fintech pipeline demo (local handler invocation)
set -e
cd "$(dirname "$0")/.."
# display ASCII art
cat demo/ascii_art.txt

python3 -m venv .venv || true
source .venv/bin/activate
pip install -r requirements.txt || true

# process sample trades CSV with local handler
python -c "from handlers.process_trades import handle_file; print('Processing sample_trades.csv...'); handle_file('demo/sample_trades.csv'); print('Done.')"

# start minimal FastAPI to serve results (if present)
uvicorn src.api:app --host 127.0.0.1 --port 9000 &
PID=$!
sleep 1
curl -sS http://127.0.0.1:9000/indicators/latest | jq

echo "Kill server: kill $PID"
