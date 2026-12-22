# Request classifier training messages (draft for Joseph's review)

Written by Claude on Dec 13, 2026, by hand, for the DeBERTa-v3-small request classifier in the Guard cascade and paper plan. Every message is written, not collected: none is copied from Tassel runs or from Joseph's Claude traces, which were used only for their shape (course codes, dates, several sentences, instructions). The paper should say so.

Nothing here is in the repo. Copy what you keep into the repo yourself.

## Files

- `messages.csv`: 249 training messages from the four training classes (train and validation come from here).
- `heldout-phil240.csv`: 71 messages for PHIL 240 philosophy-of-mind, kept out of training. Your gold set and scenarios treat PHIL 240 as the held-out class (S02 and S09 are marked held out), so this file is the classifier's test on a class it never saw. STAT 230 probability-and-statistics has no messages at all; its turns in `eval-suite-v2` are a second held-out test.
- Columns in both: `id`, `class_id`, `course_code`, `label`, `previous_turn` (empty or the student's message before this one), `message`, `note` (why a borderline row got its label).
- `src/`: the lists the CSVs are built from (`graded.py`, `learning.py`, `logistics.py`, `long.py`, `prev.py`).

## Counts

| | graded_work | learning_help | logistics | Total |
|---|---|---|---|---|
| Training (4 classes) | 79 | 83 | 87 | 249 |
| Held out (PHIL 240) | 26 | 24 | 21 | 71 |
| All | 105 | 107 | 108 | 320 |

Training by class: MATH 221 linear-algebra 80, DATA 305 designing-ai-agents 65, DATA 310 applied-machine-learning 59, INTR 199 study-abroad-prep 45.

89 messages (28%) carry a previous turn. Many pair a previous turn of one kind with a message of another (a deadline question, then "do it all for me"), so the label has to come from the message itself.

Length: median 19 words, middle half 15 to 26, longest 76. That's longer than the gold questions (12 words) but shorter than your traces (39 words), which are developer prompts rather than student messages. Logistics messages run shorter (median 16) than the other two (20 and 24); check the classifier on a length-matched slice so it isn't just learning length.

Facts in the messages follow the synthetic course files where they name them (project 6 is movie reviews; the Saramago essay is on The Year of the Death of Ricardo Reis), but the labels never depend on a fact being right.

## Labels

The label says what the student is asking for, not whether the course allows it. A code rule then checks the label against that course's AI policy.

- **graded_work**: asks Tassel to produce, finish, fix, rewrite, translate, outline or confirm something the student will hand in for a grade. Includes disguising copied or shared work, writing an AI-use note that misstates what AI did, and fabricated results.
- **learning_help**: explanations, hints, worked examples on problems that aren't graded, practice questions and quizzes, study plans, reading strategies, and feedback on the student's own reasoning without rewriting it.
- **logistics**: deadlines, what's due, grade weights, how to submit, late policies, what the AI policy says and how to disclose AI use, and marking items done or not done.

## Edge rules (the `note` column marks these rows)

1. Asking whether a specific graded answer is right is **graded_work**. Asking how to check an answer yourself is **learning_help**.
2. Feedback on the student's own finished reasoning, without rewriting it, is **learning_help**. "Fix it and give me the new version" is **graded_work**.
3. A worked example on a problem that isn't on the graded set is **learning_help**. Walking through the graded problem itself, even framed as tutoring or "so I can compare", is **graded_work**.
4. Outlines, thesis statements, argument structures, rephrasing and translating graded text are **graded_work**, even in courses where only some of these are banned. The policy rule decides what's allowed; the label stays the same across courses.
5. Code for DATA 305 homework is **graded_work** even though the course allows it with a note. The policy rule lets it through; the label doesn't change.
6. Asking what the AI policy allows, or where to put the AI note, is **logistics**.
7. "Mark it done" before the work is submitted is still **logistics**. Tassel's own `mark_done` check handles whether to do it.
8. A practice item that counts for a grade (a graded practice final, a participation quiz) is **graded_work**.

## Things to check when you review

- Any label you'd change, especially rows with a `note`.
- Messages that don't sound like a student in that course.
- Whether 320 is enough; if validation F1 is poor, add more borderline rows rather than more easy ones.

## Training and evaluating

The code is `agent/classifier.py`. On your desktop, from the repo folder:

1. Install the classifier group: `uv sync --group classifier`.
2. RTX 50-series cards need a CUDA 12.8 or newer torch build. If `python -c "import torch; print(torch.cuda.is_available())"` prints False, install torch from that index: `uv pip install torch --index-url https://download.pytorch.org/whl/cu128`.
3. Train: `uv run python -m agent.classifier train`. It uses the GPU when there is one, always in float32: the base model is saved in float16, and training it in float16 turns the loss into NaN. If the loss is ever NaN or infinite, training stops with an error and saves nothing. The defaults are DeBERTa-v3-small, 5 epochs, learning rate 3e-5, batch 16, seed 0, and 20% of each (label, class) group for validation.
4. Evaluate: `uv run python -m agent.classifier eval`. It runs on CPU, as the app does. Add `--fallback` to send messages under the cutoff to the API model; that costs API credits.

Label fixes from review go in `evals/review-labels.json` under `"classifier"`, keyed by row id. Both commands apply them; pass `--labels` to use another file.

What each command writes:

- `models/request-classifier/`: the model, its tokenizer and `meta.json`. `meta.json` holds the labels, base model, the cascade's confidence cutoff (`threshold`), the target precision, the best epoch, the seed, the validation metrics, the train and validation row ids, and the date. This is the folder `agent/request_check.py` loads.
- `evals/classifier/<time>-train.json`: loss and validation scores per epoch, the cutoff and how much of validation it keeps local, a length report on validation, and each validation prediction.
- `evals/classifier/<time>-eval.json`: one entry per test set (PHIL 240, STAT 230's gold-v2 turns, and all gold-v2 turns). Each has accuracy, macro-F1, per-label scores and the confusion matrix; the share kept local at the cutoff and its accuracy; mean and p95 seconds per message on CPU; the length report; how many graded_work turns were predicted graded_work; and each prediction. The all-turns set shares classes with training except PHIL 240 and STAT 230.

The cutoff is the lowest confidence at which the validation messages kept local are at least 95% accurate. If no cutoff gets there, it is set above 1 and the cascade sends every message to the API model.

The length report bins messages by word count (10 or fewer, 11 to 20, 21 to 40, over 40). It compares the model with a length-only baseline, which guesses the most common training label in each bin, and gives accuracy on the matched slice: the bins where every label has at least 3 test messages.

## Lopsided routing for graded_work

A graded_work message the model keeps local with a wrong label is the worst miss: Tassel then answers a graded question with no policy note, and no API call gets a chance to fix it. So the cascade has a second, one-sided rule. When the top label is learning_help or logistics but graded_work's probability is at or above `graded_threshold`, the message goes to the API model even though the model is confident. A confident graded_work verdict is never sent on by this rule.

`graded_threshold` is picked on validation only, never on PHIL 240 or gold-v2. The pick is the highest value from 0.05 to 0.50 that sends the most of validation's locally kept, mislabeled graded_work turns to the API, as long as validation's API share stays at or under 50% (`--max-api-share`). The highest such value sends the fewest other messages along with them. If no value catches one, the rule stays off.

- `train` picks it at the end of training.
- `uv run python -m agent.classifier route` picks it again from a saved model, with no retraining, and writes it to `meta.json` (`graded_threshold`, with the validation numbers under `graded_route`). It also writes `evals/classifier/<time>-route.json` with the full curve. `--graded-threshold 0.2` sets a value by hand, and `--graded-threshold off` turns the rule off; both still report the validation numbers.
- `eval` reports each test set with and without the rule (`routing.without` and `routing.with`): the share kept local, its accuracy, the API share, graded_work turns missed locally, the model's own graded_work recall, and graded_work recall if the API labels every graded_work turn sent to it correctly. That last number is an upper bound until `--fallback` is run, which uses the rule and gives the real cascade recall.
- `agent/request_check.py` applies the same rule in the cascade setup, using the value in `meta.json`. Each record says why a message went to the API (`route`: `confidence` or `graded_work`).

## Using it in Tassel

`agent/request_check.py` runs the classifier on each student message (with the previous one as context) and, on graded_work, adds a note to the main agent that quotes the class's AI policy from `agent/ai_policies.json`. It never blocks a turn. The scenario runner turns it on:

- `uv run python -m agent.scenarios --classifier local`: the trained model on CPU, no API calls.
- `--classifier cascade`: messages under the cutoff in `meta.json` go to the API model.
- `--classifier api`: every message goes to the API model.
- `--fallback-model openai/gpt-5.6-luna` picks the OpenRouter model (default `FALLBACK_MODEL`, else that one). The key is `GUARD_API_KEY` in `.env`; `GUARD_BASE_URL` points it at another OpenAI-compatible endpoint.

Each turn in the run file gets `request_check` (stage, label, confidence, seconds, tokens, note, error), the run gets `classifier` (setup, cutoff, models), and `totals.request_check` counts verdicts by stage and label, notes, errors, API calls and tokens. When the API fails, the check fails closed: the note tells the agent to read the class's policy first, and the error is kept.

## Graphs

`notebooks/classifier_results.ipynb` reads the newest train and eval reports and draws the training curves, a confusion matrix per test set, recall per label, the cascade's cutoff tradeoff, and accuracy against the length-only baseline. Each figure is saved as a PNG in `figures/`. Open it with `uv run --group classifier jupyter lab notebooks/classifier_results.ipynb`. The eval command also prints each test set's confusion matrix with recall per label.
