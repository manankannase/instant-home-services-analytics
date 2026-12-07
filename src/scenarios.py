"""What-if model for H2: peak-aligned split shifts vs hiring more helpers.

Each scenario re-runs the simulator with no experiment (every day is control)
over several seeds; deltas are paired by seed against the baseline. Writes
reports/scenarios.csv, reports/scenarios.md and figure 07.

Run: python3 src/scenarios.py
"""
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import simulate as S
from analyze import BLUE, ORANGE, AQUA, AXIS, FIG, md_table

ROOT = Path(__file__).resolve().parents[1]
SEEDS = [11, 12, 13, 14, 15]
WINDOW = 28                     # measure weeks 5-8, after the customer base has built up
HELPER_PAY_RS_PER_HOUR = 160    # assumption, in the publicly reported Rs 150-180/hr range
SPLIT_PREMIUM_RS_PER_DAY = 100  # assumption: bonus for working a split shift

SCENARIOS = {
    "baseline": dict(shift_mix=S.SHIFT_MIX),
    "split_shifts": dict(shift_mix={"morning": 0.45, "split": 0.20, "evening": 0.35}),  # mid 10-18 -> 7-11 + 16-20
    "hire_15pct": dict(shift_mix=S.SHIFT_MIX, n_helpers=round(S.N_HELPERS * 1.15)),
}


def run(name, kw, seed):
    _, _, helpers, events, bookings, shifts, _, _ = S.simulate(seed=seed, experiment=False, **kw)
    ev, bk, sh = events[events.day >= WINDOW], bookings[bookings.day >= WINDOW], shifts[shifts.day >= WINDOW]
    selected = (ev.event == "service_selected").sum()
    shift_type = helpers.set_index("helper_id")["shift"]
    worked = sh.drop_duplicates(["day", "helper_id"])
    return {
        "scenario": name, "seed": seed,
        "on_time_fulfilment": bk.sla_met.sum() / selected,
        "no_supply_rate": (ev.event == "no_supply_shown").sum() / selected,
        "sla_rate_of_bookings": bk.sla_met.mean(),
        "completed_bookings": int((bk.status == "completed").sum()),
        "gmv_rs": int(bk.loc[bk.status == "completed", "price_rs"].sum()),
        "helper_pay_rs": int(((sh.end_min - sh.start_min) / 60).sum() * HELPER_PAY_RS_PER_HOUR),
        "split_premium_rs": int((shift_type.loc[worked.helper_id] == "split").sum() * SPLIT_PREMIUM_RS_PER_DAY),
        "active_customers_last_week": int(bk.loc[(bk.day >= S.DAYS - 7) & (bk.status == "completed"), "customer_id"].nunique()),
    }


def main():
    # The 15 runs are independent, so run them on all CPU cores (results are identical to serial).
    jobs = [(n, kw, s) for n, kw in SCENARIOS.items() for s in SEEDS]
    print(f"  {len(jobs)} runs on {os.cpu_count()} CPU cores ...", flush=True)
    with ProcessPoolExecutor() as pool:
        futures = [pool.submit(run, n, kw, s) for n, kw, s in jobs]
        for i, _ in enumerate(as_completed(futures), 1):
            print(f"  finished {i:2d}/{len(jobs)}", flush=True)
    rows = [f.result() for f in futures]
    df = pd.DataFrame(rows)
    df["cost_rs"] = df.helper_pay_rs + df.split_premium_rs
    base = df[df.scenario == "baseline"].set_index("seed")
    for col in ["gmv_rs", "cost_rs", "completed_bookings", "on_time_fulfilment", "no_supply_rate", "active_customers_last_week"]:
        df[f"d_{col}"] = df[col].values - base.loc[df.seed, col].values
    df["d_net_rs"] = df.d_gmv_rs - df.d_cost_rs
    df.to_csv(ROOT / "reports" / "scenarios.csv", index=False)

    agg = df.groupby("scenario", sort=False).agg(
        on_time_fulfilment=("on_time_fulfilment", "mean"), no_supply_rate=("no_supply_rate", "mean"),
        completed_bookings=("completed_bookings", "mean"), d_completed_bookings=("d_completed_bookings", "mean"),
        d_active_customers=("d_active_customers_last_week", "mean"),
        d_gmv_rs=("d_gmv_rs", "mean"), d_cost_rs=("d_cost_rs", "mean"),
        d_net_rs=("d_net_rs", "mean"), d_net_rs_sd=("d_net_rs", "std"),
    ).reset_index()
    p, r = "{:.1%}", "{:,.0f}"
    (ROOT / "reports" / "scenarios.md").write_text(
        f"# H2 what-if: weeks 5-8, mean of {len(SEEDS)} seeds (synthetic; deltas paired by seed vs baseline)\n\n"
        f"Helper pay Rs {HELPER_PAY_RS_PER_HOUR}/hr, split-shift premium Rs {SPLIT_PREMIUM_RS_PER_DAY}/day (assumptions).\n\n"
        + md_table(agg, {"on_time_fulfilment": p, "no_supply_rate": p, "completed_bookings": r,
                         "d_completed_bookings": "{:+,.0f}", "d_active_customers": "{:+,.0f}",
                         "d_gmv_rs": "{:+,.0f}", "d_cost_rs": "{:+,.0f}", "d_net_rs": "{:+,.0f}", "d_net_rs_sd": r}) + "\n")

    alt = agg[agg.scenario != "baseline"]
    sd = df[df.scenario != "baseline"].groupby("scenario", sort=False)[["d_gmv_rs", "d_cost_rs", "d_net_rs"]].std()
    fig, ax = plt.subplots(figsize=(7, 3.6))
    x, w = np.arange(len(alt)), 0.26
    for i, (col, label, color) in enumerate([("d_gmv_rs", "extra GMV", BLUE), ("d_cost_rs", "extra cost", ORANGE),
                                             ("d_net_rs", "net", AQUA)]):
        ax.bar(x + (i - 1) * w, alt[col] / 1e3, w * 0.92, color=color, label=label,
               yerr=sd.loc[alt.scenario, col] / 1e3, error_kw={"ecolor": "#666666", "capsize": 3, "lw": 1})
    ax.axhline(0, color=AXIS, lw=1)
    ax.set_xticks(x, ["split shifts (same paid hours)", "hire 15% more helpers"])
    ax.set_ylabel("Rs thousand, weeks 5-8")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower left", ncol=3)
    ax.set_title("H2 what-if vs baseline (mean of 5 seeds, bars = ±1 sd)")
    fig.savefig(FIG / "07_scenarios_h2.png")
    print(agg.to_string(index=False))


if __name__ == "__main__":
    main()
