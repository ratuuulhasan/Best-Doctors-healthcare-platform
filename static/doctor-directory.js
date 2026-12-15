(() => {
  const form = document.querySelector('#doctor-search, #hospital-search');
  if (!form) return;
  const bn = document.documentElement.lang.startsWith('bn');
  const chips = form.querySelector('.directory-chips');
  const fields = [...form.querySelectorAll('input[name]:not([type=hidden]), input[data-filter-chip], select[name]')];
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
      const below = innerHeight - box.bottom;
      const available = box.top - (document.querySelector('body > header')?.offsetHeight || 0);
      const above = below < Math.min(menu.scrollHeight + 16, 296) && available > below;
      menu.classList.toggle('opens-up', above);
      menu.style.maxHeight = Math.min(280, Math.max(36, (above ? available : below) - 12)) + 'px';
    }
  }
  panels.forEach(panel => panel.addEventListener('toggle', positionMenus));
  window.addEventListener('resize', positionMenus);
  window.addEventListener('scroll', positionMenus, {passive: true});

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
    if (!field.options || !label || !field.closest('.doctor-more-filters')) continue;
    const lookup = document.createElement('input');
    lookup.type = 'search';
    lookup.placeholder = (bn ? 'খুঁজুন · ' : 'Search · ') + title;
    lookup.setAttribute('aria-label', lookup.placeholder);
    lookup.addEventListener('input', () => {
      const query = lookup.value.trim().toLowerCase();
      for (const option of field.options) {
        option.hidden = !!option.value && ![option.text, option.dataset.search].join(' ').toLowerCase().includes(query);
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
  // Keep the original selects as the form and dependent-location source of truth.
  for (const panel of panels) {
    const summary = panel.querySelector('summary');
    const caption = summary.querySelector('.filter-label');
    const title = caption.textContent.trim();
    const menu = panel.querySelector('div');
    menu.classList.add('dropdown-panel');
    const selects = [...menu.querySelectorAll('select:not([multiple],[size])')];
    const name = menu.querySelector('input[name=name]');
    const update = () => {
      const values = selects.filter(s => s.value).map(s => s.selectedOptions[0].text);
      if (name?.value.trim()) values.push(name.value.trim());
      caption.textContent = values.join(' · ') || title;
      summary.title = values.length ? title + ' · ' + caption.textContent : title;
      summary.setAttribute('aria-label', summary.title);
      refresh();
    };
    if (name) {
      name.setAttribute('aria-label', title);
      name.placeholder = title;
      name.closest('label').firstChild.textContent = '';
      name.addEventListener('input', update);
    }
    for (const select of selects) {
      const label = select.closest('label');
      const heading = label.firstChild.textContent.trim();
      const group = document.createElement('div');
      group.setAttribute('role', 'group');
      group.setAttribute('aria-label', heading);
      label.hidden = true;
      label.after(group);
      const render = () => {
        group.replaceChildren();
        if (selects.length > 1) {
          const text = document.createElement('span');
          text.className = 'dropdown-group';
          text.textContent = heading;
          group.append(text);
        }
        const options = [...select.options];
        const list = document.createElement('div');
        if (options.length > 10) {
          const bar = document.createElement('div');
          bar.className = 'dropdown-find';
          const icon = document.createElement('i');
          icon.className = 'bi bi-search';
          icon.setAttribute('aria-hidden', 'true');
          const input = document.createElement('input');
          input.type = 'search';
          input.placeholder = bn ? 'খুঁজুন' : 'Search';
          input.setAttribute('aria-label', input.placeholder + ' · ' + heading);
          input.addEventListener('input', () => {
            const q = input.value.trim().toLowerCase();
            options.forEach((option, index) => {
              list.children[index].hidden = !!option.value &&
                ![option.text, option.dataset.search].join(' ').toLowerCase().includes(q);
            });
          });
          bar.append(icon, input);
          group.append(bar);
        }
        for (const option of options) {
          const button = document.createElement('button');
          button.type = 'button';
          button.className = 'dropdown-option';
          button.disabled = option.disabled;
          button.textContent = option.text;
          button.setAttribute('aria-pressed', String(option.selected));
          button.addEventListener('click', () => {
            select.value = option.value;
            panel.open = false;
            summary.focus({preventScroll: true});
            select.dispatchEvent(new Event('input', {bubbles: true}));
            select.dispatchEvent(new Event('change', {bubbles: true}));
          });
          list.append(button);
        }
        group.append(list);
        update();
        positionMenus();
      };
      select.addEventListener('change', render);
      new MutationObserver(render).observe(select, {childList: true});
      render();
    }
    update();
    panel.addEventListener('toggle', () => {
      if (panel.open) {
        menu.scrollTop = 0;
        const selected = menu.querySelector('[aria-pressed=true]');
        if (selected && !menu.querySelector('input')) selected.scrollIntoView({block:'nearest'});
      }
    });
    panel.addEventListener('keydown', event => {
      if (!selects.length) return;
      const keys = ['ArrowDown', 'ArrowUp', 'Home', 'End'];
      if (event.key === 'Enter' && event.target.matches('input, .dropdown-option')) {
        event.preventDefault();
        const choice = event.target.matches('input')
          ? event.target.closest('[role=group]').querySelector('button:not([hidden],:disabled):not(:first-child)')
          : event.target;
        if (!event.repeat) choice?.click();
        return;
      }
      if (!keys.includes(event.key) || (event.target.matches('input') && ['Home','End'].includes(event.key))) return;
      event.preventDefault();
      panel.open = true;
      const items = [...menu.querySelectorAll('button:not([hidden],:disabled)')];
      if (!items.length) return;
      const current = items.indexOf(event.target);
      const next = event.key === 'Home' ? 0 : event.key === 'End' ? items.length - 1 :
        event.key === 'ArrowDown' ? (current + 1) % items.length :
          current <= 0 ? items.length - 1 : current - 1;
      items[next]?.focus();
    });
    panel.addEventListener('focusout', event => {
      if (event.relatedTarget && !panel.contains(event.relatedTarget)) panel.open = false;
    });
  }
  const badge = form.querySelector('.hospital-filter-count');
  if (badge && chips.childElementCount) {
    badge.textContent = (bn ? 'সক্রিয় ফিল্টার ' : 'Active filters ') + chips.childElementCount;
  }
})();
