# How I built this, step by step

This is the story of the project in plain words: what I did at each step, how I did it, and why.
If you only have five minutes, read the "Why" lines.

---

## Step 1: Picked a real problem to work on

**What:** I wanted a project that matched an Associate Product Manager role at a 10-minute
house-help app. That's an app where you tap a button and a cleaner or cook turns up in about
10 minutes.

**How:** I read news articles and app comparisons about Pronto, Snabbit and Urban Company's
Insta Help. I noted how they price, how they book, how big they are, and what users complain about.
I wrote this up in [TEARDOWN.md](TEARDOWN.md).

**Why:** Every one of these apps has the same headache. Lots of people want help at 8–9 am and
6–8 pm, and there just aren't enough helpers nearby at those times. That's a real business problem,
and a good one for a PM to dig into.

---

## Step 2: Built a fake city instead of using real data

**What:** I wrote a small program (`src/simulate.py`) that pretends to be the app for 8 weeks.

**How:** Think of a board game:

- **The city** is a grid of 12 small areas (zones). Most customers live in the middle zones, and
  most helpers live on the edges.
- **Helpers** work fixed shifts: morning, mid-day or evening. Each day a few of them don't show up.
- **Customers** sign up over time. Each day some of them open the app, usually around 9 am or
  6:30 pm.
- **When a customer books,** the program finds the nearest free helper and works out how long the
  scooter ride takes. If nobody can get there within 30 minutes, the customer sees "no helpers
  nearby".
- **After each visit,** the customer is more or less likely to come back, depending on whether
  the helper was on time.

Everything gets saved into a small database file (`data/marketplace.db`), just like a real app's
logs.

**Why:** I don't have access to any company's real data. A simulation lets me practise the actual
PM work: picking metrics, running experiments, making a call. I'm open about the fact that the
data is fake. [ASSUMPTIONS.md](ASSUMPTIONS.md) lists every rule I made up, so nobody mistakes a rule
I invented for something I discovered.

---

## Step 3: Asked the data questions using SQL

**What:** I wrote 11 questions in SQL (`sql/metrics.sql`), the language most companies use to pull
numbers from their data. For example:

- How many people drop off at each step of booking?
- At what hour do people most often see "no helpers"?
- Do people who got a late helper come back less?

**How:** Each question is a short query with a name. A Python script (`src/analyze.py`) runs all of
them, turns the answers into charts, and writes the tables to `reports/results.md`.

**Why:** A PM lives on numbers like these. I also picked my main number carefully. The usual "%
on time" only counts people who actually booked. It quietly ignores everyone who was told "no
helpers" and left. So I used "out of everyone who tried to book, how many got a helper within 10
minutes?" It's harsher, and it's honest. At peak hours it's only about 30%.

---

## Step 4: Tested my first idea, and it failed

**What:** My first idea was simple. When it's about to get busy, move free helpers to the areas
where we expect bookings.

**How:** I ran it as an experiment for 4 weeks. On some days the idea was switched on, and on
others it was off. Which days got which was decided randomly, like a coin toss. Then I compared
the "on" days with the "off" days.

I randomised whole days, not areas, because moving helpers between areas would mess up any
area-by-area comparison. A day that's "on" is on everywhere. To make sure the difference wasn't
just luck, I used a method called bootstrapping: reshuffle the days thousands of times and see
how much the result jumps around.

**Why it matters:** The idea didn't help. On-time visits didn't go up, "no helpers" went slightly
up, and it cost money to move people around. So I dropped it.

I think this is the most useful part of the project. A good PM should be happy to kill their own
idea when the data says no, and then work out why it failed.

---

## Step 5: Worked out what was really going wrong

**What:** I looked at every hour of the day separately.

**How:** For each hour I plotted three things: how many requests came in, how busy helpers were,
and how often customers saw "no helpers". That's figure 02 in `reports/figures`.

**Why:** The picture was obvious once I looked. At 8–9 am and 6–8 pm we run out of free helpers.
From 11 am to 4 pm, most helpers sit idle. Moving helpers around can't fix that: there simply
aren't enough of them working at peak time. The problem is **when** people work, not **where**
they stand.

---

## Step 6: Tested a better idea with "what if" runs

**What:** Change the mid-day shift (10 am–6 pm) into a split shift: 7–11 am, then 4–8 pm. Same
8 hours of work, plus a small bonus for the awkward hours.

**How:** I re-ran the whole fake city with this change, and again with the obvious alternative:
hiring 15% more helpers. I ran each version 5 times with different random luck
(`src/scenarios.py`), so one lucky run couldn't fool me.

