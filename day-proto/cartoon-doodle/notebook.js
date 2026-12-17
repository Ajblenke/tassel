const colors = [
  [[255,243,217], [255,213,132]], [[252,249,206], [255,231,143]],
  [[238,249,221], [222,243,164]], [[233,249,245], [208,239,248]],
  [[238,233,253], [211,217,254]], [[255,219,202], [255,163,129]],
  [[147,149,191], [71,76,135]],
];
const stops = [465, 540, 660, 780, 900, 1020, 1260];
const places = ['Walking in', 'First class', 'Lecture', 'Exam room', 'Lab bench', 'Office hours', 'Homework'];
const star = 'm0 -17 4 12 13 5 -13 4 -4 13 -4 -13 -13 -4 13 -5z';
const sparks = `<path d="${star}" transform="translate(71 124)" fill="#faf07e"/><path d="${star}" transform="translate(454 213) scale(.6)" fill="#fdb5d4"/><path d="m85 318-16 12m13 3-10 15m377-54 10 1m-7 12 13 6" fill="none"/>`;
const windowFrame = `<path d="M337 63q51-4 98 1l2 134-98 3z" fill="var(--sky)"/>
<path d="m386 66 1 132m-49-67 99-1m-103 72 110-2" fill="none"/>
<path d="m353 89 13-11m-11 23 20-18m28 79 20-18" stroke="#fffdf0" fill="none"/>`;
const ground = `<path d="M55 364q199-9 411 1m-359 11 96-2m129 5 78-1" fill="none" opacity=".63"/>`;
const table = `<path d="M85 298q151-6 347-3l13 21-373 2z" fill="#fdca99"/><path d="m101 319-4 44h14l8-45m284 0 9 45h13l-5-45" fill="#fdca99"/>`;
const books = `<path d="m5 10 66-2 3 16-69 2q-8-7 0-16z" fill="#f9ed78"/><path d="m8 9 0-14 58-2 2 15z" fill="#b8e8ca"/><path d="m12 18 52-1m-47-17 38-1" fill="none"/>`;
const board = `<path d="M104 84q105-5 210 0l-2 149-209 2z" fill="#acd9be"/>
<path d="m110 91 197-2-2 137-195 2zm-12 147 224-2m-91-5 25-1" fill="none"/>`;
const desk = `<path d="M0 0q40-3 87 0l11 17-108 1z" fill="#ffd191"/><path d="m3 18-3 48m82-49 4 48" fill="none"/><path d="m25 4 31-1 9 8-33 1z" fill="#fffaf0" stroke-width="2"/>`;
const griffin = `<g transform="translate(298 181)">
<path d="M62 133q49-3 44-35-2-13 10-15 13 1 12 14-2 48-67 50" fill="#e99667"/>
<path d="M37 65q37-6 43 33l-2 31q18 4 15 16-3 9-39 6l-25-6q-11-19-7-49z" fill="#f4a96b"/>
<path d="M55 81q29-25 38-11-4 13-10 23 12-9 16-6-11 32-42 39-22-7-15-27z" fill="#f8cd89"/>
<path d="M36 73q-7 10-3 50l-7 8q-14 2-15 11-1 12 43 8 11-8-1-17l3-31" fill="#fff3d4"/>
<path d="m23 143 0 7m10-7 0 7m31-8 0 8m11-10 1 9" fill="none" stroke-width="2.5"/>
<path d="M30 15q39-13 47 21 9 29-19 42l-4 9-9-5-9 7-8-9-9 2q-14-14-10-36 1-20 21-31z" fill="#fff3d4"/>
<path d="M13 44q-21 1-24 19 11-5 21 3l14-8z" fill="#ffc064"/>
<path d="M19 23l1-14 53-3 2 17q-22-10-56 0z" fill="#ada0f2"/>
<path d="m4 6 45-18 49 16-47 15z" fill="#bdb0ff"/>
<path d="m51 4 37 6-1 21m-4 7 4-10 4 11z" fill="#f9ed78"/>
<ellipse cx="34" cy="46" rx="4" ry="6" fill="#232036" stroke="none"/>
<path d="m27 36q5-4 10-2m22 83q6-9 15-4" fill="none" stroke-width="2.6"/>
<ellipse cx="46" cy="57" rx="8" ry="4" fill="#f5a5ad" stroke="none"/>
</g>`;
const scenes = [
  `<path d="M70 266q18-62 61-53 26-57 81-23 37-80 116-53 72 4 119 115l-7 60-344-9z" fill="#c5e5a9" stroke="none"/>
  <circle cx="355" cy="100" r="55" fill="var(--sky)" stroke="none"/>
  <path d="M276 98q9-12 17-2 12-15 26-7m91 14q9-13 17-3 11-7 18 1" fill="none"/>
  <path d="M106 178l4 129 158 1 4-141z" fill="#ffb8bb"/>
  <path d="m86 181 106-84 99 83-92 7z" fill="#bfa8f4"/>
  <path d="M170 306v-62q17-19 36-1l1 65m-83-105 27-2v33l-26 1zm103 0 28 1v31h-28z" fill="#fff1a1"/>
  <path d="m137 203 1 30m104-29-1 30" fill="none" stroke-width="2"/>
  <path d="m187 107 2-49q27-9 44 3-20 8-44 13" fill="#ffb299"/>
  <path d="M172 310q-11 31-93 42m130-40q-1 30-61 43" fill="none" stroke-dasharray="8 6"/>
  ${griffin}
  <path d="M456 133q18 37-8 59m0-16-2 17 17-4" fill="none"/>`,
  `${windowFrame}${board}
  <path d="M143 142q12-13 27-13m-28 27q39-1 76-3m-75 20 113-3" fill="none" stroke="#345d56"/>
  <path d="M280 119q-18-7-24 10-2 18 15 21 19 2 20-14 1-10-11-17z" fill="#f9ed78"/>
  <path d="m270 130 5 7 10-13m-170 120 6 45m177-47-2 45" fill="none"/>
  <g transform="translate(143 293) scale(1.25)">${desk}</g><g transform="translate(304 283)">${desk}</g>`,
  `${windowFrame}${board}
  <g stroke="#345d56" fill="none" stroke-width="3">
  <path d="m129 200 0-82m-8 72 82 1m-62-9 49-53m-10 4 10-4 0 11m32 34 0-53 16-1m28 0 15 0 0 52-15 1m-37-10 8-5m22-24 9 5m-32 6 5-4m14 21 7-2m-131 52 57-1m16-5 38 0"/>
  </g>
  <path d="m258 253 39-9 32 50-41 10z" fill="#fdb8d4"/><path d="m264 260 33-7m-10 36 26-6" fill="none"/>
  ${table}<g transform="translate(140 273)">${books}</g><path d="m339 282 52 3-1 5-53-2-8-3z" fill="#ffb284"/>`,
  `${windowFrame}
  <path d="m339 201 95-2-107 137-116-2z" fill="#fff3a6" stroke="none" opacity=".7"/>
  <path d="m130 91 141-3 2 104-143 3z" fill="#fffdf0"/>
  <circle cx="201" cy="141" r="34" fill="#ffc5d7"/><path d="m202 118-1 23 15 13" fill="none"/>
  <g transform="translate(125 232) scale(.82)">${desk}</g><g transform="translate(313 235) scale(.74)">${desk}</g>
  <g transform="translate(198 288) scale(1.22)">${desk}</g><path d="m275 294 22 2-3 3-24-2z" fill="#cc98f1"/>`,
  `${windowFrame}${table}
  <path d="M119 283h136l-4 13-134-1z" fill="#ccbaf6"/>
  <path d="m147 282 7-78 16 2-8 75m-14-77 8-40 16 4-8 38z" fill="#bceae6"/>
  <path d="M163 226q57-24 67 49l-14 6q-8-52-47-41m-33 24 58-1m-55-26 41 2" fill="none"/>
  <path d="m283 272 2-65 21 1 1 38 17 29q9 20-20 21-33 1-34-13z" fill="#d5c5fc"/>
  <path d="m277 274 41-1 6 12q-2 12-30 10-25 0-17-21z" fill="#f7add2"/>
  <path d="m281 208 29 1m-18-42 1 8m17 1 4-7m-16 24 3-4" fill="none"/>
  <path d="m347 247 51-5 10 43-55 4z" fill="#f9ed78"/><path d="m360 271 7 7 17-21" fill="none"/>`,
  `${windowFrame}<path d="m341 203 91-3-47 120-159 24z" fill="var(--sky)" stroke="none" opacity=".65"/>
  <path d="M105 104l110-4 2 89-111 2z" fill="#c9b5ee"/><path d="m117 121 84-1-1 59-83-1z" fill="#fff0b5"/>
  <path d="m132 139 46-1m-46 13 56 0m-56 12 31-1" fill="none"/>
  ${table}<g transform="translate(266 273)">${books}</g>
  <path d="m160 296-7-31 41 1-7 30z" fill="#fdb9ce"/>
  <path d="M192 273q22-7 18 6-3 10-20 9m-27-32q-10-7 0-16m15 17q-10-7 0-16" fill="none"/>
  <path d="M227 202q-18-42 41-55 52-8 58 26 5 31-59 37l-21 17 4-17z" fill="#f9ed78"/><path d="m249 181 1 0m18-3 1 0m17-3 1 0" fill="none" stroke-width="6"/>`,
  `${windowFrame}
  <path d="M418 94q-26-5-28 15-2 17 25 15-14-7-10-15 3-9 13-15z" fill="#fff2a5" stroke-width="2"/>
  <path d="m355 158 2 0m68-6 2 0m-25 31 2 0" fill="none" stroke="#fffdf0"/>
  <path d="M223 175l109 123-216 2 64-127z" fill="#fff09a" opacity=".65" stroke="none"/>
  ${table}
  <path d="m108 294 1-11 59-2 7 13z" fill="#b7a6ef"/>
  <path d="m132 280 2-77 54-62" fill="none" stroke-width="8"/>
  <path d="M170 168q1-39 34-42 25 3 26 41-28 14-60 1z" fill="#f9ed78"/>
  <path d="m169 169 63-5m6 14 13 15m-29-11 5 14" fill="none"/>
  <path d="m222 294 15-24 45-5 22 8 32-3 17 22-51 10z" fill="#fffaf0"/>
  <path d="m278 267 24 34m-62-13 31-7m39 8 24-5" fill="none" stroke-width="2"/>
  <path d="m357 289 41-23 5 5-42 23-11 3z" fill="#ffb1c9"/>`,
];

