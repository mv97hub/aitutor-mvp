"""Concurrent prompt writes keep both records."""

from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from time import monotonic, sleep
from uuid import UUID

from sqlalchemy import func, select, text

from app.database import SessionLocal
from app.kc import append_kc_model_prompt
from app.models import KcSession
from tests.goals_helpers import _storm, _wipe_zz, client, ready_one_lesson


def test_concurrent_provider_calls_keep_both_prompt_records():
    _wipe_zz()
    course_id, node_id = ready_one_lesson(code="zz-lost-prompt-history", title="ZZ lost prompt")
    try:
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(_storm().id), "course_id": course_id, "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        session_id = UUID(opened.json()["id"])
        pid = Queue()

        def second_call():
            with SessionLocal.begin() as second:
                pid.put(second.scalar(select(func.pg_backend_pid())))
                return append_kc_model_prompt(second, second.get(KcSession, session_id), "retry", [], "model").seq

        with SessionLocal() as first, ThreadPoolExecutor(max_workers=1) as executor:
            first_pid = first.scalar(select(func.pg_backend_pid()))
            initial = append_kc_model_prompt(first, first.get(KcSession, session_id), "original", [], "model").seq
            delayed = executor.submit(second_call)
            try:
                other_pid = pid.get(timeout=5)
                deadline = monotonic() + 5
                while first_pid not in first.scalar(text("select pg_blocking_pids(:pid)"), {"pid": other_pid}):
                    assert monotonic() < deadline, "second write never waited on the first"
                    sleep(0.01)
            finally:
                first.commit()
            assert delayed.result(timeout=5) == initial + 1
    finally:
        _wipe_zz()
