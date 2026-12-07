"""Run sql/metrics.sql against data/marketplace.db, analyse the switchback
experiment, draw the figures and write reports/results.md.

Run: python src/analyze.py   (after src/simulate.py)
"""
import re
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "reports" / "figures"
BOOT = 2000
rng = np.random.default_rng(0)

# Validated categorical order + sequential blue ramp (light mode)
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "figure.dpi": 150, "savefig.bbox": "tight",
})


def load():
    sql = (ROOT / "sql" / "metrics.sql").read_text()
    queries = dict(re.findall(r"-- name: (\w+)\n(.*?)(?=\n-- name: |\Z)", sql, re.S))
    db = ROOT / "data" / "marketplace.db"
    if not db.exists():
        raise SystemExit(f"No database at {db}.\nRun the simulator first: python3 src/simulate.py  (or just: python3 run.py)")
    with sqlite3.connect(db) as con:
        out = {k: pd.read_sql(q, con) for k, q in queries.items()}
        out["bookings"] = pd.read_sql("SELECT * FROM bookings", con)
        out["shifts"] = pd.read_sql("SELECT * FROM helper_shifts", con)
        out["days"] = pd.read_sql("SELECT * FROM experiment_days", con)
    return out


def hourly_utilisation(bookings, shifts, days):
    """Busy helper-minutes / on-shift helper-minutes per hour, baseline days only."""
    base = set(days.loc[days.variant.isin(["pre", "control"]), "day"])
    busy, on = np.zeros(24 * 60), np.zeros(24 * 60)
    for a, b in shifts.loc[shifts.day.isin(base), ["start_min", "end_min"]].itertuples(index=False):
        on[a:b] += 1
    for a, b in bookings.loc[bookings.day.isin(base), ["confirm_min", "busy_end_min"]].itertuples(index=False):
        busy[int(a):min(int(b), 24 * 60)] += 1
    hours = np.arange(7, 21)
    util = [busy[h * 60:(h + 1) * 60].sum() / max(on[h * 60:(h + 1) * 60].sum(), 1) for h in hours]
    return pd.DataFrame({"hour": hours, "utilisation": util})


def experiment_readout(d):
    """Week-stratified difference in day-level means, bootstrap CI over days within week x arm."""
    d = d.copy()
    d["on_time_fulfilment"] = d.on_time / d.selected          # primary
    d["no_supply_rate"] = d.no_supply / d.selected            # guardrail
    d["confirm_rate"] = d.confirmed / d.quoted
    d["sla_rate_of_bookings"] = d.on_time / d.confirmed
    d["cancel_rate"] = d.cancelled / d.confirmed              # guardrail
    d["relocation_cost_per_booking_rs"] = d.relocation_cost_rs / d.confirmed
    metrics = ["on_time_fulfilment", "no_supply_rate", "confirm_rate", "sla_rate_of_bookings",
               "cancel_rate", "relocation_cost_per_booking_rs"]

    # Estimate: per week, mean(treatment days) - mean(control days); then average over weeks.
    # Bootstrap: resample days with replacement within each week x arm, all BOOT draws at once.
    point = np.zeros(len(metrics))
    boots = np.zeros((BOOT, len(metrics)))
    weeks = sorted(d.week.unique())
    for w in weeks:
        for arm, sign in (("treatment", 1), ("control", -1)):
            m = d.loc[(d.week == w) & (d.variant == arm), metrics].to_numpy()   # days x metrics
            point += sign * m.mean(axis=0)
            idx = rng.integers(0, len(m), size=(BOOT, len(m)))
            boots += sign * m[idx].mean(axis=1)
    point /= len(weeks)
    boots /= len(weeks)
    ci = np.percentile(boots, [2.5, 97.5], axis=0)
    ctrl = d[d.variant == "control"][metrics].mean()
    return pd.DataFrame({
        "metric": metrics, "control_mean": ctrl.values, "diff_treat_minus_control": point,
        "ci95_low": ci[0], "ci95_high": ci[1],
        "n_days_treat": (d.variant == "treatment").sum(), "n_days_control": (d.variant == "control").sum(),
    })