const art = document.querySelector('.scenes');
art.innerHTML = scenes.map((scene, index) => `<svg class="scene" viewBox="0 0 520 410" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round" style="opacity:${index === 0 ? 1 : 0}">
<path d="M67 53q183-12 385-5l17 291q-192 25-408 9z" fill="var(--sky)" opacity=".22" stroke="none"/>
${ground}${scene}${sparks}</svg>`).join('');

const layers = [...art.children];
const chapters = [...document.querySelectorAll('.chapter')];
const links = [...document.querySelectorAll('nav a')];
const clock = document.querySelector('#clock');
const label = document.querySelector('.scene-label');
const indexLabel = document.querySelector('.page-index');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const mobile = matchMedia('(max-width: 720px)');
const stage = document.querySelector('.stage');
const topBar = document.querySelector('.top');
const root = document.documentElement;
let anchors = [];
let frame = 0;
let active = -1;
let lastMinute = -1;

function measure() {
  const inset = topBar.offsetHeight + (mobile.matches ? stage.offsetHeight : 0);
  const bottom = root.scrollHeight - innerHeight;
  anchors = chapters.map((chapter, index) => index === 0 ? 0 :
    Math.min(bottom, chapter.getBoundingClientRect().top + scrollY - inset));
  queueRender();
}

