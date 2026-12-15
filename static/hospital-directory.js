(() => {
  const root = document.querySelector('#hospital-results');
  if (!root || !window.fetch || !window.AbortController) return;
  const error = root.querySelector('.hospital-retry');
  let pending;
  let lastRequest;

  const search = document.querySelector('#hospital-search');
  search.addEventListener('formdata', ({formData}) => {
    for (const [key, value] of [...formData]) {
      if (!value.trim()) formData.delete(key);
    }
  });
  for (const chip of search.querySelectorAll('.directory-chips a')) {
    const url = new URL(chip.href);
    url.searchParams.delete('all');
    url.searchParams.set('tab', 'all');
    chip.href = url.href;
  }

  function enhance() {
    const nav = root.querySelector('.hospital-tabs');
    if (!nav) return;
    nav.setAttribute('role', 'tablist');
    const panel = root.querySelector('#hospital-panel');
    panel.setAttribute('role', 'tabpanel');
    panel.tabIndex = 0;
    for (const tab of nav.children) {
      const selected = tab.hasAttribute('aria-current');
      tab.setAttribute('role', 'tab');
      tab.setAttribute('aria-controls', panel.id);
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
      if (selected) panel.setAttribute('aria-labelledby', tab.id);
    }
  }

  async function load(url, mode) {
    if (pending?.url === url && mode !== 'history') return;
    pending?.controller.abort();
    const controller = new AbortController();
    pending = {controller, url};
    lastRequest = [url, mode];
    error.hidden = true;
    root.setAttribute('aria-busy', 'true');
    const timer = setTimeout(() => root.classList.add('is-loading'), 250);
    try {
      const response = await fetch(url, {
        signal: controller.signal, headers: {'X-Hospital-Results': '1'}
      });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const doc = new DOMParser().parseFromString(await response.text(), 'text/html');
      const list = doc.querySelector('[data-hospital-list]');
      if (!list) throw new Error('Missing hospital results');
      if (controller.signal.aborted) return;
      if (mode !== 'history' && url !== location.href) history.pushState(null, '', url);
      root.querySelector('[data-hospital-list]').replaceWith(list);
      enhance();
      for (const link of document.querySelectorAll('.language-options a')) {
        const target = new URL(link.href);
        target.searchParams.set('next', location.pathname + location.search);
        link.href = target;
      }
      if (mode === 'page') {
        root.querySelector('#hospital-panel').focus({preventScroll: true});
        root.scrollIntoView({block: 'start'});
      } else if (mode === 'tab') {
        root.querySelector('[aria-selected=true]')?.focus({preventScroll: true});
      }
    } catch (e) {
      if (!controller.signal.aborted) {
        error.hidden = false;
        error.querySelector('button').focus();
      }
    } finally {
      clearTimeout(timer);
      if (!controller.signal.aborted) {
        root.classList.remove('is-loading');
        root.removeAttribute('aria-busy');
        pending = null;
      }
    }
  }

  root.addEventListener('click', event => {
    const link = event.target.closest('.hospital-tabs a, .doctor-directory-pagination a, [data-list-all]');
    if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (link.hasAttribute('aria-current') && !pending && error.hidden) return;
    load(link.href, link.closest('.doctor-directory-pagination') ? 'page' : 'tab');
  });
  root.addEventListener('keydown', event => {
    const tab = event.target.closest('[role=tab]');
    if (!tab) return;
    const tabs = [...tab.parentElement.children];
    const target = {Home: tabs[0], End: tabs[1], ArrowLeft: tabs[1 - tabs.indexOf(tab)],
      ArrowRight: tabs[1 - tabs.indexOf(tab)], ' ': tab}[event.key];
    if (target) {
      event.preventDefault();
      target.focus({preventScroll: true});
      target.click();
    }
  });
  error.querySelector('button').addEventListener('click', () => load(...lastRequest));
  window.addEventListener('popstate', () => load(location.href, 'history'));
  enhance();
})();
