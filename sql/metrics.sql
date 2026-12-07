-- Product metrics for the 10-minute home-services marketplace (SQLite).
-- Each query starts with "-- name: <id>"; src/analyze.py runs them by name.
-- "Baseline days" = pre-period + control days (no repositioning running).

-- name: funnel
-- Session funnel, all days. One row per step, counting sessions that reached it.
WITH steps(step, event) AS (
  VALUES (1, 'app_open'), (2, 'service_selected'), (3, 'eta_quoted'),
         (4, 'booking_confirmed'), (5, 'helper_arrived'), (6, 'job_completed'), (7, 'rated')
)
SELECT s.step, s.event, COUNT(DISTINCT e.session_id) AS sessions
FROM steps s LEFT JOIN events e ON e.event = s.event
GROUP BY s.step, s.event
ORDER BY s.step;

-- name: funnel_by_channel
-- Conversion of each step by acquisition channel.
SELECT c.channel,
       COUNT(DISTINCT CASE WHEN e.event = 'app_open' THEN e.session_id END)          AS opens,
       COUNT(DISTINCT CASE WHEN e.event = 'service_selected' THEN e.session_id END)  AS selected,
       COUNT(DISTINCT CASE WHEN e.event = 'no_supply_shown' THEN e.session_id END)   AS no_supply,
       COUNT(DISTINCT CASE WHEN e.event = 'booking_confirmed' THEN e.session_id END) AS confirmed,
       COUNT(DISTINCT CASE WHEN e.event = 'job_completed' THEN e.session_id END)     AS completed
FROM events e JOIN customers c USING (customer_id)
GROUP BY c.channel
ORDER BY opens DESC;

-- name: hourly_supply_gap
-- Baseline days. on_time_fulfilment = on-time bookings / sessions that selected a service.
-- It is the honest headline metric: SLA% among bookings hides users who saw "no helpers".
WITH sel AS (
  SELECT e.day, CAST(e.minute / 60 AS INT) AS hour, e.session_id
  FROM events e JOIN experiment_days x USING (day)
  WHERE e.event = 'service_selected' AND x.variant IN ('pre', 'control')
)
-- EXISTS uses the events(session_id) index. (A CTE of no-supply sessions has no index, so
-- joining to it scans every row for every session: ~60M comparisons, 25x slower.)
SELECT sel.hour,
       COUNT(*) AS selected,
       ROUND(AVG(EXISTS (SELECT 1 FROM events n
                         WHERE n.session_id = sel.session_id AND n.event = 'no_supply_shown')), 4) AS no_supply_rate,
       ROUND(AVG(b.sla_met), 4)                                          AS sla_rate_of_bookings,
       ROUND(1.0 * SUM(COALESCE(b.sla_met, 0)) / COUNT(*), 4)            AS on_time_fulfilment
FROM sel
LEFT JOIN bookings b USING (session_id)
GROUP BY sel.hour
ORDER BY sel.hour;

-- name: zone_hour_fulfilment
-- Baseline days: on-time fulfilment by zone x hour (heatmap).
WITH sel AS (
  SELECT e.session_id, CAST(e.minute / 60 AS INT) AS hour, c.zone_id
  FROM events e
  JOIN experiment_days x USING (day)
  JOIN customers c USING (customer_id)
  WHERE e.event = 'service_selected' AND x.variant IN ('pre', 'control')
)
SELECT z.zone, z.tier, sel.hour, COUNT(*) AS selected,
       ROUND(1.0 * SUM(COALESCE(b.sla_met, 0)) / COUNT(*), 4) AS on_time_fulfilment
FROM sel JOIN zones z USING (zone_id) LEFT JOIN bookings b USING (session_id)
GROUP BY z.zone, z.tier, sel.hour
ORDER BY z.zone, sel.hour;

-- name: repeat_by_first_experience
-- Does the first booking's arrival time predict a second booking within 14 days?
-- Only first bookings on day <= 41 so every customer has a full 14-day window.
-- LEAD() reads the second booking's day in the same pass (no per-customer re-scan).
WITH ranked AS (
  SELECT customer_id, day, status, actual_eta_min,
         ROW_NUMBER() OVER w AS n, LEAD(day) OVER w AS next_day
  FROM bookings
  WINDOW w AS (PARTITION BY customer_id ORDER BY day, confirm_min)
)
SELECT CASE WHEN status = 'cancelled' THEN '4 cancelled (late)'
            WHEN actual_eta_min <= 10 THEN '1 on time (<=10 min)'
            WHEN actual_eta_min <= 20 THEN '2 late (10-20 min)'
            ELSE '3 very late (>20 min)' END AS first_experience,
       COUNT(*) AS customers,
       ROUND(AVG(next_day IS NOT NULL AND next_day - day <= 14), 4) AS repeat_14d
FROM ranked
WHERE n = 1 AND day <= 41
GROUP BY 1
ORDER BY 1;

