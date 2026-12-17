# opus-review options, 2026-12-08

Served at http://127.0.0.1:8324/proto-home/opt/<file>.
Shared files: `opus-base.css` (a copy of theme-d `writeup.css`), `opus-review.css`, `opus-review.js`.
Step buttons stand in for the scroll steps.
Each page was checked at 390 px and 1280 px for every step: no horizontal scroll, no console errors.
The generator is outside the repo, so edit the HTML directly.

## 1. Survey story (why-use to why-policy)

- `why-survey-a.html`: the earlier bar chart, restored, with the readings stacked above. Each step adds one coloured bar on a 0 to 100% scale. Trade-off: no new idea, and four bars from two surveys look like one survey.
- `why-survey-b.html`: a 10 by 10 grid of 100 student icons. Steps light 57, 20, 70 and 52, each with its reading and source. Trade-off: each step resets the grid, so the four numbers are never seen together.
- `why-survey-c.html`: icons for steps 1 and 2, with the 20 daily users inside the 57 weekly users. Bars for steps 3 and 4 compare all four. Trade-off: the figure changes form in the middle. It also assumes that every daily user is a weekly user, which the source does not say.

## 2. Practice and exam (why-practice, why-exam)

- `why-practice-exam-a.html`: two panels, practice and exam, on one scale. Each group has one colour in both panels (no AI grey, plain GPT-4 orange, hint tutor green). A plain sentence under the chart explains the numbers. Trade-off: it is the tallest figure on mobile, because the panels stack.
- `why-practice-exam-b.html`: a slope chart from practice to exam, with one line per group and a label at each end. It shows the drop most directly. Trade-off: its text is the smallest on mobile, and the "about 0" and baseline points sit close together.

**Not confirmed:** the definitions of 48%, 127% and 17%. SSRN and PNAS refused the automated fetch, so I could not read Bastani et al. [3]. The sentence "48% and 127% higher than the no-AI group, on the same practice problems" follows the write-up and the brief, not the paper. Check the abstract before the final copy, in particular whether these are relative changes in the average grade.

## 3. Models lose the student (why-tom)

- `why-tom-a.html`: labelled bars. The solid part reaches the lowest model's result, and an outlined part reaches the highest. A legend names both parts, and each value has its own column, so no value sticks out. Trade-off: the reader must still learn what solid and outlined mean.
- `why-tom-b.html`: a dot plot with ranges (79 to 89%, 39 to 61%, one dot for 3%). Each end has a direct label, and nothing is faded, so it needs no legend. Trade-off: the two dots of the narrow 79 to 89% range sit close together on mobile.

## 4. Limits table

- `limits-table-a.html`: a green line icon for each layer and a red line icon for each limit. The text does not change. Trade-off: the icons are abstract (a lock, a shield, a closed eye), so they help scanning more than understanding.
- `limits-table-b.html`: the same icons plus a short chip in each cell, such as "Catches: an instruction written in Portuguese" or "Misses: a false fact inside a sentence". Trade-off: the table is longer. The chips paraphrase the page text, so check that their wording stays true.
