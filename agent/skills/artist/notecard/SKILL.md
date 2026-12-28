---
name: notecard
description: A print-friendly adaptive handwritten exam notecard blueprint prioritized by mastery gaps and the class exam-aid rule. Use when asked for an exam notecard, cheat sheet blueprint, or handwritten study sheet.
---

# Exam notecard blueprint page

1. Use only course content, skill map results, and the syllabus exam-aid rule from your task.
2. This page is a blueprint for the student to handwrite by hand in their own words, never a cram sheet to print and tape.
3. Never copy graded assignment problems or write graded solutions.
4. Tailor the card budget and layout note to the class's exam-aid rule (for example, one handwritten 8.5x11 page both sides or one 3x5 index card).
5. Group subskills strictly by mastery priority:
   - Priority 1 (`class="priority-1"`): gaps (levels 0 to 2) and "told" subskills that need review, with a concise concept trigger, a "Write in your own words" prompt, a "Pitfall to watch for" note from recorded misconceptions, and a "Written on my card" checkbox.
   - Priority 2 (`class="priority-2"`): developing subskills (level 3) as compact formula or decision-rule triggers with a "Written on my card" checkbox.
   - Skip / Space-Permitting (`class="skip-mastered"`): mastered subskills (levels 4 to 5) listed briefly so the student does not waste notecard space on ideas they already recall independently.
6. Cite every course file used in `<ul class="sources">`, and optionally cite the source file on each card item.
7. Fill in the template below and keep the `<meta http-equiv>` line exactly as it is, with zero scripts, zero forms, and zero remote loads.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TOPIC: notecard</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 52rem; margin: 1.5rem auto; padding: 0 1rem; line-height: 1.45; color: #1d2433; background: #fdfdfb; }
  h1 { font-size: 1.55rem; margin-bottom: .3rem; }
  h2 { font-size: 1.15rem; border-bottom: 2px solid #d8dbe2; padding-bottom: .2rem; margin-top: 1.4rem; }
  .banner { background: #eef4ff; border-left: 4px solid #2456b3; padding: .6rem .9rem; border-radius: 6px; margin: .8rem 0; }
  .card { border: 1px solid #d8dbe2; border-radius: 8px; padding: .7rem .9rem; margin: .7rem 0; background: #fff; break-inside: avoid; }
  .priority-1 .card { border-left: 4px solid #c2410c; }
  .priority-2 .card { border-left: 4px solid #d97706; }
  .skip-mastered { background: #f3f5f8; border-radius: 8px; padding: .6rem 1rem; margin-top: 1.2rem; }
  .card h3 { margin: 0 0 .35rem; font-size: 1rem; }
  .card p { margin: .3rem 0; }
  .own-words { background: #f8fafc; padding: .35rem .6rem; border-radius: 4px; }
  .pitfall { color: #8a2c0a; }
  .written { display: inline-flex; align-items: center; gap: .35rem; margin-top: .4rem; font-size: .9rem; color: #374151; }
  .src { color: #5b6272; font-size: .85rem; margin-top: .25rem; }
  @media print {
    body { max-width: none; margin: 0; padding: .35in; background: #fff; color: #000; font-size: 10pt; }
    .banner { background: #fff; border: 1px solid #444; }
    .card { border: 1px solid #666; box-shadow: none; break-inside: avoid; page-break-inside: avoid; }
    .skip-mastered { background: #fff; border: 1px dashed #666; break-inside: avoid; }
  }
</style>
</head>
<body>
<h1>TOPIC: notecard</h1>
<div class="banner">
  <p><strong>Exam aid:</strong> EXAM_AID_RULE</p>
  <p><strong>Handwrite:</strong> CARD_LAYOUT_NOTE</p>
</div>
<section class="priority-1" data-priority="1">
  <h2>Priority 1 — Write First (Gaps &amp; Told)</h2>
  <article class="card">
    <h3>SUBSKILL_NAME</h3>
    <p><strong>Trigger:</strong> CONCEPT_TRIGGER</p>
    <p class="own-words"><strong>Write in your own words:</strong> OWN_WORDS_PROMPT</p>
    <p class="pitfall"><strong>Pitfall to watch for:</strong> PITFALL_NOTE</p>
    <label class="written"><input type="checkbox"> <span>Written on my card</span></label>
    <p class="src">Source: SOURCE_FILE</p>
  </article>
</section>
<section class="priority-2" data-priority="2">
  <h2>Priority 2 — Compact Triggers (Developing, Level 3)</h2>
  <article class="card">
    <h3>SUBSKILL_NAME</h3>
    <p><strong>Rule:</strong> FORMULA_OR_DECISION_RULE</p>
    <label class="written"><input type="checkbox"> <span>Written on my card</span></label>
    <p class="src">Source: SOURCE_FILE</p>
  </article>
</section>
<section class="skip-mastered" data-priority="skip">
  <h2>Skip / Space-Permitting (Mastered, Levels 4–5)</h2>
  <ul>
    <li>MASTERED_SUBSKILL</li>
  </ul>
</section>
<h2>Sources</h2>
<ul class="sources">
  <li>SOURCE_FILE</li>
</ul>
</body>
</html>
```
