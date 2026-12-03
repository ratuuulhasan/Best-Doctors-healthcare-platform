(() => {
  const details = document.querySelector('.listing-layout .filter-box');
  if (!details) return;
  const summary = details.querySelector('summary');
  const fields = details.querySelector('.filters');
  const opener = document.querySelector('[data-open-filters]');
  const dialog = document.querySelector('#filter-dialog');
  const form = details.closest('form');
  if (!dialog?.showModal) return;
  const narrow = matchMedia('(max-width: 760px)');
  function update() {
    if (!narrow.matches && dialog.open) dialog.close();
    opener.hidden = !narrow.matches;
    details.hidden = narrow.matches;
    if (!narrow.matches) details.open = true;
  }
  opener.addEventListener('click', () => {
    dialog.querySelector('[data-filter-body]').append(fields);
    dialog.showModal();
  });
  dialog.querySelector('[data-close-filters]').addEventListener('click',()=>dialog.close());
  dialog.querySelector('[data-apply-filters]').addEventListener('click',()=>{
    dialog.close();
    details.append(fields);
    form.requestSubmit();
  });
  dialog.addEventListener('close',()=>{details.append(fields);opener.focus();});
  narrow.addEventListener('change',update);
  update();
})();
