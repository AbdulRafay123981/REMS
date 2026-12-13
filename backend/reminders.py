"""Background worker for durable visit reminders.

Run separately from the Flask web process:
    python -m backend.reminders
"""
import os
import signal
import time

from backend.database import db_init, process_due_visit_reminders

_running = True


def _stop_worker(signum, frame):
    global _running
    _running = False


def run_worker():
    interval = max(10, int(os.environ.get("REMS_REMINDER_INTERVAL_SECONDS", "60")))
    db_init()
    signal.signal(signal.SIGINT, _stop_worker)
    signal.signal(signal.SIGTERM, _stop_worker)
    print(f"REMS visit reminder worker running (poll interval: {interval}s)")
    while _running:
        try:
            delivered = process_due_visit_reminders()
            if delivered:
                print(f"Delivered {delivered} visit reminder(s)")
        except Exception as error:
            # Keep the worker alive; the due reminders remain pending for retry.
            print(f"Reminder processing failed: {error}")
        for _ in range(interval):
            if not _running:
                break
            time.sleep(1)


if __name__ == "__main__":
    run_worker()
