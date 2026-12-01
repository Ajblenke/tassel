---
name: notes
description: Study notes for one topic, with key terms, explanations, examples, and sources. Use when asked for notes, a summary, or a study guide.
---

# Notes page

1. Use only the content in your task. Group it into 3 to 6 sections, from basics to harder ideas.
2. Start with a one-paragraph overview, then the sections, then a "Key terms" list, then "Sources".
3. Explain each idea in plain words, then give one example. Put code in `<pre><code>`.
4. In "Sources", name the file or URL each part came from.
5. Fill in the template below. Keep the `<meta http-equiv>` line exactly as it is. No scripts, no remote images or fonts.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TOPIC: notes</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 46rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.55; color: #1d2433; background: #fdfdfb; }
  h1 { font-size: 1.7rem; } h2 { border-bottom: 1px solid #d8dbe2; padding-bottom: .2rem; margin-top: 2rem; }
  pre { background: #f2f3f6; padding: .8rem; overflow-x: auto; border-radius: 6px; }
  dt { font-weight: 600; } dd { margin: 0 0 .6rem 1rem; }
  .overview { background: #eef4ff; padding: .8rem 1rem; border-radius: 6px; }
</style>
</head>
<body>
<h1>TOPIC</h1>
<p class="overview">OVERVIEW</p>
<h2>SECTION TITLE</h2>
<p>EXPLANATION</p>
<p><strong>Example:</strong> EXAMPLE</p>
<h2>Key terms</h2>
<dl><dt>TERM</dt><dd>DEFINITION</dd></dl>
<h2>Sources</h2>
<ul><li>SOURCE</li></ul>
</body>
</html>
```
