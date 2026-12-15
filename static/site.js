const menu = document.querySelector('.menu-toggle');
const mainNav = document.getElementById('main-menu');
if (menu && mainNav) {
  const setMenuOpen = open => {
    mainNav.classList.toggle('open', open);
    menu.setAttribute('aria-expanded', String(open));
    if (!open) mainNav.querySelectorAll('details[open]').forEach(item => { item.open = false; });
  };
  menu.addEventListener('click', () => setMenuOpen(!mainNav.classList.contains('open')));
  document.addEventListener('click', event => {
    if (mainNav.classList.contains('open') && !menu.contains(event.target) && !mainNav.contains(event.target)) {
      setMenuOpen(false);
    }
  });
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || event.defaultPrevented || mainNav.querySelector('details[open]')) return;
    if (menu.offsetWidth && mainNav.classList.contains('open')) {
      setMenuOpen(false);
      menu.focus();
    }
  });
}

const language = document.querySelector('#main-menu .lang-switch');
if (language) {
  const trigger = language.querySelector('summary');
  const options = [...language.querySelectorAll('a')];
  language.addEventListener('keydown', event => {
    if (event.key === 'Escape' && language.open) {
      event.preventDefault();
      language.open = false;
      trigger.focus();
    }
    if (!['ArrowDown', 'ArrowUp'].includes(event.key)) return;
    event.preventDefault();
    language.open = true;
    const index = options.indexOf(document.activeElement);
    const next = event.key === 'ArrowDown' ? index + 1 : index <= 0 ? options.length - 1 : index - 1;
    options[next % options.length].focus();
  });
  const closeOutside = event => {
    if (!language.contains(event.target)) language.open = false;
  };
  document.addEventListener('click', closeOutside);
  document.addEventListener('focusin', closeOutside);
  language.addEventListener('toggle', () => {
    if (language.open && menu?.offsetWidth) {
      language.querySelector('.language-options').scrollIntoView({block: 'nearest'});
    }
  });
}

const joinMenu = document.querySelector('#join-menu');
const joinBtn = document.querySelector('#join-btn');
if (joinMenu && joinBtn) {
  joinBtn.addEventListener('click', (e) => {
    e.preventDefault();
    const isOpen = joinMenu.classList.toggle('open');
    joinBtn.setAttribute('aria-expanded', isOpen);
  });
  document.addEventListener('click', (e) => {
    if (!joinMenu.contains(e.target)) {
      joinMenu.classList.remove('open');
      joinBtn.setAttribute('aria-expanded', 'false');
    }
  });
}

const params = new URLSearchParams(location.search);
document.querySelectorAll('form[method=get] select').forEach(el => {
  if (params.has(el.name)) el.value = params.get(el.name);
});

const toggle = document.querySelector('#view-mode');
if (toggle) {
  toggle.addEventListener('click', () => {
    const cards = document.querySelector('#cards');
    if (!cards) return;
    const list = cards.classList.toggle('list');
    toggle.textContent = list ? toggle.dataset.gridLabel : toggle.dataset.listLabel;
    toggle.setAttribute('aria-pressed', list);
  });
}

