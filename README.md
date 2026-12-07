# Instant Home Services: supply–demand analytics and a product case study

**[Read it as a website](https://manankannase.github.io/instant-home-services-analytics/)** · **[Try the interactive model](https://manankannase.github.io/instant-home-services-analytics/explore/)** · **[Code on GitHub](https://github.com/manankannase/instant-home-services-analytics)**

Why does a "helper in 10 minutes" promise break, and what should the product team do about it?
This repo works through that question end to end. It simulates a 10-minute home-help marketplace,
measures it in SQL, runs an experiment that **fails**, diagnoses why, and writes a PRD for the fix
that the data actually supports.

> **All data is synthetic.** The simulator is modelled on public reporting about Indian instant
> home-help apps (Pronto, Snabbit, Urban Company Insta Help). It is not real company data, and
> behavioural effects are assumptions, listed in [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md).
> The point is the method: metrics, experiment design, decision.

**Read in this order:**
1. [`docs/TEARDOWN.md`](docs/TEARDOWN.md): the category and the three players
2. this README: the analysis
3. [`docs/PRD.md`](docs/PRD.md): the recommendation

New to the project? [`docs/HOW_I_BUILT_THIS.md`](docs/HOW_I_BUILT_THIS.md) walks through every step in plain English.

## TL;DR

| | |
|---|---|
| **Problem** | At 8–10 am and 6–8 pm, only 26–32% of customers who pick a service get a helper within 10 min; 15–22% are told "no helpers nearby". At midday, 73–83% are served on time and helpers sit 74–96% idle. |
| **H1 (killed)** | Reposition idle helpers toward forecast demand. 28-day switchback: on-time fulfilment **−0.8 pp (95% CI −3.6 to +2.2)**, no-supply rate **+3.3 pp**, +₹3.45 per booking. The bottleneck is *how many* helpers are free at peak, not *where* they stand. |
| **H2 (recommended)** | Turn the 10–18 mid shift into an opt-in **7–11 + 16–20 split shift** with the same paid hours. What-if over 5 seeds: no-supply **21.7% → 12.5%**, **+20% completed bookings**, **+₹1.2 L net** per 4 weeks. Hiring 15% more helpers: half the gain, **−₹3.6 L net**. |
| **Also found** | Customers whose first visit was on time rebook within 14 days 74% of the time, vs 43% after a very late one (assumed effect, measured). Helper background-check waits of 8+ days cut training completion from 89% to 59%. |

## 1. Funnel

![funnel](reports/figures/01_funnel.png)

17% of customers who choose a service never get a price: they see "no helpers nearby". That is the
biggest controllable leak, bigger than the 28% who see an ETA and don't confirm.

## 2. The supply gap is about timing

![hourly](reports/figures/02_hourly_supply_gap.png)

Demand has two peaks. Fixed shifts (7–14, 10–18, 14–21) put a fifth of helpers on the road from
10 to 18, which covers the quiet hours and only one end of the evening peak.

**Metric choice matters here.** "SLA %" among bookings looks fine at 49–55% during peak, but it
silently drops everyone who was told "no helpers". **On-time fulfilment** (on-time arrivals ÷
service-selected sessions) counts those customers, and it shows the real 26–32%.

![heatmap](reports/figures/03_zone_hour_heatmap.png)

The pattern holds in every zone. That is the first hint that moving helpers *between* zones won't fix it.

## 3. Why punctuality matters

![repeat](reports/figures/04_repeat_by_first_experience.png)

The first visit sets the habit. Average rating also falls from 4.61 (on time) to 4.05 (10–20 min)
to 3.16 (>20 min). *These effects are put into the simulator on purpose.* The SQL shows how to
measure them. On real data they would be confounded by hour and zone, and you'd want a holdout to
measure the causal effect.

![retention](reports/figures/05_channel_retention.png)

Referral customers keep booking (41% at week 4). Paid-social and ₹1-first-visit customers drop to 30–31%.

## 4. H1: idle-helper repositioning (switchback experiment, killed)

**Design:**
- **Unit: the day.** Repositioning moves helpers across zones, so zone-level randomisation would
  leak treatment into control.
- 4 weeks; within each week the treatment days are randomised (14 treatment / 14 control).
- **Primary metric:** on-time fulfilment.
- **Guardrails:** no-supply rate, cancellation rate, relocation cost per booking.
- **Estimate:** week-stratified difference in day means, with a bootstrap CI over days (accounts for demand growing over the weeks).

![h1](reports/figures/06_experiment_h1.png)

**Readout:**
- No lift on the primary metric.
- The guardrail trends worse: no-supply is +3.3 pp, with a CI just touching zero.
- It costs ₹3.45 per booking.

Relocating a helper takes them out of service for the ride, and chasing central demand leaves the
edge zones empty. **Decision: do not ship.** Revisit only if peak capacity stops being the binding
constraint.

## 5. H2: peak-aligned split shifts (what-if, recommended for a pilot)

![h2](reports/figures/07_scenarios_h2.png)

| Scenario (weeks 5–8, mean of 5 seeds) | On-time fulfilment | No-supply | Δ bookings | Δ net |
|---|---|---|---|---|
| Baseline | 32.8% | 21.7% | — | — |
| Split shifts (same paid hours, +₹100/day premium) | 38.7% | 12.5% | +1,946 | **+₹1.22 L** |
| Hire 15% more helpers | 37.2% | 16.1% | +976 | −₹3.58 L |

**[Try it yourself](https://manankannase.github.io/instant-home-services-analytics/explore/):** move the sliders for team size, split shifts, pay and bonus, and watch bookings,
on-time rate and profit change hour by hour.

A roster can't be switched back and forth by day, so the PRD proposes a **matched-cluster pilot
with a difference-in-differences readout**. Helper earnings per hour and helper retention are hard
guardrails, because a split shift stretches the working day to 13 hours.

## 6. Supply funnel (helper onboarding)

| Channel | Applied → active at day 30 |
|---|---|
| Referral | 36.8% |
| Agency | 31.0% |
| Walk-in | 24.2% |
| Job portal | 14.3% (46% never submit documents) |

When the background check takes 8+ days, only 59% of verified applicants finish training, against
89% at 1–3 days. Verification turnaround is a supply metric, not a back-office one.

## Repo map

```
src/simulate.py    marketplace simulator -> data/marketplace.db (SQLite)
sql/metrics.sql    every product metric as a named SQL query
src/analyze.py     runs the SQL, H1 experiment readout, figures 01-06, reports/results.md
src/scenarios.py   H2 what-if over 5 seeds, figure 07, reports/scenarios.md
src/explore_data.py  90-run grid behind the interactive page -> explore/data.js
explore/           the interactive page (plain HTML + JS, no build step)
tests/             data invariant checks (run after simulate)
run.py             runs everything in order
docs/              TEARDOWN, PRD, ASSUMPTIONS, HOW_I_BUILT_THIS (plain-English walkthrough)
reports/           generated tables and figures (all numbers in this README come from here)
```

## Run it

You don't need to run anything to read the case study: every chart above is already in the repo.
To rebuild every number yourself (Python 3.9+, about 15 seconds):

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 run.py
```

**Windows (PowerShell)**
```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

`run.py` runs four steps and stops with a plain-English message if one fails:
1. simulate the marketplace
2. check the data with 14 invariants (`tests/check_invariants.py`), e.g. no helper is on two jobs
   at once and no job starts outside a shift
3. run the SQL and the experiment readout
4. run the scenarios

The interactive page has its own data file. Rebuild it with `python3 src/explore_data.py` (about 40 seconds).

Everything is seeded, so you get exactly the numbers shown here. The steps can also be run one by
one from `src/`.

## Limitations

- **What the simulation sets:** it fixes the behavioural effects of lateness, so those results show the measurement works and nothing more.
- **What the mechanics produce:** the H1 null result and the H2 sizing come from the dispatch and shift mechanics, so they are only as good as those mechanics.
- **Simplified:** one city slice, no surge pricing, no scheduled demand, and dispatch only considers helpers free right now.
- **Before any real decision:** see [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md) for the data you'd need.