-- name: cohort_retention
-- Weekly cohorts by week of first completed booking; share with a completed booking in week k.
WITH done AS (SELECT customer_id, day / 7 AS week FROM bookings WHERE status = 'completed'),
cohort AS (SELECT customer_id, MIN(week) AS cohort_week FROM done GROUP BY customer_id),
activity AS (SELECT DISTINCT d.customer_id, c.cohort_week, d.week - c.cohort_week AS week_k
             FROM done d JOIN cohort c USING (customer_id))
SELECT a.cohort_week, a.week_k,
       COUNT(*) AS active,
       ROUND(1.0 * COUNT(*) / (SELECT COUNT(*) FROM cohort c2 WHERE c2.cohort_week = a.cohort_week), 4) AS retention
FROM activity a
GROUP BY a.cohort_week, a.week_k
ORDER BY a.cohort_week, a.week_k;

-- name: channel_retention
-- Share of customers (first completed booking in weeks 0-3) still booking k weeks later, by channel.
WITH done AS (SELECT customer_id, day / 7 AS week FROM bookings WHERE status = 'completed'),
cohort AS (SELECT customer_id, MIN(week) AS cohort_week FROM done GROUP BY customer_id HAVING MIN(week) <= 3),
activity AS (SELECT DISTINCT d.customer_id, d.week - c.cohort_week AS week_k
             FROM done d JOIN cohort c USING (customer_id) WHERE d.week - c.cohort_week <= 4)
SELECT cu.channel, a.week_k,
       ROUND(1.0 * COUNT(*) / (SELECT COUNT(*) FROM cohort c2 JOIN customers cu2 USING (customer_id)
                               WHERE cu2.channel = cu.channel), 4) AS retention
FROM activity a JOIN customers cu USING (customer_id)
GROUP BY cu.channel, a.week_k
ORDER BY cu.channel, a.week_k;

-- name: rating_by_lateness
SELECT CASE WHEN actual_eta_min <= 10 THEN '1 on time' WHEN actual_eta_min <= 20 THEN '2 late 10-20'
            ELSE '3 very late >20' END AS arrival,
       COUNT(rating) AS ratings, ROUND(AVG(rating), 2) AS avg_rating,
       ROUND(AVG(rating <= 3), 4) AS share_3_or_less
FROM bookings WHERE status = 'completed'
GROUP BY 1 ORDER BY 1;

-- name: helper_onboarding_funnel
SELECT channel,
       COUNT(*)                     AS applied,
       COUNT(docs_day)              AS docs_submitted,
       COUNT(verified_day)          AS verified,
       COUNT(trained_day)           AS trained,
       COUNT(first_job_day)         AS first_job,
       SUM(active_day30)            AS active_day30,
       ROUND(1.0 * SUM(active_day30) / COUNT(*), 4) AS applied_to_active
FROM helper_applicants
GROUP BY channel
ORDER BY applied_to_active DESC;

-- name: verification_wait
-- Verified applicants: does a longer background-check wait lose them before training?
SELECT CASE WHEN verification_wait_days <= 3 THEN '1-3 days'
            WHEN verification_wait_days <= 5 THEN '4-5 days'
            WHEN verification_wait_days <= 7 THEN '6-7 days'
            ELSE '8+ days' END AS wait,
       COUNT(*) AS verified, ROUND(AVG(trained_day IS NOT NULL), 4) AS trained_rate
FROM helper_applicants WHERE verified_day IS NOT NULL
GROUP BY 1 ORDER BY 1;

-- name: experiment_days
-- One row per experiment day (weeks 5-8): the unit of randomisation in the switchback.
WITH d AS (SELECT day, variant FROM experiment_days WHERE variant <> 'pre'),
ev AS (
  SELECT day,
         SUM(event = 'service_selected')  AS selected,
         SUM(event = 'no_supply_shown')   AS no_supply,
         SUM(event = 'eta_quoted')        AS quoted,
         SUM(event = 'booking_confirmed') AS confirmed
  FROM events GROUP BY day
),
bk AS (
  SELECT day, SUM(sla_met) AS on_time, SUM(status = 'cancelled') AS cancelled,
         SUM(CASE WHEN status = 'completed' THEN price_rs ELSE 0 END) AS gmv_rs
  FROM bookings GROUP BY day
),
rl AS (SELECT day, COUNT(*) AS relocations, SUM(cost_rs) AS relocation_cost_rs FROM relocations GROUP BY day)
SELECT d.day, d.day / 7 AS week, d.variant, ev.selected, ev.no_supply, ev.quoted, ev.confirmed,
       bk.on_time, bk.cancelled, bk.gmv_rs,
       COALESCE(rl.relocations, 0) AS relocations, COALESCE(rl.relocation_cost_rs, 0) AS relocation_cost_rs
FROM d JOIN ev USING (day) JOIN bk USING (day) LEFT JOIN rl USING (day)
ORDER BY d.day;