for (const [parent, child] of [['division', 'district'], ['district', 'upazila'], ['chamber_district', 'chamber_city']]) {
  const source = document.querySelector('select[name=' + parent + ']');
  const profileForm = source?.form?.id === 'doctor-profile-form';
  const target = document.querySelector('select[name=' + child + ']')
    || (child === 'upazila' && document.querySelector(profileForm ? '#doctor-profile-form select[name=city]' : 'select[name=location]'));
  if (!source || !target) continue;
  const directoryOptions = source.form?.matches('#doctor-search, #hospital-search, #doctor-profile-form')
    ? Array.from(target.options, option => option.cloneNode(true))
    : null;
  source.addEventListener('change', async () => {
    const value = source.value;
    if (!value && directoryOptions) {
      target.replaceChildren(...directoryOptions);
      target.value = '';
      target.dispatchEvent(new Event('change'));
      return;
    }
    const location = child === 'chamber_city' ? 'upazila' : child;
    target.replaceChildren(new Option(document.documentElement.lang === 'bn' ? (location === 'district' ? 'জেলা বেছে নিন' : 'উপজেলা / থানা বেছে নিন') : 'Select ' + location, ''));
    target.dispatchEvent(new Event('change'));
    if (!value) return;
    const response = await fetch('/locations/options/?' + (parent === 'chamber_district' ? 'district' : parent) + '=' + encodeURIComponent(value));
    if (!response.ok || source.value !== value) return;
    for (const item of await response.json()) {
      const label = directoryOptions && document.documentElement.lang !== 'bn' ? item.name : item.name_bn || item.name;
      const option = new Option(label, item.id);
      option.dataset.search = [item.name, item.name_bn].filter(Boolean).join(' ');
      target.add(option);
    }
  });
}

// Enhance the server-validated date/time control with the chamber's free slots.
for (const field of document.querySelectorAll('input[name="start"][type="datetime-local"]')) {
  const chamber = field.form.querySelector('select[name="chamber"]');
  if (!chamber) continue;
  const day = document.createElement('input');
  day.type = 'date';
  day.value = field.value.split('T')[0];
  const bn = document.documentElement.lang === 'bn';
  day.setAttribute('aria-label', bn ? 'অ্যাপয়েন্টমেন্টের তারিখ' : 'Appointment date in Bangladesh');
  const times = document.createElement('select');
  times.setAttribute('aria-label', bn ? 'উপলভ্য অ্যাপয়েন্টমেন্টের সময়' : 'Available appointment time');
  const feedback = document.createElement('p');
  feedback.setAttribute('role', 'status');
  field.after(day, times, feedback);
  field.type = 'hidden';
  day.required = times.required = true;
  let sequence = 0;
  async function refreshTimes() {
    const current = ++sequence;
    const saved = field.value;
    field.value = '';
    times.replaceChildren(new Option(bn ? 'সময় বেছে নিন' : 'Select time', ''));
    feedback.textContent = bn ? 'উপলভ্য সময় দেখতে চেম্বার ও তারিখ বেছে নিন।' : 'Choose a chamber and date to see available times.';
    if (!chamber.value || !day.value) return;
    try {
      const response = await fetch('/chambers/' + chamber.value + '/slots/?date=' + day.value);
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (sequence !== current) return;
      for (const slot of data.slots) times.add(new Option(slot, slot));
      if (saved && saved.startsWith(day.value + 'T') && data.slots.includes(saved.slice(11,16))) {
        times.value = saved.slice(11,16);
        field.value = saved;
      }
      feedback.textContent = data.slots.length ? (bn ? 'সময় বাংলাদেশের স্থানীয় সময় অনুযায়ী।' : 'Times shown in Bangladesh local time.') : (bn ? 'এই তারিখে কোনো সময় উপলভ্য নেই।' : 'No available times on this date.');
    } catch {
      if (sequence !== current) return;
      field.type = 'datetime-local';
      day.remove(); times.remove();
      feedback.textContent = bn ? 'তারিখ ও সময় লিখুন। জমা দিলে সময়ের প্রাপ্যতা যাচাই হবে।' : 'Enter a date and time. Availability will be checked when you submit.';
    }
  }
  chamber.addEventListener('change', refreshTimes);
  day.addEventListener('change', refreshTimes);
  times.addEventListener('change', () => { field.value = times.value ? day.value + 'T' + times.value : ''; });
  refreshTimes();
}

const accountToggle = document.querySelector('input[name=create_account]');
if (accountToggle) {
  const details = document.querySelector('#account-fields');
  function showAccountFields() {
    if (!details) return;
    details.hidden = details.disabled = !accountToggle.checked;
  }
  accountToggle.addEventListener('change', showAccountFields);
  showAccountFields();
}