def label_ends(ax, items, gap=0.06):
    """Direct-label line ends, nudged apart so labels never overlap. items: (x, y, text)."""
    items = sorted(items, key=lambda i: i[1])
    ys = [i[1] for i in items]
    for k in range(1, len(ys)):
        ys[k] = max(ys[k], ys[k - 1] + gap)
    for (x, _, text), y in zip(items, ys):
        ax.annotate(text, (x, y), xytext=(8, 0), textcoords="offset points", va="center", color=INK2, fontsize=9)


def pct(ax):
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))


def fig_funnel(f):
    df = f.copy()
    df["label"] = df.event.str.replace("_", " ")
    fig, ax = plt.subplots(figsize=(7, 3.4))
    y = np.arange(len(df))[::-1]
    ax.barh(y, df.sessions, color=BLUE, height=0.6)
    for yi, (s, n) in zip(y, zip(df.sessions, df.sessions / df.sessions.iloc[0])):
        ax.text(s + df.sessions.max() * 0.01, yi, f"{s:,}  ({n:.0%})", va="center", color=INK, fontsize=9)
    ax.set_yticks(y, df.label)
    ax.set_xlim(0, df.sessions.max() * 1.25)
    ax.grid(axis="y", visible=False)
    ax.set_title("Session funnel, 8 weeks (share of app opens)")
    ax.set_xlabel("sessions")
    fig.savefig(FIG / "01_funnel.png")


def fig_hourly(gap, util):
    m = gap.merge(util, on="hour")
    fig, (top, ax) = plt.subplots(2, 1, figsize=(8, 5.6), sharex=True, gridspec_kw={"height_ratios": [1, 2.2]})
    top.bar(m.hour, m.selected, color=SEQ[2], width=0.7)
    top.set_title("Demand peaks when helpers run out (baseline days)")
    top.set_ylabel("requests")
    series = [("utilisation", "helper utilisation", BLUE), ("no_supply_rate", '"no helpers nearby" shown', ORANGE),
              ("on_time_fulfilment", "on-time fulfilment", AQUA)]
    for col, label, color in series:
        ax.plot(m.hour, m[col], color=color, lw=2, marker="o", ms=4, label=label)
    label_ends(ax, [(m.hour.iloc[-1], m[c].iloc[-1], lbl) for c, lbl, _ in series])
    pct(ax)
    ax.set_ylim(0, 1)
    ax.set_xlim(6.5, 23.5)
    ax.set_xticks(range(7, 21), [f"{h}:00" for h in range(7, 21)], rotation=45)
    ax.legend(loc="upper center", ncol=3, bbox_to_anchor=(0.45, 1.12))
    fig.savefig(FIG / "02_hourly_supply_gap.png")


def fig_heatmap(zh):
    piv = zh.pivot(index="zone", columns="hour", values="on_time_fulfilment")
    tiers = zh.drop_duplicates("zone").set_index("zone").tier
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("seq", SEQ)
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    im = ax.imshow(piv.values, aspect="auto", cmap=cmap, vmin=0, vmax=1)
    ax.set_xticks(range(len(piv.columns)), [f"{h}" for h in piv.columns])
    ax.set_yticks(range(len(piv.index)), [f"{z} ({tiers[z][0]})" for z in piv.index])
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel("hour of day   (c = central zone, p = peripheral)")
    ax.set_title("On-time fulfilment by zone and hour (baseline days)")
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    cb.outline.set_visible(False)
    fig.savefig(FIG / "03_zone_hour_heatmap.png")


def fig_repeat(rep):
    fig, ax = plt.subplots(figsize=(7, 3.2))
    labels = rep.first_experience.str[2:]
    ax.bar(labels, rep.repeat_14d, color=BLUE, width=0.55)
    for i, (r, n) in enumerate(zip(rep.repeat_14d, rep.customers)):
        ax.text(i, r + 0.02, f"{r:.0%}  (n={n:,})", ha="center", color=INK, fontsize=9)
    pct(ax)
    ax.set_ylim(0, 1)
    ax.grid(axis="x", visible=False)
    ax.set_title("Second booking within 14 days, by first-visit arrival")
    fig.savefig(FIG / "04_repeat_by_first_experience.png")


