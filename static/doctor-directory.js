(() => {
  const form = document.querySelector('#doctor-search, #hospital-search');
  if (!form) return;
  const bn = document.documentElement.lang.startsWith('bn');
  const chips = form.querySelector('.directory-chips');
  const fields = [...form.querySelectorAll('input[name]:not([type=hidden]), select[name]')];
  const active = field => field.type === 'checkbox' ? field.checked : !!field.value.trim();
  const count = document.createElement('span');
  const more = form.querySelector('.doctor-more-filters');
  if (more) {
    more.querySelector('.filter-label').append(count);
    // Reserve only the expanded panel's height, leaving all six grid cells intact.
    const grid = more.parentElement;
    const panel = more.querySelector('.filters');
    const reserve = () => grid.style.setProperty('--advanced-height',
      more.open ? panel.offsetHeight + 'px' : '0px');
    new ResizeObserver(reserve).observe(panel);
    more.querySelector('summary').addEventListener('click', () => queueMicrotask(reserve));
    more.addEventListener('toggle', reserve);
  }
  const panels = form.querySelectorAll('.doctor-filter-row details:not(.doctor-more-filters)');
  function positionMenus() {
    for (const trigger of panels) {
      if (!trigger.open) continue;
      const box = trigger.getBoundingClientRect();
      const menu = trigger.querySelector('div');
      const left = Math.max(12, Math.min(box.left, innerWidth - menu.offsetWidth - 20));
      menu.style.left = (left - box.left) + 'px';
      const below = innerHeight - box.bottom;
      const above = below < Math.min(menu.scrollHeight + 24, 280) && box.top > below;
      menu.classList.toggle('opens-up', above);
      menu.style.maxHeight = Math.max(100, (above ? box.top : below) - 24) + 'px';
    }
  }
  panels.forEach(panel => panel.addEventListener('toggle', positionMenus));
  window.addEventListener('resize', positionMenus);

  function refresh() {
    for (const panel of form.querySelectorAll('details')) {
      const n = fields.filter(field => panel.contains(field) && active(field)).length;
      panel.classList.toggle('filter-selected', n > 0);
      if (panel.matches('.doctor-more-filters')) count.textContent = n ? ' (' + n + ')' : '';
    }
  }
  refresh();
  form.addEventListener('input', refresh);
  form.addEventListener('change', refresh);
  document.addEventListener('click', event => {
    for (const panel of form.querySelectorAll('details[open]')) {
      if (!panel.contains(event.target) && (panel !== more || !form.contains(event.target))) panel.open = false;
    }
  });
  form.addEventListener('keydown', event => {
    if (event.key === 'Enter' && event.target.matches('summary')) {
      event.preventDefault();
      if (!event.repeat) event.target.click();
      return;
    }
    const panel = event.target.closest('details[open]');
    if (event.key === 'Escape' && panel) {
      panel.open = false;
      panel.querySelector('summary').focus();
    }
  });

  for (const field of fields) {
    const url = new URL(location.href);
    const label = field.closest('label');
    const title = label?.firstChild.textContent.trim() || '';
    if (active(field) && url.searchParams.get(field.name)) {
      url.searchParams.delete(field.name);
      url.searchParams.delete('page');
      url.hash = new URL(form.action).hash;
      const link = document.createElement('a');
      link.href = url.href;
      const value = field.type === 'checkbox' ? label.textContent.trim()
        : field.selectedOptions?.[0]?.textContent.trim() || field.value;
      link.textContent = title ? title + ' · ' + value : value;
      link.setAttribute('aria-label', (bn ? 'মুছুন ' : 'Remove ') + link.textContent);
      const icon = document.createElement('i');
      icon.className = 'bi bi-x-lg';
      icon.setAttribute('aria-hidden', 'true');
      link.append(icon);
      chips.append(link);
    }
    if (!field.options || !label) continue;
    const lookup = document.createElement('input');
    lookup.type = 'search';
    lookup.placeholder = (bn ? 'খুঁজুন · ' : 'Search · ') + title;
    lookup.setAttribute('aria-label', lookup.placeholder);
    lookup.addEventListener('input', () => {
      const query = lookup.value.trim().toLowerCase();
      for (const option of field.options) {
        option.hidden = !!option.value && !option.text.toLowerCase().includes(query);
      }
    });
    lookup.addEventListener('keydown', event => {
      if (event.key === 'Enter') {
        event.preventDefault();
        field.focus();
      }
    });
    const group = document.createElement('div');
    const sync = () => {
      lookup.value = '';
      if (field.options.length > 10 && !group.isConnected) {
        label.before(group);
        group.append(lookup, label);
      } else if (field.options.length <= 10 && group.isConnected) {
        group.replaceWith(label);
      }
      refresh();
    };
    new MutationObserver(sync).observe(field, {childList: true});
    sync();
  }
  const badge = form.querySelector('.hospital-filter-count');
  if (badge && chips.childElementCount) {
    badge.textContent = (bn ? 'সক্রিয় ফিল্টার ' : 'Active filters ') + chips.childElementCount;
  }
})();
