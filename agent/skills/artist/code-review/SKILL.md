---
name: code-review
description: A teaching code review of the student's own code, with numbered comments on what works, what to fix, and why. Use when asked to review code.
---

# Code review page

1. Start with one or two sentences on what the code does. Then show the code from your task exactly, in `<pre><code>`, with `<`, `>` and `&` written as `&lt;`, `&gt;` and `&amp;`.
2. List what the code does well, then up to 8 comments, most important first.
3. Each comment says the line, the problem, and why it matters. Mark it `fix` (a bug or a wrong result) or `consider` (clarity, style or speed).
4. Hide the hint toward a fix in `<details>`, so the student can try first. This is for learning: give hints and small examples, not a rewritten solution, because the code may be graded work.
5. End with "Try next": 2 to 4 steps, each with the tick box from the template.
6. Then "Sources": the assignment or course file the code is for, and any lecture notes or files a comment relies on, by file name, once each. The student's own code counts as "Your code". No web pages unless your task gave you one.
7. Fill in the template below. Keep the `<meta http-equiv>` line exactly as it is. No scripts or buttons.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FILE NAME: code review</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.55; color: #1d2433; background: #fdfdfb; }
  pre { background: #f2f3f6; padding: .8rem; overflow-x: auto; border-radius: 6px; }
  .overview { background: #eef4ff; padding: .8rem 1rem; border-radius: 6px; }
  .good { background: #ecf7ee; padding: .6rem 1rem .6rem 2rem; border-radius: 6px; }
  .comment { border-left: 4px solid #e0a43a; padding: .2rem 1rem; margin: 1rem 0; } .comment.fix { border-left-color: #c2410c; }
  .line { font-family: ui-monospace, monospace; color: #5b6272; }
  summary { cursor: pointer; color: #2456b3; font-weight: 600; }
  .todo { list-style: none; padding: 0; }
</style>
</head>
<body>
<h1>Code review: FILE NAME</h1>
<p class="overview">WHAT THE CODE DOES</p>
<h2>The code</h2>
<pre><code>CODE</code></pre>
<h2>What works</h2>
<ul class="good"><li>STRENGTH</li></ul>
<h2>Comments</h2>
<div class="comment fix">
  <p class="line">Line N</p>
  <p><strong>PROBLEM.</strong> WHY IT MATTERS</p>
  <details><summary>Hint</summary><p>HINT</p></details>
</div>
<div class="comment consider">
  <p class="line">Line N</p>
  <p><strong>PROBLEM.</strong> WHY IT MATTERS</p>
  <details><summary>Hint</summary><p>HINT</p></details>
</div>
<h2>Try next</h2>
<ul class="todo"><li><label><input type="checkbox"> <span>STEP</span></label></li></ul>
<h2>Sources</h2>
<ul class="sources"><li>SOURCE</li></ul>
</body>
</html>
```
