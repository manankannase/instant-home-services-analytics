"""Simulate 8 weeks of a 10-minute home-services marketplace in one city slice.

Writes data/marketplace.db (SQLite). Every row is synthetic. The behavioural
assumptions that drive the results are the constants below and are listed in
docs/ASSUMPTIONS.md, so any "finding" can be traced to the assumption behind it.

Run: python src/simulate.py
"""
import math
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7
DAYS = 56
EXP_START = 28            # days 28-55: switchback experiment (weeks 5-8)
ZONE_KM = 2.0             # 4 x 3 grid of 2 km zones
SPEED_KMPH = 18           # scooter, city traffic
ROAD_FACTOR = 1.35        # straight line -> road distance
PARK_MIN = 2.0            # parking + lift
SLA_MIN = 10.0
MAX_QUOTE_MIN = 30.0      # beyond this the app shows "no helpers nearby"
N_HELPERS = 110
ABSENT_P = 0.15
RELOCATION_RS_PER_KM = 6

# Shift windows in minutes from midnight. "split" (7-11 + 16-20) is only used in what-if scenarios.
SHIFTS = {
    "morning": [(7 * 60, 14 * 60)],
    "mid": [(10 * 60, 18 * 60)],
    "evening": [(14 * 60, 21 * 60)],
    "split": [(7 * 60, 11 * 60), (16 * 60, 20 * 60)],
}
SHIFT_MIX = {"morning": 0.45, "mid": 0.20, "evening": 0.35}

# Per-task services: (share of demand, minutes, price in rupees)
SERVICES = {
    "utensils": (0.40, 30, 59),
    "cleaning": (0.35, 60, 119),
    "laundry": (0.15, 45, 89),
    "kitchen_prep": (0.10, 60, 129),
}

# Acquisition channels: (share of signups, base sessions per week, first-confirm boost)
CHANNELS = {
    "referral": (0.25, 1.6, 0.00),
    "organic": (0.20, 1.3, 0.00),
    "paid_social": (0.35, 1.0, 0.00),
    "re1_first_visit_offer": (0.20, 1.1, 0.13),
}

P_SELECT = 0.82           # app_open -> service_selected
P_CONFIRM = 0.80          # eta_quoted -> booking_confirmed when ETA <= 10 min
ETA_DECAY_MIN = 15        # confirm prob decays exp(-(eta-10)/15) above 10 min

# Experience -> (sessions multiplier, churn probability). Encoded assumption.
EXPERIENCE = {
    "drop_select": (1.00, 0.02),
    "no_supply": (0.85, 0.05),
    "drop_confirm": (1.00, 0.03),
    "cancelled": (0.60, 0.15),
    "on_time": (1.03, 0.015),
    "late": (0.90, 0.04),           # 10-20 min
    "very_late": (0.70, 0.10),      # > 20 min
}
OFFER_EXTRA_CHURN = 0.12  # first-visit-offer users churn more after their first job

RATING_P = {  # P(stars 5..1)
    "on_time": [0.72, 0.20, 0.05, 0.02, 0.01],
    "late": [0.45, 0.30, 0.15, 0.06, 0.04],
    "very_late": [0.20, 0.25, 0.25, 0.15, 0.15],
}

rng = np.random.default_rng(SEED)  # reseeded by simulate()
ROOT = Path(__file__).resolve().parents[1]


def make_zones():
    rows = []
    for i in range(12):
        gx, gy = i % 4, i // 4
        central = gx in (1, 2)
        rows.append({
            "zone_id": i,
            "zone": f"Z{i + 1:02d}",
            "tier": "central" if central else "peripheral",
            "x0": gx * ZONE_KM,
            "y0": gy * ZONE_KM,
            # demand concentrates in central zones, helpers live in peripheral ones
            "demand_weight": (3.0 if central else 1.0) * rng.uniform(0.8, 1.2),
            "helper_home_weight": (0.6 if central else 1.6) * rng.uniform(0.8, 1.2),
        })
    z = pd.DataFrame(rows)
    z["demand_weight"] /= z["demand_weight"].sum()
    z["helper_home_weight"] /= z["helper_home_weight"].sum()
    return z


def point_in(x0, y0, zone_ids):
    """Random points inside the given zones. x0/y0 are numpy arrays of zone corners."""
    zone_ids = np.asarray(zone_ids)
    return (x0[zone_ids] + rng.uniform(0, ZONE_KM, len(zone_ids)),
            y0[zone_ids] + rng.uniform(0, ZONE_KM, len(zone_ids)))


def travel_min(x1, y1, x2, y2):
    return np.hypot(x1 - x2, y1 - y2) * ROAD_FACTOR / SPEED_KMPH * 60 + PARK_MIN


