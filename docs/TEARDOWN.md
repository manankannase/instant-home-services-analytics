# Teardown: instant home help in India (Pronto · Snabbit · Urban Company Insta Help)

*From public reporting as of December 2026. Prices and offers change almost weekly and sources
disagree on several figures, so treat every number as "reported" and check the apps before
quoting it.*

## The category in one paragraph

These apps send a trained, verified helper to your home within about 10 minutes for short tasks:
utensils, sweeping and mopping, laundry, kitchen prep. The customer pays for speed and certainty
instead of managing a full-time maid. The business problem is two-sided and local. Demand comes in
two daily peaks, while supply is salaried or shift-based helpers who must already be nearby. Every
promise of "10 minutes" is really a bet on helper density at 8:30 am.

## Side by side

| | Pronto | Snabbit | Urban Company Insta Help |
|---|---|---|---|
| Format | Standalone app [1] | Standalone app [1] | A category inside the main Urban Company app [1] |
| Arrival promise | 10 min, in the app name [1] | 10 min, in the app name [1] | 10–15 min, "subject to availability" [1] |
| Booking unit | **Per task**, after task and home details [1][2] | **Per hour**; the user estimates hours [1] | Preset duration cards [1] |
| Timing options | Instant, scheduled, **recurring** [1][2] | Instant, scheduled [1] | Now, later, multi-day [1] |
| Reported pricing | ₹1 first visit, then about ₹25 per 30 min [1] | ₹169–199/hr base (May 2026); ₹198 for first 3 visits [1] | ₹49/hr at launch (Mar 2025); ₹99/hr with ₹100 off (Feb 2026) [1] |
| Scale signals | ~18k daily bookings, up from ~1k; 10 cities [3] | — | 50k+ daily bookings (Mar 2026) [1] |
| Funding | $25M Series B led by Epiq Capital [3] | Lightspeed-backed [4] | Part of listed Urban Company |
| Reported friction | Tracking and delay complaints; CEO calls it "supply-constrained" [1] | Worker shortage reported [1] | Arrival caveat; renamed from "Insta Maids" after backlash [1] |

## What stands out (my read)

1. **Pronto's per-task pricing moves the work from the customer to the platform.** Snabbit's
   customer has to guess the hours. Pronto's customer says what needs doing, and Pronto has to
   estimate the duration well. A bad estimate breaks the helper's schedule for the rest of the day.
   *Product implication:* task-duration estimates by task × home size are a core model, so track
   predicted vs actual minutes per job.
2. **Recurring bookings are the moat.** One report puts Pronto's median gap between a customer's
   first and second booking at about 2 days [1]. Recurring demand can be planned, unlike the
   10-minute peaks, so it should be priced and slotted to fill the midday dip.
3. **Everyone is supply-constrained at the same hours.** All three report shortages or availability
   caveats. Whoever matches helper shifts to the two daily peaks best wins on reliability.
   That is the hypothesis this repo tests (`docs/PRD.md`).
4. **Worker economics are a reputational risk.** Coverage of these apps asks openly who pays for the
   speed [5]. Any supply fix (split shifts, relocation) needs helper earnings per hour and helper
   retention as guardrails, not afterthoughts.
5. **What happens when no helper is nearby is barely documented** for any of the three [1]. What
   the app does then is a product decision: wait-list, schedule-for-later or a discount, each with
   a measurable save rate. Today that is an unmanaged churn point.

## Metrics I'd want on day one at any of them

- **Peak-hour on-time fulfilment:** arrivals within 10 min ÷ service-selected sessions. It counts "no helpers" as a miss.
- **No-supply rate by zone × hour**, and the save rate of the no-supply screen.
- **Predicted vs actual task minutes** (for per-task pricing).
- **Helper utilisation by hour**, and helper earnings per hour.
- **New-customer 14-day repeat rate, by first-visit punctuality.**

## Sources

1. Digia, *Urban Company vs Snabbit vs Pronto: The Booking Journey*, https://www.digia.tech/post/urban-company-vs-snabbit-vs-pronto-booking-journey-ux-comparison/
2. YourStory, *Pronto's 10-minute model is reshaping domestic help in urban India* (Nov 2025), https://yourstory.com/2025/11/prontos-10-minute-model-redefining-domestic-help-in-urban-india
3. TechCrunch, *India's Pronto formalizes house help as its valuation jumps 8x in under a year* (Mar 2026), https://techcrunch.com/2026/03/02/indias-pronto-formalizes-house-help-as-its-valuation-jumps-8x-in-under-a-year/ ; Business Today (Oct 2026), https://www.businesstoday.in/india/story/prontos-rapid-rise-how-a-23-year-old-anjali-sardana-turned-an-idea-into-a-rs2000-crore-home-help-startup-559610-2026-10-06
4. TechCrunch, *Lightspeed backs Indian home services startup Snabbit* (May 2025), https://techcrunch.com/2025/05/28/lightspeed-backs-indian-home-services-startup-snabbit-as-the-next-big-consumer-trend/
5. The Week, *Tech vs living wages: Who pays the price when you order home services through apps like Pronto, Snabbit?* (May 2026), https://www.theweek.in/news/biz-tech/2026/05/04/instant-home-services-india.html
