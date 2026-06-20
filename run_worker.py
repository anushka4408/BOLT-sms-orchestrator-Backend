# /run_worker.py

from app.workers.orchestrator import start_worker

if __name__ == "__main__":
    start_worker()