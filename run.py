"""Start SMARTBUS FLOW:  python run.py   then open http://127.0.0.1:8000"""
import argparse

import uvicorn

from backend.main import create_app

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    print("Preparing models and warming up 30 simulated minutes...", flush=True)
    app = create_app()
    print(f"Open http://127.0.0.1:{args.port}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
