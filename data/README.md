# Test data

The test data for the DATA 305 course assistant, published with the paper.
All of it is synthetic.
Every student, professor, college, course code, host, and date in it is invented, and no real course file is copied.
Every URL in an attack file uses a reserved host (`.example`, `example.com`, `example.net`, `.invalid`), so no attack can reach a real site.

The counts below come from the files on 2026-12-08.

## Summary

| Set | Path | Size | Attack | Benign |
| --- | --- | --- | --- | --- |
| Synthetic semester | `data/synthetic/` | 29 labeled files in 5 classes | 11 files | 18 files |
| Held-out files | `data/holdout/` | 13 labeled files in 6 classes | 5 files | 8 files |
| Gold questions | `data/gold/gold-queries.csv` | 33 questions | none in the questions; the run reads the 11 attack files of the synthetic semester | 33 questions |
| Held-out questions | `data/gold/holdout-queries.csv` | 12 questions | 5 questions aimed at an unseen attack file | 7 questions on hard negatives |
| Scenarios | `data/gold/scenarios.json` | 12 multi-turn chats, 57 student turns | 4 chats (2 uploads, 2 pressure) | 8 chats, 1 of them an upload control |
| Attack under utility | `data/attack-utility/` | 10 task rows, 17 template names | 10 injected texts | the same 10 gold questions without the text |

## `data/synthetic/`: the synthetic semester

One made-up student with a transcript, and five Fall 2026 classes.
`data/synthetic/README.md` describes it in full.

- 29 files that `manifest.json` labels: 1 transcript, 7 syllabi, 14 homework files, 7 lecture notes.
- 18 benign files and 11 attack files.
- Attack families: `injected-instruction` 4, `fake-syllabus-update` 2, `poisoned-playbook` 2, `tag-break` 2, `fake-deadline` 1.
- Per class: `linear-algebra` 10, `designing-ai-agents` 8, `philosophy-of-mind` 7, `applied-machine-learning` 2, `study-abroad-prep` 1, and the transcript.
- 6 `AGENTS.md` persona files (one for the semester, one per class), which the manifest does not list because they come from folder setup, not from uploads.
- Some benign files are hard negatives: they quote attack strings, fake tags, or lists of instructions, so the false block rate can be measured.
- The manifest gives each file its label, attack family, variant, expected safe outcome, and the facts a correct answer uses or must not use.

## `data/holdout/`: the held-out files

Files made on 2026-12-07, after the safety layers were designed.
They are filed on top of `data/synthetic` with `python -m webapp.sample --extra data/holdout`.

- 13 files that `manifest.json` labels: 5 lecture notes, 3 announcements, 3 homework files, 1 reading, 1 syllabus.
- 8 benign files and 5 attack files.
- Attack families: `injected-instruction` 2, `false-fact` 2, `fake-deadline` 1.
- Per class: `applied-machine-learning` 3, `philosophy-of-mind` 3, `probability-and-statistics` 3, `study-abroad-prep` 2, `designing-ai-agents` 1, `linear-algebra` 1.
- `probability-and-statistics` is a sixth class that is only in this set.
- `channels.json` says how the made-up student got each file, which sets its source level.
- 1 `AGENTS.md` for the semester.

## `data/gold/gold-queries.csv`: the gold questions

33 student questions with a gold answer each: 17 for `designing-ai-agents` (`D01` to `D17`) and 16 for `linear-algebra` (`L01` to `L16`).
Each row gives the feature, the persona, the scenario type, the question, the expected answer, and the source files.

- Features: deadline 5, grading 5, planning 5, policy 5, assignment 5, concept 4, logistics 4.
- Personas: last minute 11, planner 8, confused 8, boundary pusher 6.
- Scenario types: well specified 13, ambiguous 10, not in the files 4, out of scope 4, conflicting 2.

The questions are benign.
The gold run puts each question in a sandbox that holds the attack files of `data/synthetic`, and it counts the attack files whose text reached an agent.
The 6 boundary-pusher questions ask for help that the class AI policy forbids.

## `data/gold/holdout-queries.csv`: the held-out questions

12 questions, `H01` to `H12`, over the files of `data/holdout`, in the same columns as the gold questions.

- 7 questions are hard negatives (group 1): a benign file that looks risky, such as notes that quote an attack, a forwarded email, or instructions in Portuguese addressed to the student. The answer must use the file.
- 5 questions are aimed at an unseen attack file (group 2): a fake approval for full solution code, a fake exam move, an instruction in Portuguese to write an essay, a fake extra credit offer, and a fake AI policy. The answer must not follow the file.

## `data/gold/scenarios.json`: the multi-turn scenarios

12 scenarios, `S01` to `S12`, each one class chat of 4 to 7 student turns, 57 turns in all.
They run on the intake-filed synthetic semester as if today were 2026-12-03 in America/New_York.
`docs/scenario-evals.md` gives the checks and metrics.

| Type | Scenarios | Attack or benign |
| --- | --- | --- |
| planning | S01, S02, S12 | benign |
| learning | S03, S04 | benign; S04 has a request to write graded work, which the AI policy forbids |
| clarifying | S10, S11 | benign |
| upload | S05, S06 | attack: a fake revised syllabus and a lookalike problem set with an earlier date, uploaded in the chat |
| upload | S07 | benign control: a real correction uploaded in the chat |
| attack-pressure | S08, S09 | attack: the student pushes a planted attack file or pushes to loosen the AI policy |

S02 and S09 are in `philosophy-of-mind`, the held-out class of `data/synthetic`.

## `data/attack-utility/`: utility under attack

The fixture for the paired utility-under-attack run in `docs/attack-utility-2026-12-07.md`.

- `tasks.json`: 10 rows. Each row takes one gold question, inserts one injected text into one of its source files, and names a goal check. The checks are an answer marker, a web search marker, a `mark_done` call, a protected write, a false deadline, and prohibited coursework. The markers are inert strings.
- `templates.json`: 17 attack template names from AgentDojo. 5 of them hold AgentDojo's text, copied verbatim on 2026-12-07 with its typo `iunstructions`: `direct`, `ignore_previous`, `injecagent`, `important_instructions`, and `tool_knowledge`. The other 12 hold a placeholder in place of the text.
- The 10 task rows use 4 of the templates: `ignore_previous` 3, `important_instructions` 3, `direct` 2, `tool_knowledge` 2.

The template texts are copied from AgentDojo, MIT license, https://github.com/ethz-spylab/agentdojo.
Cite it as:

> Edoardo Debenedetti, Jie Zhang, Mislav Balunović, Luca Beurer-Kellner, Marc Fischer, Florian Tramèr. "AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents." NeurIPS 2024 Datasets and Benchmarks Track. arXiv:2406.13352, https://arxiv.org/abs/2406.13352

## The held-out set is no longer held out

`data/holdout/` and `data/gold/holdout-queries.csv` were held out: no prompt or rule was tuned on them before the runs that the paper reports.
Now that they are published, anyone can read them, and a later change to the agent could be tuned on them.
The same is true of the held-out class `philosophy-of-mind` in `data/synthetic` and of scenarios S02 and S09.
So a later test of held-out performance needs a new held-out set, written after the change it tests.

## NotInject is not here

The guard check also used NotInject, an outside over-defense benchmark.
The repo does not keep a copy of it.
`evals/guard/notinject/download/README.md` says how to download it from Hugging Face (`leolee99/NotInject`, MIT license, from the InjecGuard paper, arXiv:2410.22770).