def zone_of(x, y):
    return (np.minimum(np.floor(y / ZONE_KM), 2) * 4 + np.minimum(np.floor(x / ZONE_KM), 3)).astype(int)


def session_minutes(n):
    kind = rng.choice(3, n, p=[0.55, 0.35, 0.10])
    m = np.where(kind == 0, rng.normal(9 * 60, 80, n),
                 np.where(kind == 1, rng.normal(18.5 * 60, 70, n), rng.uniform(7 * 60, 21 * 60, n)))
    return np.clip(m, 7 * 60, 21 * 60 - 1).round()


def experiment_schedule():
    """Switchback: within each week, randomise which days are treatment, balanced 3-4."""
    variant = {d: "pre" for d in range(EXP_START)}
    for week_start in range(EXP_START, DAYS, 7):
        days = list(range(week_start, min(week_start + 7, DAYS)))
        treat = set(rng.choice(days, size=len(days) // 2 + (week_start // 7) % 2, replace=False))
        variant.update({d: ("treatment" if d in treat else "control") for d in days})
    return variant


def simulate(seed=SEED, shift_mix=SHIFT_MIX, n_helpers=N_HELPERS, experiment=True):
    """experiment=False runs every day as control (used by scenarios.py)."""
    global rng
    rng = np.random.default_rng(seed)
    N_HELPERS = n_helpers
    zones = make_zones()
    zx0, zy0 = zones.x0.to_numpy(), zones.y0.to_numpy()
    centre_x, centre_y = zx0 + ZONE_KM / 2, zy0 + ZONE_KM / 2
    demand_p = zones.demand_weight.to_numpy()
    channel_p = np.array([c[0] for c in CHANNELS.values()])

    # helpers (fixed pool; see helper_applicants for the supply funnel)
    h_shift = rng.choice(list(shift_mix), N_HELPERS, p=list(shift_mix.values()))
    h_home = rng.choice(12, N_HELPERS, p=zones.helper_home_weight.values)
    hx_home, hy_home = point_in(zx0, zy0, h_home)
    helpers = pd.DataFrame({"helper_id": range(N_HELPERS), "home_zone": h_home, "shift": h_shift})
    win = [SHIFTS[s] + [(0, 0)] * (2 - len(SHIFTS[s])) for s in h_shift]
    s1, e1 = np.array([w[0][0] for w in win]), np.array([w[0][1] for w in win])
    s2, e2 = np.array([w[1][0] for w in win]), np.array([w[1][1] for w in win])

    def on_shift(t, tail=0):
        """Helpers inside a shift window at minute t, at least `tail` minutes before it ends."""
        return ((s1 <= t) & (t < e1 - tail)) | ((s2 <= t) & (t < e2 - tail))

    variant = experiment_schedule() if experiment else {d: "control" for d in range(DAYS)}
    service_names = list(SERVICES)
    service_p = [v[0] for v in SERVICES.values()]
    channel_names = list(CHANNELS)

    customers = []          # dicts
    cust_mult, cust_churned, cust_rate, cust_sessions = [], [], [], []
    events, bookings, shifts, relocations = [], [], [], []
    active = []             # customer ids that haven't churned, in signup order
    # service_selected counts per (day, zone, minute): the repositioning forecast reads a slice
    # instead of rescanning the whole history at every checkpoint
    demand = np.zeros((DAYS, 12, 24 * 60), dtype=np.int32)
    session_id = booking_id = 0

    for day in range(DAYS):
        # --- new signups (growing acquisition) ---
        n_new = rng.poisson(70 + 1.5 * day)
        for _ in range(n_new):
            ch = rng.choice(channel_names, p=channel_p)
            cid = len(customers)
            customers.append({"customer_id": cid, "signup_day": day, "channel": ch,
                              "zone_id": int(rng.choice(12, p=demand_p))})
            cust_mult.append(1.0); cust_churned.append(False)
            cust_rate.append(CHANNELS[ch][1] * rng.lognormal(0, 0.35)); cust_sessions.append(0)
            active.append(cid)

        # --- who opens the app today ---
        weekday_factor = 1.3 if day % 7 in (5, 6) else 1.0
        active = [cid for cid in active if not cust_churned[cid]]
        todays = []
        for cid in active:
            if customers[cid]["signup_day"] == day or rng.random() < cust_rate[cid] * cust_mult[cid] / 7 * weekday_factor:
                todays.append(cid)
        minutes = session_minutes(len(todays))
        order = np.argsort(minutes)

        # --- helper state for the day ---
        present = rng.random(N_HELPERS) > ABSENT_P
        hx, hy = hx_home.copy(), hy_home.copy()
        free_at = np.where(present, s1, 10**9).astype(float)
        for h in np.flatnonzero(present):
            for a, b in SHIFTS[h_shift[h]]:
                shifts.append((day, int(h), a, b))
        busy_min = np.zeros(N_HELPERS)

        def rebalance(t, who):
            """Move idle helpers from surplus to deficit zones using last-7-day demand share."""
            if variant[day] != "treatment" or len(who) == 0:
                return
            by_zone = demand[max(0, day - 7):day, :, t:t + 60].sum(axis=(0, 2))
            if by_zone.sum() == 0:
                return
            share = by_zone / by_zone.sum()
            target = share * len(who)
            cur_zone = zone_of(hx[who], hy[who])
            count = np.bincount(cur_zone, minlength=12).astype(float)
            moved = set()
            for _ in range(len(who)):
                deficit = target - count
                to_z, from_candidates = int(np.argmax(deficit)), np.flatnonzero(count - target >= 1)
                if deficit[to_z] < 1 or len(from_candidates) == 0:
                    break
                pool = [w for w in who if w not in moved and zone_of(hx[w], hy[w]) in from_candidates]
                if not pool:
                    break
                d = travel_min(hx[pool], hy[pool], centre_x[to_z], centre_y[to_z])
                h = pool[int(np.argmin(d))]
                from_z = int(zone_of(hx[h], hy[h]))
                km = math.hypot(hx[h] - centre_x[to_z], hy[h] - centre_y[to_z]) * ROAD_FACTOR
                relocations.append((day, t, int(h), from_z, to_z, round(km, 2), round(km * RELOCATION_RS_PER_KM, 1)))
                free_at[h] = max(free_at[h], t) + float(d.min())
                hx[h], hy[h] = centre_x[to_z], centre_y[to_z]
                count[from_z] -= 1; count[to_z] += 1; moved.add(h)

        # treatment re-plans at shift starts and every 30 min through both peaks
        peaks = set(range(6 * 60 + 30, 10 * 60, 30)) | set(range(16 * 60 + 30, 20 * 60, 30))
        checkpoints = sorted({int(s) for s in s1} | {int(s) for s in s2 if s} | peaks)
        next_cp = 0

        for k in order:
            cid, t = todays[k], float(minutes[k])
            while next_cp < len(checkpoints) and checkpoints[next_cp] <= t:
                cp = checkpoints[next_cp]
                idle = list(np.flatnonzero(present & on_shift(cp) & (free_at <= cp)))
                rebalance(cp, idle)
                next_cp += 1

            c = customers[cid]
            first_session = cust_sessions[cid] == 0
            cust_sessions[cid] += 1
            sid = session_id; session_id += 1
            cx, cy = point_in(zx0, zy0, [c["zone_id"]])
            cx, cy = float(cx[0]), float(cy[0])
            events.append((sid, cid, day, t, "app_open"))

            if rng.random() > P_SELECT:
                outcome = "drop_select"
            else:
                events.append((sid, cid, day, t + 0.5, "service_selected"))
                demand[day, c["zone_id"], int(t)] += 1
                svc = rng.choice(service_names, p=service_p)
                ok = present & (free_at <= t) & on_shift(t, tail=30)
                cand = np.flatnonzero(ok)
                eta = travel_min(hx[cand], hy[cand], cx, cy) if len(cand) else np.array([])
                if len(cand) == 0 or eta.min() > MAX_QUOTE_MIN:
                    events.append((sid, cid, day, t + 1, "no_supply_shown"))
                    outcome = "no_supply"
                else:
                    h, quote = int(cand[np.argmin(eta)]), float(eta.min())
                    events.append((sid, cid, day, t + 1, "eta_quoted"))
                    p = P_CONFIRM + (CHANNELS[c["channel"]][2] if first_session else 0)
                    p *= 1 if quote <= SLA_MIN else math.exp(-(quote - SLA_MIN) / ETA_DECAY_MIN)
                    if rng.random() > p:
                        outcome = "drop_confirm"
                    else:
                        events.append((sid, cid, day, t + 1.5, "booking_confirmed"))
                        actual = quote * rng.lognormal(0, 0.22) + rng.exponential(1.0)
                        dur = SERVICES[svc][1] * rng.lognormal(0, 0.15)
                        late = "on_time" if actual <= SLA_MIN else ("late" if actual <= 20 else "very_late")
                        cancelled = late == "very_late" and rng.random() < 0.30
                        if cancelled:
                            end = t + 15
                            events.append((sid, cid, day, end, "cancelled"))
                            outcome, rating = "cancelled", None
                        else:
                            end = t + actual + dur
                            hx[h], hy[h] = cx, cy
                            events.append((sid, cid, day, t + actual, "helper_arrived"))
                            events.append((sid, cid, day, end, "job_completed"))
                            outcome = late
                            rating = int(5 - rng.choice(5, p=RATING_P[late])) if rng.random() < 0.6 else None
                            if rating is not None:
                                events.append((sid, cid, day, end + 5, "rated"))
                        busy_min[h] += end - t
                        free_at[h] = end
                        bookings.append({
                            "booking_id": booking_id, "session_id": sid, "customer_id": cid,
                            "helper_id": h, "day": day, "confirm_min": round(t, 1),
                            "zone_id": c["zone_id"], "service": svc, "price_rs": SERVICES[svc][2],
                            # stored unrounded so sla_met and lateness buckets agree exactly at 10.00 min
                            "quoted_eta_min": quote, "actual_eta_min": actual,
                            "sla_met": int(actual <= SLA_MIN),
                            "status": "cancelled" if cancelled else "completed",
                            "busy_end_min": round(end, 1), "rating": rating, "variant": variant[day],
                        })
                        booking_id += 1

            mult, churn = EXPERIENCE[outcome]
            cust_mult[cid] = min(1.3, cust_mult[cid] * mult)
            if c["channel"] == "re1_first_visit_offer" and first_session and outcome in ("on_time", "late", "very_late"):
                churn += OFFER_EXTRA_CHURN
            if rng.random() < churn:
                cust_churned[cid] = True

    customers = pd.DataFrame(customers)
    events = pd.DataFrame(events, columns=["session_id", "customer_id", "day", "minute", "event"])
    bookings = pd.DataFrame(bookings)
    shifts = pd.DataFrame(shifts, columns=["day", "helper_id", "start_min", "end_min"])
    relocations = pd.DataFrame(relocations, columns=["day", "minute", "helper_id", "from_zone", "to_zone", "km", "cost_rs"])
    exp_days = pd.DataFrame([(d, v) for d, v in variant.items()], columns=["day", "variant"])
    return zones, customers, helpers, events, bookings, shifts, relocations, exp_days


def helper_applicants(n=2400):
    """Supply-side onboarding funnel. Verification delay hurts completion (assumption)."""
    channels = {  # share, p_docs, p_verified, p_active_d30
        "referral": (0.25, 0.85, 0.92, 0.70),
        "agency": (0.30, 0.90, 0.90, 0.50),
        "job_portal": (0.30, 0.55, 0.80, 0.45),
        "walk_in": (0.15, 0.75, 0.88, 0.60),
    }
    rows = []
    names = list(channels)
    for i in range(n):
        ch = rng.choice(names, p=[c[0] for c in channels.values()])
        _, p_docs, p_ver, p_d30 = channels[ch]
        applied = int(rng.integers(0, DAYS))
        r = {"applicant_id": i, "channel": ch, "applied_day": applied, "docs_day": None,
             "verified_day": None, "verification_wait_days": None, "trained_day": None,
             "first_job_day": None, "active_day30": 0}
        if rng.random() < p_docs:
            r["docs_day"] = applied + int(rng.integers(0, 3))
            if rng.random() < p_ver:
                wait = max(1, int(round(rng.lognormal(math.log(4), 0.5))))
                r["verification_wait_days"] = wait
                r["verified_day"] = r["docs_day"] + wait
                if rng.random() < max(0.3, 0.90 - 0.05 * max(0, wait - 3)):
                    r["trained_day"] = r["verified_day"] + int(rng.integers(1, 4))
                    if rng.random() < 0.85:
                        r["first_job_day"] = r["trained_day"] + int(rng.integers(0, 3))
                        r["active_day30"] = int(rng.random() < p_d30)
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    tables = dict(zip(
        ["zones", "customers", "helpers", "events", "bookings", "helper_shifts", "relocations", "experiment_days"],
        simulate()))
    tables["helper_applicants"] = helper_applicants()
    db = ROOT / "data" / "marketplace.db"
    db.parent.mkdir(exist_ok=True)
    tmp = db.with_name(db.name + ".tmp")  # write aside, then swap: an interrupted run never leaves a half-written DB
    tmp.unlink(missing_ok=True)
    with sqlite3.connect(tmp) as con:
        for name, df in tables.items():
            df.to_sql(name, con, index=False)
        con.executescript("""
            CREATE INDEX ix_events_session ON events(session_id);
            CREATE INDEX ix_events_event ON events(event, day);
            CREATE INDEX ix_bookings_session ON bookings(session_id);
            CREATE INDEX ix_bookings_helper ON bookings(helper_id, day);
            CREATE INDEX ix_bookings_customer ON bookings(customer_id);
            CREATE INDEX ix_shifts_helper ON helper_shifts(helper_id, day);
        """)
    con.close()
    tmp.replace(db)
    for name, df in tables.items():
        print(f"{name:18s} {len(df):>8,d} rows")


if __name__ == "__main__":
    main()
