"""One-time backfill for kc_course_runs.completed_at.

A child whose current course is finished gets that time on their latest run
only. Older runs stay empty. A test child is left alone. Starts after this
column exists are stamped in the session-close path, not here.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

# Latest run of a non-test child whose every target lesson is settled.
# The stamp is that child's latest session time for the course.
BACKFILL_COMPLETED_RUNS_SQL = """
WITH targets AS (
    SELECT g.id AS goal_id,
           (elem.value #>> '{}')::uuid AS kc_id
    FROM kc_goals AS g
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(COALESCE(g.target_kc_ids, '[]'::json)::jsonb) = 'array'
            THEN COALESCE(g.target_kc_ids, '[]'::json)::jsonb
            ELSE '[]'::jsonb
        END
    ) AS elem(value)
    WHERE (elem.value #>> '{}') ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
),
settled AS (
    SELECT st.student_id, st.kc_id
    FROM kc_states AS st
    WHERE st.status IN ('known', 'fragile')
       OR COALESCE(st.result->>'verdict', '') = 'unassessed'
),
complete_pairs AS (
    SELECT s.id AS student_id, t.goal_id
    FROM students AS s
    JOIN targets AS t ON TRUE
    LEFT JOIN settled
      ON settled.student_id = s.id
     AND settled.kc_id = t.kc_id
    WHERE s.is_test IS FALSE
    GROUP BY s.id, t.goal_id
    HAVING COUNT(t.kc_id) > 0
       AND COUNT(t.kc_id) = COUNT(settled.kc_id)
),
latest_sessions AS (
    SELECT student_id, goal_id, MAX(updated_at) AS updated_at
    FROM kc_sessions
    GROUP BY student_id, goal_id
),
picked AS (
    SELECT DISTINCT ON (r.student_id, r.goal_id)
           r.id AS run_id,
           r.completed_at,
           sess.updated_at
    FROM kc_course_runs AS r
    JOIN complete_pairs AS p
      ON p.student_id = r.student_id
     AND p.goal_id = r.goal_id
    JOIN latest_sessions AS sess
      ON sess.student_id = r.student_id
     AND sess.goal_id = r.goal_id
    ORDER BY r.student_id, r.goal_id, r.created_at DESC, r.id DESC
)
UPDATE kc_course_runs AS run
SET completed_at = picked.updated_at
FROM picked
WHERE run.id = picked.run_id
  AND picked.completed_at IS NULL
  AND picked.updated_at IS NOT NULL
"""


def backfill_completed_runs(db: Session) -> None:
    db.execute(text(BACKFILL_COMPLETED_RUNS_SQL))
