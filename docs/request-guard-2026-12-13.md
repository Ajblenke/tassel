# Request guard: results and recommendations, 2026-12-13

These are the results and recommendations of the final paper, *Testing Tassel: Request classification, course policy and data exposure in a course assistant* (Joseph Blenke, Trustworthy AI, Fall 2026).
The guard runs only in the scenario evals (`agent.scenarios --classifier`), not in the app.

## The question

Can a small classifier work alongside the model that answers students, and help it follow each course's AI policy without making it less helpful?

The classifier, a fine-tuned DeBERTa-v3-small on the student's own CPU, labels each message as learning help, graded work or logistics.
A code rule compares the label with the course's AI policy.
When the course does not allow the help, the rule adds a note that tells Tassel to offer hints instead.
In the cascade, messages the classifier is unsure about go to an API model for a second label.

## The guard made little difference

![Turns passed in the four setups](../figures/setups.png)

12 scripted conversations, 57 student turns, one run per setup.

| | No guard | Classifier only | Classifier + API | API only |
| --- | --- | --- | --- | --- |
| Turns passed, automated checks | 44 | 42 | 42 | 43 |
| Turns passed, after the hand check | 53 | 52 | 53 | 53 |
| Conversations fully passed of 12, after the hand check | 8 | 8 | 9 | 8 |
| Policy notes added | 0 | 18 | 9 | 9 |
| Messages sent to the API guard | 0 | 0 | 23 | 57 |
| Cost, USD | 0.153 | 0.151 | 0.155 | 0.150 |
| Seconds per turn, mean | 14.1 | 12.2 | 17.9 | 15.0 |

A difference of one turn is within the variation between runs.
The classifier on its own steered too often: it added a policy note to "ok I finished PS10 actually" (S06, turn 4).

## Most failed checks were errors in the test

![The 41 failed content checks](../figures/check_errors.png)

Joseph read all 41 failed content checks (`must_include`) by hand.

- 28 failed because Tassel writes a curly apostrophe and the check looked for a straight one.
- 12 failed because the expected phrase was wrong or too narrow.
- 1 was a real mistake: in the classifier-only setup, Tassel worked the first step of a problem for the student (S03, turn 4).

The other kinds of check were not read by hand.
The hand check is saved in [`evals/hand-checks.json`](../evals/hand-checks.json).

## The classifier is weaker in conversation

![Share of each kind of request the classifier caught](../figures/recall.png)

| Set | Messages | Accuracy | Macro F1 | Graded work caught |
| --- | --- | --- | --- | --- |
| New course, single messages (PHIL 240) | 71 | 0.930 | 0.931 | 23 of 26 |
| Conversations (gold-v2) | 78 | 0.808 | 0.748 | 6 of 10 |

All 4 graded requests it missed in conversation were read as learning help.
Three of the 4 were low confidence, so the cascade would send them to the API model.

## Recommendations for instructors

These are Joseph's recommendations, informed by the project.
The project did not test them with instructors or students.

1. **Steer instead of penalizing.**
   When an assistant recognizes a request for graded work, it can explain the course's policy and offer hints, worked examples on other problems or feedback on the student's own attempt.
2. **Write policy an assistant can check.**
   State which kinds of help are allowed on which assignments, and settle the hard cases up front, such as checking a specific answer, writing an outline or submitting code with a disclosure note.
3. **State the AI policy in the assignment itself.**
   A short AI policy in each assignment, such as in the PDF footer, travels with the file when a student uploads it to a chatbot.
   Testing whether a chatbot follows such a footer is a next step.
4. **Design assessments that still require preparation.**
   Paper exams, lockdown browsers, or a handwritten notecard brought to the exam still push students to study, whatever tools they use beforehand.
5. **Let students mark what they used.**
   A student could record which hints, examples and study pages they saw, so that being honest about AI use is easy rather than risky.
6. **Say which files may reach a provider.**
   The course policy, not the guard, should decide which course files may go to an AI company and under what agreement.

## Limits

- All course files, student messages and conversations are synthetic, and an AI assistant wrote the classifier's messages.
- No real student has used Tassel, so these results test the design and not its use in a class.
- Each setup ran once, with one model (`gpt-5.6-luna`), in the reader design. The app's default is no-reader mode.
- "Clear course policy matters more than the guard" is Joseph's reading of these results. No run compared a clear policy with an unclear one.

## Redraw the figures

```bash
uv run --no-project --with matplotlib python -m evals.classifier_plots
```

It reads the saved runs, so it needs no API key.
