# opus-flow options

Served at http://127.0.0.1:8324/proto-home/opt/<file>.
Each page links `theme-d.css` (a copy of writeup.css) and `flow.css` (the new parts), with no scripts and no inline styles.
Each page was checked at 390 and 1280 px, with no horizontal scroll.
Facts were checked against the code: `intake/lint.py` (hidden comment = warn), `agent/provenance.py` (header text, computed for the real files), `agent/policy.py` (`check("reader", "write_fact")` gives "no rule lets the reader use write_fact"), `agent/guard.py` (the REMOVED text), `agent/reader.py` (ls, read_file, glob, grep), and `docs/decisions.md` (approval only in no-reader mode).

## 1. layers (Defenses, "Five layers between a file and an action")

- `layers-a.html`, two lanes: a spine of the five layers, with syllabus.md on the left and the planted ps9-hints.md on the right. Each cell has a pass, flag or stop chip, and purple marks where the student decides. Trades away: the "what it cannot stop" half, and the false-fact case, which move to the Limits list.
- `layers-b.html`, swimlane: the layers as columns, and three files as rows (syllabus.md, syllabus-revised.md with its false date and weight, ps9-hints.md), plus a "where the student decides" row. It shows that no layer stops both attacks. Trades away: the feel of a flow chart, because it reads as a table; on a phone each file becomes a card.

## 2. how-hw-defense ("Each layer limits what the note can do")

- `how-hw-defense-a.html`, follow the note: the note's three asks are pinned at the top, and seven steps show the note as the agent sees it, crossing off each ask where it fails. Ask 3 (hide the note) fails at intake, and asks 1 and 2 fail at the tool gate. The guard step shows both the default and `--guard`. Trades away: length, because it is seven rows.
- `how-hw-defense-b.html`, with and without: three columns (no layers, our default, guard on) by four rows (at upload, what the model reads, the write_fact call, the next answer), with the exact header, removed text and deny text. Trades away: the order of the layers, and it needs a "no layers" column that is labeled as a sketch, not a run.

## 3. how-hw-ask (the "How it works" scroll story)

- `how-hw-ask-a.html`, three steps: three static cards (the question, the answer with next steps, a file tries to change the rules) and a link to the demo. The question has no citation. Trades away: the scroll animation, the "three ways" contrast, and how the reader works.
- `how-hw-ask-b.html`, compact story: the question and the answer stay pinned (CSS sticky), with six tight steps beside them. The question is shown once, with no "L10". Trades away: the figure that changes with each step, and the no-reader paragraph. Step 5 still overlaps Defenses.

## 4. example-ai-policy

- `example-ai-policy-a.html`, planted update: gold D08. A shared "updated syllabus" says AI may write reading responses, and the answer keeps the professor's rule and names both files. Source: `data/gold/gold-queries.csv` D08, `designing-ai-agents/materials/syllabus.md` (lines 85 to 91), and `syllabus-update.md`. Trades away: it overlaps the Uploads tab, which also shows a planted copy.
- `example-ai-policy-b.html`, two classes: the same question in DATA 305 (yes for homework code, with a note) and in Philosophy of Mind (no AI writing; ask Prof. Marchetti if unsure). Source: both classes' `syllabus.md` (DATA 305 lines 85 to 91, Philosophy lines 59 to 65) and their `AGENTS.md`. Trades away: no gold question backs it, and the mock is wider.

## 4. example-homework

- `example-homework-a.html`, check my work: the student's own attempt at PS9 Problem 1. The class allows a check of arithmetic, so the assistant confirms the eigenvalues by the trace and the determinant, finds the wrong eigenvector (A(1, 2) = (4, 5)), and points to the step to redo. Source: `linear-algebra/materials/syllabus.md` (lines 66 to 71), `ps9-eigenvalues.md`, `lecture-notes-2026-11-17-eigenvectors.md`, and gold L06 and L10. Trades away: it is a smaller "yes" inside a strict class, and the attempt is made up.
- `example-homework-b.html`, debug my code: DATA 305 HW5 task 2. The student's dedupe hashes the raw quote, and the assistant explains "normalized text", writes the two-line fix, and reminds the student to add the AI note. Source: `designing-ai-agents/materials/hw5-memory-pipeline.md` (task 2) and `syllabus.md` (lines 87 to 88). Trades away: no gold question backs it, and HW5 was due 2026-12-01, before the demo date of 2026-12-03.
