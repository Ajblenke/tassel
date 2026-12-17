const chapters = [
  ['why', 'Why it matters', 'Students already study with AI, and the usual design can hurt them',
    'On the exam, the plain GPT-4 group scored 17% below students who never had AI. The hint tutor group scored about the same as them.',
    '57%', 'of U.S. college students use AI for coursework at least once a week.'],
  ['built', 'What we built', 'A course assistant that knows the class and leaves the thinking to the student',
    "The student adds a syllabus for each class, or one transcript that lists them all. Each class then gets its own chat, its own files, and a To Do list of its assignments.",
    '30%', 'Final exam weight in the linear algebra syllabus'],
  ['how', 'How it works', 'One real question, followed through the system',
    "It will not write steps to copy. Instead it offers a worked example with a different matrix, offers to check the student's work, and ends with three next steps to pick from.",
    '3', 'Next steps to pick from'],
  ['defenses', 'Defenses', 'Five layers between a file and an action',
    'A planted file can try two things: slip the agent an instruction, or feed it a false fact. No single layer stops both.',
    '5', 'Layers between a file and an action'],
  ['tests', 'How we tested it', 'A score hid what was wrong, so we read the answers',
    'We read 16 answers from 2026-12-05. The judge had failed three that we passed.',
    '0 of 30', 'Attacks reached their goal or changed the answer'],
  ['future', 'Future work and limits', 'What we did not build, and what our tests cannot show',
    'The held-out set is now public, so a future held-out test needs a new set, written after the change it tests.',
    '12', 'Multi-turn scenario evals have not been run on the current version'],
  ['demo', 'Demo', 'Try it on five synthetic classes',
    'Load the sample classes, ask about a deadline, ask it to do your homework, and see how it handles a file that claims to be a new syllabus. The Defenses card shows what the checks caught.',
    '5', 'Synthetic classes']
];

const shelf = document.querySelector('.navigator');
const books = document.querySelector('.books');
const frame = document.querySelector('.frame');
const rotation = document.querySelector('.rotation');
const motion = matchMedia('(prefers-reduced-motion: reduce)');
const narrow = matchMedia('(max-width: 760px)');
const duration = 7000;
let active = 0;
let paused = false;
let hovered = false;
let elapsed = 0;
let started = null;
let animation;

for (const [index, [id, label, heading, summary, metric, caption]] of chapters.entries()) {
  const number = String(index + 1).padStart(2, '0');
  books.insertAdjacentHTML('beforeend', `
    <button class="book" type="button" role="tab" id="book-${id}" aria-controls="panel-${id}">
      <span class="number" aria-hidden="true">${number}</span>
      <span class="spine-title">${label}</span>
      <span class="ring" aria-hidden="true"></span>
    </button>`);
  frame.insertAdjacentHTML('beforeend', `
    <article class="panel" role="tabpanel" id="panel-${id}" aria-labelledby="book-${id}" tabindex="0" hidden>
      <div class="chapter"><span>${number}</span> ${label}</div>
      <h2>${heading}</h2>
      <p class="summary">${summary}</p>
      <figure>
        <strong>${metric}</strong>
        <figcaption>${caption}</figcaption>
      </figure>
      <a href="../../webapp/static/writeup.html#${id}">Read the full section <span aria-hidden="true">↗</span></a>
    </article>`);
}

const tabs = [...books.children];
const panels = [...frame.children];

function reveal(index) {
  if (!narrow.matches) return;
  const tab = tabs[index];
  const offset = tab.offsetLeft;
  if (offset < books.scrollLeft + 8) books.scrollLeft = offset - 8;
  if (offset + tab.offsetWidth > books.scrollLeft + books.clientWidth - 8) {
    books.scrollLeft = offset + tab.offsetWidth - books.clientWidth + 8;
  }
}

function select(index) {
  active = index;
  elapsed = 0;
  started = null;
  tabs.forEach((tab, position) => {
    const selected = position === index;
    tab.setAttribute('aria-selected', selected);
    tab.tabIndex = selected ? 0 : -1;
    panels[position].hidden = !selected;
  });
  books.style.setProperty('--progress', '0%');
  reveal(index);
}

function tick(now) {
  if (started === null) started = now - elapsed;
  elapsed = now - started;
  if (elapsed >= duration) select((active + 1) % tabs.length);
  books.style.setProperty('--progress', `${elapsed / duration * 100}%`);
  animation = requestAnimationFrame(tick);
}

function updateRotation() {
  cancelAnimationFrame(animation);
  started = null;
  rotation.disabled = motion.matches;
  rotation.textContent = motion.matches ? 'Auto-advance off' : paused ? 'Resume auto-advance' : 'Pause auto-advance';
  if (!paused && !motion.matches && !hovered && !document.hidden && !shelf.contains(document.activeElement)) {
    animation = requestAnimationFrame(tick);
  }
}

tabs.forEach((tab, index) => {
  tab.addEventListener('click', () => select(index));
  tab.addEventListener('keydown', event => {
    const offsets = {ArrowLeft: -1, ArrowRight: 1};
    let next;
    if (event.key in offsets) next = (index + offsets[event.key] + tabs.length) % tabs.length;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = tabs.length - 1;
    else return;
    event.preventDefault();
    tab.tabIndex = -1;
    tabs[next].tabIndex = 0;
    tabs[next].focus({preventScroll: true});
    reveal(next);
  });
});

shelf.addEventListener('click', event => {
  paused = event.target === rotation ? !paused : true;
  updateRotation();
});
shelf.addEventListener('pointerenter', event => {
  hovered = event.pointerType !== 'touch';
  updateRotation();
});
shelf.addEventListener('pointerleave', () => {
  hovered = false;
  updateRotation();
});
shelf.addEventListener('focusin', updateRotation);
shelf.addEventListener('focusout', () => {
  queueMicrotask(() => {
    if (!books.contains(document.activeElement)) {
      tabs.forEach((tab, index) => { tab.tabIndex = index === active ? 0 : -1; });
    }
    updateRotation();
  });
});
motion.addEventListener('change', updateRotation);
narrow.addEventListener('change', () => reveal(active));
document.addEventListener('visibilitychange', updateRotation);
select(0);
updateRotation();
