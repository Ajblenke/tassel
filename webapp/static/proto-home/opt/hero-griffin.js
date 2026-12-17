const griffinOptions = [...document.querySelectorAll('.griffin-switch a')];
const currentGriffin = griffinOptions.findIndex(link => link.hasAttribute('aria-current'));

document.addEventListener('keydown', event => {
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey ||
      event.target.closest('input, textarea, select, [contenteditable], .griffin-sample-row')) return;

  const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
  if (!step) return;

  event.preventDefault();
  griffinOptions[(currentGriffin + step + griffinOptions.length) % griffinOptions.length].click();
});