**Why:** Split shifts cut "no helpers" from about 22% to 13% and brought in about 20% more
bookings. They came out ahead by about ₹1.2 lakh over 4 weeks. Hiring more people helped half as
much and lost about ₹3.6 lakh, because you pay them all day, including the quiet hours.

---

## Step 7: Wrote it up like a real PM would

**What:** A product requirements document, [PRD.md](PRD.md).

**How:** I followed the shape of well-known PM one-pagers:

- what we're building
- what problem it solves and why it's worth solving
- who it's for (customers, helpers, and the ops team)
- how we'll measure it, and what would make us stop
- how to roll it out safely
- the risks

**Why:** Analysis is only useful if it leads to a decision someone can act on. I was also careful
about the helpers' side. A split shift makes for a long day with two commutes, so it's opt-in, it
pays a bonus, and "helpers quitting" is one of the stop signals.

---

## Step 8: Made sure anyone can run it

**What:** One command, `python3 run.py`, rebuilds everything in about 15 seconds.

**How:** I pretended to be someone who knows nothing about the project, and followed my own
instructions on a fresh copy. That turned up real problems:

- **My instructions said `python`,** but a normal Mac only has `python3`. The very first step
  failed.
- **Errors were scary tracebacks.** Now they say things in plain words, like "Missing packages,
  install them with …" or "Run the simulator first".
- **One step took 40 seconds** with no output, so it looked frozen. Now it shows progress.
- **Stopping halfway** could leave a half-written database. Now it writes to a temporary file and
  only swaps it in at the end.

I also added 14 automatic checks (`tests/check_invariants.py`) that make sure the fake data makes
sense: no helper does two jobs at the same time, nobody books before they sign up, and so on.
One of them caught a real bug. A visit taking 10.004 minutes was marked "late" but saved as
"10.00", so the two disagreed. I fixed it.

**Why:** A project that only works on my laptop isn't finished. Recruiters, or a future teammate,
should be able to run it without asking me anything.

---

## Step 9: Checked how fast it is

**What:** I timed every step and looked for the slow parts.

**How:** I used Python's built-in profiler, which tells you exactly which lines take the time. I
also ran the fake city for longer periods and with more helpers, to see how the running time
grows.

**What I found, and fixed:**

| Slow part | Why it was slow | What I changed | Before → after |
|---|---|---|---|
| Two SQL questions | Each compared every row against every other row | Rewrote them to use an index and a single pass | 3.5 s → 0.06 s |
| Checking whether the experiment result was luck | Reshuffled the data 2,000 times the slow way | Did all 2,000 reshuffles at once with plain arrays | 7.7 s → under 0.1 s |
| The "what if" runs | 15 runs, one after another | Ran them side by side on all CPU cores | 36 s → 9 s |
| The fake city | It looked up zone positions 30,000 times, re-checked customers who had already left, and re-read the whole booking history to make each forecast | Looked positions up once, kept a list of active customers, and kept running counts | 3.9 s → 2.7 s |

The whole run went from about 53 seconds to 14. I checked that the fake data and the scenario
results came out exactly the same, byte for byte. The only thing that moved is the experiment's
"luck check" range, which shifted by a few hundredths of a point because the reshuffles are new
random draws. The conclusion didn't change.

**Why:** At this size even a one-minute run was fine. But slow queries like these are exactly
the kind of thing that breaks when the data grows 100 times bigger, so it was worth fixing them now.

---

## Step 10: Let people play with it

**What:** A [page with sliders](https://manankannase.github.io/instant-home-services-analytics/explore/)
where you set team size, how many mid-day helpers move to split shifts, hourly pay and the bonus,
and see on-time rate, "no helpers", bookings and profit change, hour by hour.

**How:** Running the simulator live in a browser would be slow. So I ran it ahead of time for every
combination of team size and split share (6 × 5 settings, 3 runs each, 90 runs in all), and saved
the results in a small file. The page just looks up the matching result. Pay and bonus are only
arithmetic, so the page works those out on the spot.

**Why:** Reading "split shifts win" is one thing; dragging a slider and watching the morning
spike shrink is another. It also caught something the summary tables hid. Move *every* mid-day
helper to a split shift and nobody is free at 1–2 pm, so 45% of people booking then get turned
away. I added that to the PRD's risks.

---

## What I'd do next with real data

1. **Swap the fake city for real app logs:** booking events, helper locations and shift rosters.
2. **Test split shifts on a few real areas** against similar areas without them, before any big
   rollout.
3. **Measure properly whether a late helper makes customers leave.** In real life, late visits
   happen more at busy times, which muddies the comparison.