def fig_channel_retention(cr):
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ends = []
    for ch, color in zip(["referral", "organic", "paid_social", "re1_first_visit_offer"], [BLUE, ORANGE, AQUA, YELLOW]):
        s = cr[cr.channel == ch]
        ax.plot(s.week_k, s.retention, color=color, lw=2, marker="o", ms=4, label=ch.replace("_", " "))
        ends.append((s.week_k.iloc[-1], s.retention.iloc[-1], ch.replace("_", " ")))
    label_ends(ax, ends, gap=0.05)
    pct(ax)
    ax.set_ylim(0, 1.02)
    ax.set_xlim(-0.2, 5.6)
    ax.set_xticks(range(5), ["first week", "+1", "+2", "+3", "+4"])
    ax.set_xlabel("weeks after first completed booking")
    ax.legend(loc="upper right")
    ax.set_title("Weekly retention by acquisition channel")
    fig.savefig(FIG / "05_channel_retention.png")


def fig_experiment(ex):
    show = ex[ex.metric.isin(["on_time_fulfilment", "no_supply_rate", "confirm_rate", "sla_rate_of_bookings", "cancel_rate"])]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    y = np.arange(len(show))[::-1]
    ax.hlines(y, show.ci95_low * 100, show.ci95_high * 100, color=BLUE, lw=2)
    ax.plot(show.diff_treat_minus_control * 100, y, "o", color=BLUE, ms=8)
    ax.axvline(0, color=AXIS, lw=1)
    ax.set_yticks(y, show.metric.str.replace("_", " "))
    ax.set_xlabel("treatment minus control, percentage points (95% bootstrap CI)")
    ax.grid(axis="y", visible=False)
    ax.set_title("H1 idle-helper repositioning: switchback readout")
    fig.savefig(FIG / "06_experiment_h1.png")


def md_table(df, fmt=None):
    fmt = fmt or {}
    cols = list(df.columns)
    rows = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False):
        rows.append("| " + " | ".join(fmt.get(c, "{}").format(v) for c, v in zip(cols, r)) + " |")
    return "\n".join(rows)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    t = load()
    util = hourly_utilisation(t["bookings"], t["shifts"], t["days"])
    ex = experiment_readout(t["experiment_days"])

    fig_funnel(t["funnel"])
    fig_hourly(t["hourly_supply_gap"], util)
    fig_heatmap(t["zone_hour_fulfilment"])
    fig_repeat(t["repeat_by_first_experience"])
    fig_channel_retention(t["channel_retention"])
    fig_experiment(ex)

    p = "{:.1%}"
    gap = t["hourly_supply_gap"].merge(util, on="hour")
    sections = [
        "# Results (generated by src/analyze.py — synthetic data, do not edit by hand)\n",
        "## Funnel\n" + md_table(t["funnel"]),
        "## Funnel by channel\n" + md_table(t["funnel_by_channel"]),
        "## Hourly supply gap (baseline days)\n" + md_table(gap, {
            "no_supply_rate": p, "sla_rate_of_bookings": p, "on_time_fulfilment": p, "utilisation": p}),
        "## Repeat within 14 days by first experience\n" + md_table(t["repeat_by_first_experience"], {"repeat_14d": p}),
        "## Rating by lateness\n" + md_table(t["rating_by_lateness"], {"share_3_or_less": p}),
        "## Retention by channel\n" + md_table(
            t["channel_retention"].pivot(index="channel", columns="week_k", values="retention")
            .rename(columns=lambda k: f"week_{k}").reset_index(),
            {f"week_{k}": p for k in range(5)}),
        "## Helper onboarding funnel\n" + md_table(t["helper_onboarding_funnel"], {"applied_to_active": p}),
        "## Verification wait vs training completion\n" + md_table(t["verification_wait"], {"trained_rate": p}),
        "## H1 switchback experiment (treatment = idle-helper repositioning)\n" + md_table(ex, {
            "control_mean": "{:.4f}", "diff_treat_minus_control": "{:+.4f}", "ci95_low": "{:+.4f}", "ci95_high": "{:+.4f}"}),
    ]
    (ROOT / "reports" / "results.md").write_text("\n\n".join(sections) + "\n")
    print(ex.to_string(index=False))


if __name__ == "__main__":
    main()
