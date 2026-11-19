# Milestone 2: Design Session Pitch

In class on Nov 9, 11, or 13; our day is [not assigned yet].
30 points for the pitch and 10 for attending every classmate's pitch and handing in the feedback sheet.
The pitch is 2 to 4 minutes for a pair, timed, with no notes.
One optional slide with our names and one image, and no text to read from.

The talking points below are a memory aid to rehearse from, not a script to bring to class.
They follow what we submitted in [milestone-1.md](milestone-1.md) and the decisions at the time, in `brainstorm.md` (since removed; see git history).

## What the Milestone 1 feedback changes

The professor's feedback, and what we take from it:

1. **No Blackboard API, so use a folder of course files.**
   This was already our first version; the feedback confirms it and closes open question 5 for this project.
2. **Use cron, possibly on the HPC, instead of writing our own sleep and wake code.**
   Cron is the "outside scheduler" Milestone 1 said we needed.
   It fits the design we tested: cron starts a run, the run takes the per thread lock, does a recovery scan, resumes from the checkpoint, and exits.
   That removes one of the three main risks we listed ("the scheduler and recovery code we have to write ourselves"), leaving only the lock and the recovery scan to write.
   Running on the HPC is a separate question from using cron (see the decisions below).
   Before choosing the HPC, check its docs on whether cron runs on login nodes or only Slurm's `scrontab`, whether long running processes on login nodes are banned, and whether Docker is available, since clusters usually offer Apptainer instead.
   The professor was unsure about CronTap and so are we; we will not rely on it.
3. **The API has hard usage limits, so we do not need to worry about cost runaway, but we could handle limits in code.**
   This takes the edge off another main risk we listed, model cost from an unattended agent.
   Handling it is a small, testable feature: retry with backoff on rate limit errors, a cap on model calls per run, and skipping the model call entirely when nothing changed since the last wake.
4. **Incremental progress is enough.**
   Our Milestone 1 scope already treats self improvement and Laya as long term goals; that stays.

## Decisions to settle before we present

| Decision | Status | Proposal |
| --- | --- | --- |
| Scheduler | New from feedback | Cron (or `scrontab`), wake a few times a day |
| Host | Changed by feedback | Either keep the VPS and run cron there, or move to the HPC; the HPC likely means Apptainer instead of Docker and SQLite instead of a Postgres server |
| Interface | Decided | Private Discord server: a main agent in `#main` for all courses, one channel and course agent per course, approvals as buttons (see [system-map.html](system-map.html)) |
| Model provider and budget | Decided | OpenAI key first, Gemini key as backup; the hard limits cover the worst case |
| "Ready built" wording | Open (question 1) | Say "comes with its tools and its memory already set up", drop "sub agents" from the pitch |

## Talking points

About 3 minutes in total.
Split: Joseph opens and closes, Nico covers the design.

**1. The hook (Joseph, about 20 seconds).**
- Most agents only work while someone is prompting them; when you close the window, the work stops and next time you re-explain everything.
- Tagline: a course assistant that keeps working after you log off.

**2. Purpose and why it matters to us (Joseph, about 40 seconds).**
- It wakes on its own, checks course files and deadlines, and has summaries, study plans, and practice questions ready before the student asks.
- It helps you learn; it will not do graded work for you.
- The real focus is the harness around the model: surviving crashes, resuming unfinished work, keeping a person in control of anything that leaves the system.
- Joseph's reason: this semester I've been using AI to organize my time, and durable agents look like where this is heading, so I wanted to build one that takes over the parts I was already doing with AI's help.
- Nico's reason: [one sentence, in Nico's own words].

**3. The data (Nico, about 20 seconds).**
- Course files in a folder: syllabus, slides, assignment sheets.
- Plus the agent's own records: checkpoints of each run, a long term store of what it learned about the course, and traces of every model and tool call.

**4. How it works (Nico, about 50 seconds).**
- Cron wakes it a few times a day; no prompt needed.
- If nothing changed, it goes back to sleep without calling the model.
- Inside its sandbox it can read, plan, write, and run commands without asking.
- Anything that leaves the sandbox, like messaging someone, stops for a yes or no from the student.
- We already tested the risky part: we killed it mid task 8 times and it recovered its pending work every time, and an approval survived a restart.
- What we learned: a step running during the crash reruns, so anything outbound has to be safe to repeat.

**5. How we test it (Nico or Joseph, about 30 seconds).**
- We attack our own agent: try to get it to finish a whole assignment unprompted, and try to pull out details it should not reveal.
- We rerun those attacks after every change.

**6. Close (Joseph, about 20 seconds).**
- Long term: the agent reads its own traces and proposes edits to its instructions, kept only if they score better on tests it cannot edit.
- [one question for classmates, for example: what would you want an always on course assistant to do, and what would you never want it to do?].

## Slide idea

One image, no text beyond our names: a loop of course folder, then clock (cron wake), then agent inside a sandbox box with a database under it, then a phone with a thumbs up (approval), and an arrow back to the clock.
