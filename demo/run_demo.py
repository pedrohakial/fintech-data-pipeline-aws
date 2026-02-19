#!/usr/bin/env python3
"""
Fintech demo runner
- prints ANSI art
- ensures repo src is on PYTHONPATH so imports work in demo
- ensures venv and deps
- runs local handler to process sample_trades.csv
- starts minimal API server and shows latest indicators
Usage: python3 demo/run_demo.py
"""
import os
import sys
# ensure src is discoverable
ROOT_DIR = os.path.dirname(os.path.dirname(__file__))
SRC_DIR = os.path.join(ROOT_DIR, 'src')
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import subprocess
import time
import signal
import requests
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_HOST = '127.0.0.1'
API_PORT = 9000
API_URL = f'http://{API_HOST}:{API_PORT}'

ANSI = r"""
\033[1;33m
  _____ _ _       _   _       _   _ _ _            
 |  ___(_) | __ _| |_| |__   | | | (_) |_ ___ _ __ 
 | |_  | | |/ _` | __| '_ \  | | | | | __/ _ \ '__|
 |  _| | | | (_| | |_| | | | \ \_/ / | ||  __/ |   
 |_|   |_|_|\__,_|\__|_| |_|  \___/|_|\__\___|_|   
                                                 
\033[0m
"""

BANNER = """
Fintech Pipeline — Live demo
"""


def ensure_venv():
    venv = ROOT / '.venv'
    if not venv.exists():
        print('Creating virtualenv (.venv)...')
        subprocess.check_call([sys.executable, '-m', 'venv', str(venv)])
    pip = str(venv / 'bin' / 'pip')
    python = str(venv / 'bin' / 'python')
    return pip, python


def install_requirements(pip):
    req = ROOT / 'requirements.txt'
    if req.exists():
        print('Installing requirements...')
        subprocess.check_call([pip, 'install', '-r', str(req)])
    else:
        print('No requirements.txt found — assuming deps are present')


def run_handler(python):
    demo_csv = ROOT / 'demo' / 'sample_trades.csv'
    if not demo_csv.exists():
        print('No sample_trades.csv found; aborting handler run')
        return
    print('Running local handler to process demo/sample_trades.csv...')
    cmd = [python, '-c', "from handlers.process_trades import handle_file; handle_file('demo/sample_trades.csv'); print('Handler finished')"]
    subprocess.check_call(cmd, cwd=str(ROOT))


def start_api(python):
    print('Starting minimal API (uvicorn)...')
    cmd = [python, '-m', 'uvicorn', 'src.api:app', '--host', API_HOST, '--port', str(API_PORT)]
    p = subprocess.Popen(cmd, cwd=str(ROOT))
    for _ in range(20):
        try:
            r = requests.get(API_URL + '/indicators/latest', timeout=1)
            if r.status_code == 200:
                print('API is responding')
                return p
        except Exception:
            pass
        time.sleep(0.5)
    print('API did not respond in time; continuing')
    return p


def pretty_get(path):
    url = API_URL + path
    print(f'GET {url}')
    r = requests.get(url, timeout=5)
    try:
        data = r.json()
        print(json.dumps(data, indent=2, ensure_ascii=False))
    except Exception:
        print(r.text)


def main():
    print(ANSI)
    print(BANNER)
    pip, python = ensure_venv()
    install_requirements(pip)
    run_handler(python)
    p = start_api(python)
    try:
        time.sleep(0.5)
        pretty_get('/indicators/latest')
        print('\nOpen http://127.0.0.1:9000/docs in your browser to explore endpoints.')
        input('\nPress Enter when done to stop the demo and kill the API...')
    finally:
        if p and p.poll() is None:
            print('Stopping API...')
            p.send_signal(signal.SIGINT)
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()

if __name__ == '__main__':
    main()
