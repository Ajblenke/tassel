---
name: code-review
description: A teaching code review of the student's own code, with numbered comments on what works, what to fix, and why. Use when asked to review code.
---

# Code review page

1. Show the code from your task exactly, in `<pre><code>`, with line numbers in the comments that refer to it.
2. Start with what the code does well, then up to 8 comments, most important first.
3. Each comment says the line, the problem, why it matters, and a hint toward a fix.
4. This is for learning. Give hints and small examples, not a full rewritten solution, because the code may be graded work.
5. Fill in the template below. Keep the `<meta http-equiv>` line exactly as it is. No scripts.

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
  .good { background: #ecf7ee; padding: .6rem 1rem; border-radius: 6px; }
  .comment { border-left: 4px solid #e0a43a; padding: .2rem 1rem; margin: 1rem 0; }
  .line { font-family: ui-monospace, monospace; color: #5b6272; }
</style>
</head>
<body>
<h1>Code review: FILE NAME</h1>
<pre><code>CODE</code></pre>
<h2>What works</h2>
<p class="good">STRENGTHS</p>
<h2>Comments</h2>
<div class="comment">
  <p class="line">Line N</p>
  <p><strong>PROBLEM.</strong> WHY IT MATTERS</p>
  <p>Hint: HINT</p>
</div>
</body>
</html>
```
