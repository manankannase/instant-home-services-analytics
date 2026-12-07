"""Sanity checks on data/marketplace.db. Each check is a SQL query that must return 0.

Run: python tests/check_invariants.py   (after src/simulate.py). Exits 1 on any failure.
"""
import sqlite3
import sys
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "data" / "marketplace.db"

CHECKS = {
    "no helper is on two jobs at once": """
        SELECT COUNT(*) FROM bookings a JOIN bookings b
          ON a.helper_id = b.helper_id AND a.day = b.day AND a.booking_id < b.booking_id
         AND a.confirm_min < b.busy_end_min AND b.confirm_min < a.busy_end_min""",
    "jobs start inside the helper's shift, not in its last 30 min": """
        SELECT COUNT(*) FROM bookings b WHERE NOT EXISTS (
          SELECT 1 FROM helper_shifts s WHERE s.helper_id = b.helper_id AND s.day = b.day
             AND b.confirm_min >= s.start_min AND b.confirm_min < s.end_min - 30)""",
    "sla_met matches actual ETA <= 10 min": """
        SELECT COUNT(*) FROM bookings WHERE sla_met <> (actual_eta_min <= 10)""",
    "quoted ETA never exceeds the 30-min 'no helpers' cut-off": """
        SELECT COUNT(*) FROM bookings WHERE quoted_eta_min > 30 OR quoted_eta_min <= 0""",
    "one booking per confirmed session": """
        SELECT ABS((SELECT COUNT(*) FROM bookings) -
                   (SELECT COUNT(*) FROM events WHERE event = 'booking_confirmed'))""",
    "every confirmed session went through open -> select -> quote": """
        SELECT COUNT(*) FROM events c WHERE c.event = 'booking_confirmed' AND (
          SELECT COUNT(DISTINCT e.event) FROM events e WHERE e.session_id = c.session_id
             AND e.event IN ('app_open', 'service_selected', 'eta_quoted')) <> 3""",
    "no session is both quoted and shown 'no helpers'": """
        SELECT COUNT(*) FROM events a JOIN events b USING (session_id)
         WHERE a.event = 'eta_quoted' AND b.event = 'no_supply_shown'""",
    "events within a session are in time order": """
        WITH o(event, k) AS (VALUES ('app_open',1),('service_selected',2),('eta_quoted',3),('no_supply_shown',3),
                                    ('booking_confirmed',4),('helper_arrived',5),('cancelled',5),
                                    ('job_completed',6),('rated',7))
        SELECT COUNT(*) FROM events a JOIN o oa ON oa.event = a.event
          JOIN events b ON b.session_id = a.session_id JOIN o ob ON ob.event = b.event
         WHERE oa.k < ob.k AND a.minute > b.minute""",
    "completed and cancelled bookings match their events": """
        SELECT ABS((SELECT COUNT(*) FROM bookings WHERE status = 'completed') -
                   (SELECT COUNT(*) FROM events WHERE event = 'job_completed'))
             + ABS((SELECT COUNT(*) FROM bookings WHERE status = 'cancelled') -
                   (SELECT COUNT(*) FROM events WHERE event = 'cancelled'))""",
    "ratings are 1-5 and only on completed jobs": """
        SELECT COUNT(*) FROM bookings WHERE rating IS NOT NULL AND (rating NOT BETWEEN 1 AND 5 OR status <> 'completed')""",
    "no customer has a session before signing up": """
        SELECT COUNT(*) FROM events e JOIN customers c USING (customer_id) WHERE e.day < c.signup_day""",
    "every experiment week has both treatment and control days": """
        SELECT COUNT(*) FROM (SELECT day / 7 AS w, COUNT(DISTINCT variant) AS n FROM experiment_days
                              WHERE variant <> 'pre' GROUP BY w) WHERE n <> 2""",
    "helpers are only relocated on treatment days": """
        SELECT COUNT(*) FROM relocations r JOIN experiment_days x USING (day) WHERE x.variant <> 'treatment'""",
    "helper onboarding steps happen in order and need the step before": """
        SELECT COUNT(*) FROM helper_applicants WHERE
             (verified_day IS NOT NULL AND (docs_day IS NULL OR verified_day < docs_day))
          OR (trained_day IS NOT NULL AND (verified_day IS NULL OR trained_day < verified_day))
          OR (first_job_day IS NOT NULL AND (trained_day IS NULL OR first_job_day < trained_day))
          OR (active_day30 = 1 AND first_job_day IS NULL)""",
}


def main():
    if not DB.exists():
        sys.exit(f"No database at {DB}. Run: python3 src/simulate.py  (or just: python3 run.py)")
    failed = 0
    with sqlite3.connect(DB) as con:
        for name, sql in CHECKS.items():
            bad = con.execute(sql).fetchone()[0]
            print(f"{'PASS' if bad == 0 else 'FAIL'}  {name}" + ("" if bad == 0 else f"  ({bad} violations)"))
            failed += bad != 0
    print(f"\n{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
