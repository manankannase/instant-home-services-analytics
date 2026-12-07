# Assumptions

All the data here comes from `src/simulate.py`. That makes one question matter more than any
other: which results did I put in, and which did the model work out on its own?

If I assumed an effect and the analysis "finds" it, that only proves my SQL measures it correctly.
It isn't a discovery. This page keeps the two apart.

## Results I built in

These come straight from my assumptions. The analysis measures them, but it can't confirm them.

| Assumption | What I used | What it drives |
|---|---|---|
| Customers book less when the ETA is long | Confirm rate is 80% up to 10 min, then falls off | ETA vs conversion |
| A late first visit means fewer repeat bookings | Late and cancelled visits cut future visits and raise churn | 74% vs 43% repeat rate |
| Late visits get worse ratings | Fixed rating spread per lateness band | 4.6 vs 3.2 rating |
| Channels behave differently | Referral customers book most; ₹1-offer users churn more after their first job | Retention by channel |
| Slow background checks lose applicants | Training completion drops 5 points per day of waiting past day 3 | 89% vs 59% finishing training |
| Helper costs | ₹160/hr pay, ₹100/day split premium | Net ₹ of each scenario |

The ₹160/hr is my guess, inside the ₹150–180/hr range press reports give for these apps. Check
it before quoting it.

## Results the model worked out

None of these were hard-coded. They come from how dispatch, shifts and geography interact:

- Peak-hour misses are mostly about capacity, not location.
- Moving idle helpers around didn't help, and slightly hurt.
- Split shifts beat hiring 15% more helpers, and by how much.

They're only as good as the mechanics behind them, so here are the mechanics.

## How the model works

- **City.** One slice of a city: 12 zones of 2 × 2 km. Demand is concentrated in the central
  zones, and most helpers live on the edges.
- **Demand.** Two peaks, around 9 am (55% of requests) and 6:30 pm (35%). Weekends are 30% busier.
  Sign-ups grow every day.
- **Supply.** 110 helpers on fixed shifts: morning 7–2 (45%), mid 10–6 (20%), evening 2–9 (35%).
  15% don't show up on any given day. No new helpers join the pool.
- **Travel.** Scooter at 18 km/h, roads 35% longer than a straight line, plus 2 minutes to park and
  climb the stairs.
- **Dispatch.**
  - The nearest free helper gets the job.
  - If nobody can arrive within 30 minutes, the app shows "no helpers nearby".
  - A helper won't take a new job in the last 30 minutes of a shift. That rule causes part of the
    8 pm spike, so don't read too much into that hour.

## What I left out

- surge pricing
- scheduled and recurring bookings
- multiple skill types
- dispatch that waits a couple of minutes for a closer helper who's about to finish a job

Any of these could change the numbers. I don't expect any of them to flip the main finding,
which is that peak capacity is the bottleneck.

## What I'd need to trust this with real data

1. App events: quote shown, ETA shown, and the reason for each cancellation.
2. A helper status timeline: idle, travelling, on a job.
3. Shift rosters and attendance.
4. Helper earnings and churn.
5. A holdout group, so the effect of a late visit on repeat bookings can be measured properly.

On the last point, real data will be messy: late visits cluster at peak hours and in busy zones,
and those customers may behave differently anyway. A plain comparison would mix the two up.