function render() {
  frame = 0;
  const y = Math.max(0, scrollY);
  let from = anchors.findLastIndex(anchor => anchor <= y + 1);
  from = Math.max(0, from);
  const to = Math.min(from + 1, stops.length - 1);
  const distance = anchors[to] - anchors[from];
  const fraction = distance > 0 ? Math.max(0, Math.min(1, (y - anchors[from]) / distance)) : 0;
  const current = fraction < 0.5 ? from : to;
  const blend = reduced.matches ? Number(current === to && to !== from) : fraction;
  const ease = blend * blend * (3 - 2 * blend);
  const minute = reduced.matches ? stops[current] : Math.round(stops[from] + (stops[to] - stops[from]) * fraction);
  if (minute !== lastMinute) {
    const time = [Math.floor(minute / 60), minute % 60].map(value => String(value).padStart(2, '0')).join(':');
    clock.textContent = time;
    clock.dateTime = time;
    lastMinute = minute;
  }
  ['--paper', '--sky'].forEach((property, index) => {
    const color = colors[from][index].map((channel, i) => Math.round(channel + (colors[to][index][i] - channel) * blend));
    root.style.setProperty(property, `rgb(${color.join(' ')})`);
  });
  layers.forEach((layer, index) => {
    layer.style.opacity = index === from ? 1 - ease : index === to ? ease : 0;
    const shift = index === from ? -18 * ease : 18 * (1 - ease);
    layer.style.transform = reduced.matches ? '' : `translateY(${shift}px)`;
  });
  if (current !== active) {
    links.forEach((link, index) => {
      if (index === current) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
    label.textContent = places[current];
    indexLabel.textContent = `0${current + 1} / 07`;
    active = current;
  }
}

function queueRender() {
  if (!frame) frame = requestAnimationFrame(render);
}

addEventListener('scroll', queueRender, { passive: true });
reduced.addEventListener('change', queueRender);
const observer = new ResizeObserver(measure);
[topBar, stage, ...chapters].forEach(element => observer.observe(element));
measure();
