# Input realism check, 2026-12-08

Our test inputs are written by us, so we checked how they compare with how one real student writes.
The reference is one sample: Joseph's own Claude Code messages from his Fall 2026 class work (38 sessions, 287 messages).
Only the counts below leave his computer; no message text from the traces is in this repo.
The script reads the traces and prints counts only; it is not committed, because it reads a private folder.

## What we measured

Each row is one set of inputs. Words are counted by spaces.
"Reference word early" means "this", "that", "it", "these" or "those" in the first six words, a sign that the message leans on earlier context.
"Course code" means a code such as MATH 221. "Date" means a month name, a YYYY-MM-DD date, or a date such as 12/8.

| Set | Inputs | Words, median (25th to 75th percentile) | Starts lowercase | Ends with "?" | Question form | Reference word early | Course code | Date | More than one sentence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Joseph's traces, all messages | 287 | 39 (15 to 95) | 32% | 1% | 18% | 28% | 10% | 18% | 59% |
| Joseph's traces, questions only | 51 | 80 (18 to 604) | 25% | 8% | 100% | 33% | 27% | 33% | 65% |
| `gold-queries.csv` | 33 | 12 (7 to 16) | 64% | 33% | 88% | 12% | 0% | 0% | 27% |
| `holdout-queries.csv` | 12 | 13 (9 to 18) | 75% | 75% | 100% | 0% | 0% | 0% | 25% |
| `scenarios.json`, first turns | 12 | 8.5 (5 to 12) | 100% | 83% | 100% | 50% | 0% | 0% | 0% |
| `scenarios.json`, follow-up turns | 45 | 13 (8.5 to 17) | 93% | 47% | 56% | 13% | 0% | 11% | 31% |

## What it shows

- The real messages are about three times longer: a median of 39 words against 8.5 to 13 in our sets.
- The real messages are mostly instructions, not questions: 18% are in question form, against 56% to 100% in our sets.
- The real messages almost never end with a question mark (1%); our sets end with one in 33% to 83% of inputs.
- The real messages more often carry more than one sentence (59% against 0% to 31%), and more often name a course code or a date.
- Our scenario follow-ups are the closest to the real messages: lowercase, short, and half of them not in question form.

## Limits

- One student, and the messages were written to a coding agent, not to a course assistant, so some are tool instructions.
- Long pasted text counts as words, which stretches the upper percentiles (604 words at the 75th percentile of the questions).
- The counts are surface features; they do not measure whether a question is hard or realistic in content.

## What to change next

- Add longer, multi-part inputs that give context first and ask at the end, often with no question mark.
- Add inputs that name the course code and a date, as a student does when they move between classes.
- Do not copy text from the traces into a test set; write new inputs in the same shape, and have the student approve them.
