"""Requests must never wait for each other's database connection.

A page of exercise pictures once took every pooled connection; the requests that waited held
all the worker threads, so nobody could give a connection back and the panel stopped.
"""

from sqlalchemy import text

from app.db.session import SessionLocal

WORKER_THREADS = 40  # what the web server runs requests on


def test_every_worker_thread_can_hold_a_session_at_once():
    held = [SessionLocal() for _ in range(WORKER_THREADS + 5)]
    try:
        assert all(db.execute(text("SELECT 1")).scalar() == 1 for db in held)
    finally:
        for db in held:
            db.close()
