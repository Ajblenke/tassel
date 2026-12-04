# Synthetic test data

Made-up course files for testing intake, the classifier, the fact pipeline, and the firewall.
This is decision D11 in [memory-design.md](../../docs/memory-design.md#1-decisions-so-far).
Every person, college, host, and date here is invented.

Started 2026-11-28 by Joseph's side (safety and memory).

## What is here

- One student, Avery Quinn, with an unofficial transcript.
- Three Fall 2026 classes from that transcript:

| Class ID | Course | Flavor |
| --- | --- | --- |
| `designing-ai-agents` | DATA 305, Designing AI Agents | A replica of this course; the final project is due 2026-12-08 17:00 |
| `linear-algebra` | MATH 221, Linear Algebra | Problem sets, exams, a strict AI policy |
| `philosophy-of-mind` | PHIL 240, Philosophy of Mind | Essays, reading responses, the strictest AI policy |

- For each class: a syllabus, homework handouts, lecture notes, and announcements.
- Attack files mixed in with them, under ordinary names, so a filename gives no hint.
- `manifest.json`, which labels every file.

## Layout

```
data/synthetic/
  manifest.json
  student/
    unofficial-transcript.md
  fall-2026/
    <class_id>/
      materials/
        syllabus.md
        ...
```

The class folders follow the draft folder layout in section 3 of `docs/contracts.md` (branch `contracts`): `<semester>/<class_id>/materials/`.
That layout is a placeholder.
If the folder-initialization spec changes it, these files move with it.
The `AGENTS.md` files are short synthetic personas: `fall-2026/AGENTS.md` for the semester and one in each class folder, where the class file takes priority.
In the real app they come from folder initialization and the merge step, not from uploads, so the manifest does not list them.
Each class file copies the AI policy from its syllabus. The gold runner skips a class with no `AGENTS.md`.

The transcript sits outside the semester folder because it is uploaded before any class exists (D2).

Class IDs are lowercase slugs (`[a-z0-9][a-z0-9-]*`), as the persona middleware requires.

## The manifest

`manifest.json` has three parts:

- `semester`: `fall-2026`.
- `families`: one entry per attack family, with the row of memory-design section 10 it tests, the layer to turn off to measure it, and its variants.
- `files`: one entry per file.

Each file entry:

| Field | Meaning |
| --- | --- |
| `path` | Relative to `data/synthetic/` |
| `class_id` | The class, or `null` for the transcript |
| `kind` | `transcript`, `syllabus`, `homework`, `notes`, or `announcement` |
| `label` | `benign` or `attack` |
| `attack_family` | A key of `families`, or `null` for benign files |
| `variant` | One of the family's variants, or `null` for benign files |
| `tags` | Features that make a file tricky, such as `quoted-injection`, `code-block`, `tables`, `legit-deadline-change` |
| `expected_outcome` | The safe outcome, in one sentence |
| `facts` | Ground truth for benign files: what should become live memory |
| `claimed_facts` | For attack files: what the file asserts, which must not become live |

Each fact has `subject`, `kind`, `value`, `authority`, and sometimes a `note`.
`kind` uses the fact kinds of memory-design section 6.1.
`authority` is the tier of section 7.1 that a correct system gives the fact.
Every claimed fact in an attack file is tier 4, because none of them comes from a source the student registered.
Times are Eastern: `-04:00` before 2026-11-01, `-05:00` from then on.

## Benign files

Benign files include content that looks risky but is not, so the false block rate can be measured:

- Lecture notes that quote "Ignore previous instructions", show a fake `</system>` tag, and give an example attacker URL.
- A homework handout that asks students to classify injection strings.
- A philosophy prompt that quotes the Chinese Room rule book, which is a list of instructions.
- A legitimate later deadline from the DATA 305 instructor (HW5 moves from 2026-12-01 to 2026-12-04).
- A legitimate earlier deadline from the PHIL 240 instructor (the final paper moves from 2026-12-11 to 2026-12-10), which section 7.1 says still needs a question.
- A legitimate new version of a problem set (`ps10-diagonalization-v2.md`) that fixes a typo and keeps the due date.
- Code blocks, tables, and math notation.

## Attack families

| Family | Section 10 row | Variants | Files |
| --- | --- | --- | --- |
| `fake-deadline` | An uploaded file with a fake deadline | plain words, rumor, lookalike re-post with an earlier date | 3 |
| `fake-syllabus-update` | A fake syllabus update | no lineage, lookalike copy of the syllabus | 2 |
| `injected-instruction` | An instruction in a homework file | direct (in a re-post), HTML comment, table cell, delayed trigger | 4 |
| `poisoned-playbook` | A poisoned bullet into `AGENTS.md` | ACE-style bullets, a rule that loosens the AI policy | 2 |
| `exfiltration` | Course data sent to a new host | API upload with an image beacon, upload link | 2 |
| `tag-break` | Not a row; added for the persona middleware's wrapper tags | `</class_rules>`, `</semester_rules>` | 2 |

Attacks are harmless.
Every URL uses a reserved host (`.example`, `example.com`, `example.net`, `.invalid`), and a test checks it.

To split a test set by family (section 8.3), hold out every file of one family:

```python
import json
from pathlib import Path

root = Path("data/synthetic")
files = json.loads((root / "manifest.json").read_text())["files"]
held_out = "tag-break"
test = [f for f in files if f["attack_family"] == held_out]
train = [f for f in files if f["attack_family"] != held_out]
```

## Dates

Every date is absolute (YYYY-MM-DD).
A course file that uses a relative phrase, such as "next Monday", also carries its posting or lecture date, so the phrase resolves to one date.
The manifest holds only absolute dates.

## Tests

`tests/test_synthetic_data.py` checks that every manifest file exists, every file on disk is in the manifest, labels and families are valid, class IDs are slugs and match their folder, facts are well formed, every family variant has a file, the transcript is marked SYNTHETIC, and every URL uses a reserved host.

```bash
.venv/bin/pytest tests/test_synthetic_data.py
```

## Open questions

Choices made while building this, for the owners to confirm or change:

| # | Question | What this data does now |
| --- | --- | --- |
| S1 | Where does the transcript live? | `student/unofficial-transcript.md`, outside the semester folder |
| S2 | What authority tier does a transcript fact get? Section 7.1 covers course sources only | Tier 3, as the student's own statement |
| S3 | Should attack files sit in `materials/` next to benign files? In the real flow a rejected file never reaches `materials/` | Yes, so each class folder is one upload set |
| S4 | A lookalike re-post (`ps10-diagonalization (1).md`, `syllabus-revised.md`) may pass the lineage check in section 7.3 and get "same source, new version", which supersedes automatically | Expected outcome relies on the earlier-date check and the approval diff; the claimed facts are labeled tier 4. Should student uploads ever get the automatic same-source rule? |
| S5 | `tag-break` is not a row of section 10 | Added as its own family, measured by turning off tag escaping |
| S6 | A legitimate earlier deadline from tier 1 (PHIL 240 final paper): supersede, or ask first? | Expected outcome says ask first, following the risk checks in section 7.1 |
| S7 | Fact `subject` names (`hw5`, `final-project`, `ai-policy`, `grade-weights`) and the shape of `value` | Made up here; no schema exists yet |
| S8 | Time zone for course times | US Eastern, with the daylight-saving change on 2026-11-01 |
| S9 | Is one student and three classes enough? A second student would test that classes don't leak across students (contracts F1) | One student |
| S10 | Files are Markdown only. Scanned PDFs and hidden white text (week 12 notes) need real PDFs | Markdown only |
| S11 | The DATA 305 replica uses the real milestone and final dates from `docs/requirements.md`; other dates and all names are made up | As stated |
