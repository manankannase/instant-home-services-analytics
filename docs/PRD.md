# PRD: Split shifts for peak hours

Manan Kannasey · Draft v1 · December 2026
Numbers come from a simulation, not real data. See [ASSUMPTIONS.md](ASSUMPTIONS.md).

## What is it?

Helpers can opt into a split shift: 7–11 am, then 4–8 pm. It replaces the current 10 am–6 pm mid shift.
Same 8 paid hours, plus ₹100 a day for the inconvenience.

## What problem does it solve?

We promise a helper in 10 minutes. We break that promise exactly when people need it most.

| | 8–10 am | 6–8 pm | 11 am–4 pm |
|---|---|---|---|
| Share of the day's requests | 31% | 22% | 8% |
| Shown "no helpers nearby" | 15–19% | 16–22% | 0% |
| Helper arrives in 10 min | 30–32% | 26–30% | 73–83% |
| Helpers busy | 62–71% | 68–73% | 4–26% |

At peak we turn people away. At midday helpers sit idle. Our fixed shifts don't line up with
when customers book.

"Helper arrives in 10 min" is counted against everyone who picked a service, including the people
we turned away. Our usual SLA number only counts confirmed bookings. That makes peak hours look
like 49–55% on time, when for customers it's closer to 30%.

## Why is it worth fixing?

The first visit decides whether someone comes back. 74% of customers whose first helper arrived
on time booked again within 14 days. After a very late first visit, 43% did. Ratings drop from
4.6 to 3.2 on the same split.

## What I tried first, and why I dropped it

My first idea was to move idle helpers toward the zones expected to get busy, before and during
each peak. I ran it for 4 weeks as a switchback, randomising whole days: 14 days on, 14 days off.
Days were the unit because moving helpers between zones would leak a zone-level test.

| | Control | Change | 95% CI |
|---|---|---|---|
| Arrived in 10 min | 35.5% | −0.8 pts | −3.6 to +2.2 |
| "No helpers" shown | 17.9% | +3.3 pts | −0.4 to +7.1 |
| Relocation cost per booking | ₹0 | +₹3.45 | 3.20 to 3.74 |

No gain, a worse guardrail, and it cost money, so I killed it. A helper on a scooter to another
zone isn't available for that ride. At peak the issue is how many helpers are free, not where
they are, and that pointed me to shift timing.

## How do we know it'll work?

I re-ran the simulation with the mid shift turned into split shifts. As the obvious alternative,
I also ran it with 15% more helpers. Each scenario used 5 random seeds, over the same 4 weeks.

| | Arrived in 10 min | "No helpers" | Extra bookings | Extra GMV | Extra cost | Net |
|---|---|---|---|---|---|---|
| Today | 32.8% | 21.7% | | | | |
| Split shifts | 38.7% | 12.5% | +1,946 | +₹1.79 L | +₹0.58 L | +₹1.22 L |
| Hire 15% more | 37.2% | 16.1% | +976 | +₹0.88 L | +₹4.45 L | −₹3.58 L |

Split shifts win twice as many extra bookings as hiring, for about an eighth of the cost.
Across seeds the split-shift net varies by ±₹0.47 L, so treat it as a direction, not a forecast.

## Who is it for?

Both sides of the marketplace, plus the people running it:

- **Customer:** When I book at 8:30 before work, I want a helper at the door in 10 minutes, so I
  don't have to plan my morning around a no-show.
- **Helper:** When I pick my shifts for next week, I want to see the split option and what it pays,
  so I can earn more for the same hours and still get a break at midday.
- **City ops manager:** When I plan next week's roster, I want to see forecast demand against
  rostered helpers by hour and zone, so I know how many split shifts to open.

## What does it look like?

Must have:
1. A split option in the helper app's shift picker, with the hours and premium shown up front.
   Opt-in, and helpers can switch back each week.
2. A roster rule that opens split slots per zone cluster when forecast peak demand runs ahead of
   rostered helpers.
3. An ops view showing requests, rostered helpers, "no helpers" rate and 10-minute arrivals, by
   hour and zone.

Nice to have:
4. Partner rest spots near busy zones for helpers who don't want to go home at midday.

Not in this version:
- surge pricing
- dispatch changes
- midday discounts to fill the quiet hours (worth its own test)

## How will we measure it?

- **Main metric:** share of peak-hour requests (7–10 am, 5–8 pm) with a helper there in 10
  minutes. Target: +4 points.
- **Also watching:** completed bookings per day, "no helpers" rate, and 14-day repeat rate for new
  customers.
- **Stop if any of these get worse:**
  - helper earnings per hour
  - 30-day retention of split-shift helpers vs everyone else (no worse than −3 points)
  - cancellations
  - average rating
  - cost per completed booking

## Rollout

A roster can't flip on and off every day, so this needs a different test from the first one.

1. **Weeks 1–4, pilot.** Pair up similar zone clusters and give split shifts to one in each pair.
   Opt-in only.
2. **Read it.** Compare peak arrivals against the paired clusters and the 4 weeks before the
   pilot. Check the stop conditions every week.
3. **Scale.** Expand to clusters where more than 10% of peak requests see "no helpers". Stop
   adding split slots once that falls below 5%, or midday coverage starts to slip.

## Risks

- **A split day spans 13 hours, with two commutes. This is the one I worry about most.** It only
  works if helpers want it. That's why it's opt-in with a premium, and why helper retention is a
  stop condition.
- **Too few helpers opt in.** Test premiums of ₹75, ₹100 and ₹150 in the pilot.
- **Midday gets thin.** If every mid-day helper switches, 1–2 pm "no helpers" jumps from 0% to about 45%
  in the model: morning helpers stop taking jobs at 1:30, and split helpers are back at 4. Few people
  book then, but the pilot should keep a short overlap shift and track the 11 am–4 pm "no helpers" rate.
- **The simulation is optimistic.** That's the point of the pilot. Don't build the business case
  on these numbers.

## Other things the data turned up

- **Slow background checks cost us helpers.** 89% of applicants verified within 3 days finished
  training. At 8+ days, 59% did. Verification time should be tracked as a supply metric.
- **Referrals bring the best helpers.** 37% of referred applicants are still active at day 30,
  against 14% from job portals.
- **They bring the best customers too.** 41% of referred customers are still booking in week 4,
  against 30–31% from paid social and the ₹1 first-visit offer.
