---
name: quiz
description: A self-check practice quiz with hidden answers and explanations. Use when asked for a quiz, practice questions, or flashcards.
---

# Quiz page

1. Write 5 to 10 questions from the content in your task only, from easy to hard.
2. Mix kinds: multiple choice, short answer, and "explain why", and name the kind in each question's `kind` tag.
   A short answer or "explain why" question has no choices; its answer says what a good answer must include.
3. Hide each answer in a `<details>` block with a one or two sentence explanation and its source. No scripts are needed or allowed.
   Give each question the "I got this right" box from the template, and end with the empty score line: the page counts the ticked boxes itself.
   Don't add buttons, score boxes, or anything else that would need a script.
4. This is practice for learning. Don't copy questions from a graded assignment or exam, and don't answer graded work.
5. Fill in the template below. Keep the `<meta http-equiv>` line exactly as it is.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TOPIC: practice quiz</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 46rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.55; color: #1d2433; background: #fdfdfb; }
  .q { border: 1px solid #d8dbe2; border-radius: 8px; padding: .8rem 1rem; margin: 1rem 0; }
  .q ol { list-style: upper-alpha; }
  details { margin-top: .5rem; } summary { cursor: pointer; color: #2456b3; font-weight: 600; }
  .src { color: #5b6272; font-size: .9rem; } .kind { color: #5b6272; font-size: .8rem; text-transform: uppercase; margin-left: .4rem; }
  body { counter-reset: total score; } .q { counter-increment: total; } .got input:checked + span { counter-increment: score; }
  .got { display: block; margin-top: .5rem; color: #5b6272; } .score::before { content: "Score: " counter(score) " of " counter(total); font-weight: 600; }
</style>
</head>
<body>
<h1>TOPIC: practice quiz</h1>
<p>Try each question, then open the answer.</p>
<div class="q">
  <p><strong>1.</strong> QUESTION <span class="kind">Multiple choice</span></p>
  <ol><li>CHOICE</li><li>CHOICE</li><li>CHOICE</li><li>CHOICE</li></ol>
  <details><summary>Answer</summary><p>ANSWER. EXPLANATION</p><p class="src">Source: SOURCE</p></details>
  <label class="got"><input type="checkbox"><span>I got this right</span></label>
</div>
<div class="q">
  <p><strong>2.</strong> QUESTION <span class="kind">Short answer</span></p>
  <details><summary>Answer</summary><p>A GOOD ANSWER, AND WHAT IT MUST INCLUDE</p><p class="src">Source: SOURCE</p></details>
  <label class="got"><input type="checkbox"><span>I got this right</span></label>
</div>
<p class="score"></p>
</body>
</html>
```