const columns = document.querySelector('#column-count');
if (columns) {
  columns.addEventListener('change', () => {
    const cards = document.querySelector('#cards');
    if (cards) cards.style.setProperty('--columns', columns.value);
  });
}

// Live autocomplete for symptom & doctor search inputs
for (const input of document.querySelectorAll('.hero-search input[name="q"], .directory-query')) {
  const listId = 'bd-suggest-' + Math.random().toString(36).slice(2, 8);
  const datalist = document.createElement('datalist');
  datalist.id = listId;
  input.setAttribute('list', listId);
  input.after(datalist);
  let timer = null;
  input.addEventListener('input', () => {
    const q = input.value.trim();
    clearTimeout(timer);
    if (q.length < 2) {
      datalist.replaceChildren();
      return;
    }
    timer = setTimeout(async () => {
      try {
        const res = await fetch('/api/v1/search/suggest/?q=' + encodeURIComponent(q));
        if (!res.ok) return;
        const data = await res.json();
        const opts = [];
        for (const item of (data.suggestions || [])) {
          const opt = document.createElement('option');
          opt.value = item.label;
          opts.push(opt);
        }
        if (input.value.trim() === q) datalist.replaceChildren(...opts);
      } catch {}
    }, 180);
  });
}

function fallbackPortrait(image) {
  if (!image.matches?.('img[data-portrait]')) return;
  image.hidden = true;
  if (image.nextElementSibling) image.nextElementSibling.hidden = false;
}
document.addEventListener('error', e => fallbackPortrait(e.target), true);
document.querySelectorAll('img[data-portrait]').forEach(image => {
  if (image.complete && !image.naturalWidth) fallbackPortrait(image);
});

// Keep named submitters in the POST payload, including multi-action admin forms.
(() => {
  const pending = new Map();
  window.addEventListener('submit', event => {
    const form = event.target;
    const button = event.submitter;
    if (event.defaultPrevented || form.method !== 'post' || form.target || button?.formTarget) return;
    if (pending.has(form)) {
      event.preventDefault();
      return;
    }
    if (!button?.matches('.btn, .button') || button.hasAttribute('aria-busy')) return;
    button.setAttribute('aria-busy', 'true');
    const release = () => {
      clearTimeout(timer);
      button.removeAttribute('aria-busy');
      pending.delete(form);
    };
    // Allow retries after interrupted navigation or a file download.
    const timer = setTimeout(release, 15000);
    pending.set(form, release);
    queueMicrotask(() => { if (event.defaultPrevented) release(); });
  });
  window.addEventListener('pageshow', () => pending.forEach(release => release()));
})();

// A local preview never replaces the approved public portrait.
(() => {
  const input = document.querySelector('input[type=file][name=new_photo], input[type=file][name=portrait]');
  if (!input) return;
  const form = input.form;
  const preview = form.querySelector('[data-photo-preview]') || document.createElement('img');
  if (!preview.isConnected) {
    preview.hidden = true;
    preview.alt = document.documentElement.lang === 'bn' ? 'নতুন ছবি' : 'New photo';
    preview.width = preview.height = 96;
    input.after(preview);
  }
  preview.style.objectFit = 'cover';
  let url;
  input.addEventListener('change', () => {
    if (url) URL.revokeObjectURL(url);
    preview.hidden = true;
    const file = input.files[0];
    if (!file || file.size > 3000000 || !['image/jpeg','image/png','image/webp'].includes(file.type)) return;
    url = URL.createObjectURL(file);
    preview.onload = () => { preview.hidden = false; };
    preview.src = url;
  });
  if (!form.hasAttribute('data-doctor-edit')) return;
  const warn = event => { event.preventDefault(); event.returnValue = true; };
  form.addEventListener('input', () => window.addEventListener('beforeunload', warn));
  form.addEventListener('submit', () => window.removeEventListener('beforeunload', warn));
})();
