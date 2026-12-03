(() => {
  const panel = document.querySelector('#calendar');
  if (!panel) return;
  const form = panel.closest('form');
  const field = form.elements.start, chamber = form.elements.chamber;
  const bn = document.documentElement.lang === 'bn';
  const label = (bangla, english) => bn ? bangla : english;
  const locale = bn ? 'bn-BD' : 'en-GB';
  const fmt = (date, options) => new Intl.DateTimeFormat(locale, {...options, timeZone:'UTC'}).format(date);
  const today = new Intl.DateTimeFormat('sv-SE', {timeZone:'Asia/Dhaka'}).format(new Date());
  let week = field.value.split('T')[0] || today;
  let sequence = 0;
  const dateOf = s => new Date(s + 'T00:00:00Z');
  const shift = n => new Date(dateOf(week).getTime() + n*86400000).toISOString().slice(0,10);
  function button(title, action) {
    const b = document.createElement('button');
    b.type = 'button'; b.textContent = title; b.onclick = action;
    return b;
  }
  async function refresh() {
    const index = ++sequence;
    const saved = field.value;
    field.value = ''; panel.replaceChildren();
    field.type = 'datetime-local';
    if (!chamber.value) return;
    try {
      const response = await fetch('/chambers/' + chamber.value + '/calendar/?date=' + week);
      if (!response.ok) throw Error();
      const data = await response.json();
      if (index !== sequence) return;
      field.type = 'hidden';
      const nav = document.createElement('div'), dates = document.createElement('div'), times = document.createElement('div');
      const prev = button(label('আগের সপ্তাহ','Previous week'), () => {week=shift(-7); if(week<today) week=today; refresh();});
      const next = button(label('পরের সপ্তাহ','Next week'), () => {week=shift(7); refresh();});
      prev.disabled = week <= today;
      next.disabled = dateOf(shift(7)) - dateOf(today) > 365*86400000;
      nav.className = 'cal-nav'; dates.className = 'cal-dates';
      nav.append(prev,next); panel.append(nav,dates,times);
      function select(day) {
        field.value=''; times.replaceChildren();
        for (const b of dates.children) b.setAttribute('aria-pressed', b.dataset.date === day.date);
        const heading = document.createElement('h3');
        heading.textContent=fmt(dateOf(day.date),{weekday:'long',day:'numeric',month:'long'});
        times.append(heading);
        if (data.fee !== null) {
          const fee = document.createElement('p'); fee.textContent = label('পরামর্শ ফি','Consultation fee') + ' · ৳' + data.fee.toLocaleString(locale); times.append(fee);
        }
        const periods = [label('সকাল','Morning'),label('দুপুর','Afternoon'),label('সন্ধ্যা','Evening')];
        periods.forEach((title, i) => {
          const list = day.slots.filter(s => {const h=Number(s.time.slice(0,2)); return (h<12?0:h<17?1:2)===i;});
          if (!list.length) return;
          const group=document.createElement('div'), caption=document.createElement('h4');
          group.className='cal-slots'; caption.textContent=title; times.append(caption,group);
          list.forEach((s,j) => {
            const stamp=day.date+'T'+s.time;
            const b=button(fmt(new Date(stamp+'Z'),{hour:'numeric',minute:'2-digit',hour12:true}),() => {
              field.value=stamp;
              times.querySelectorAll('[aria-pressed]').forEach(x=>x.setAttribute('aria-pressed',x===b));
            });
            b.disabled=!s.available; b.hidden=j>=12 && saved!==stamp;
            b.setAttribute('aria-pressed',false); group.append(b);
            if(saved===stamp && s.available) b.click();
          });
          if(list.length>12) {
            const more=button(label('আরও সময় দেখুন','Show more times'),()=>{for(const b of group.children)b.hidden=false;more.remove();});
            times.append(more);
          }
        });
        if(!day.slots.some(s=>s.available)) times.append(label('এই দিনে খালি সময় নেই।','No available times on this date.'));
      }
      for(const day of data.days) {
        const count=day.slots.filter(s=>s.available).length;
        const b=button(fmt(dateOf(day.date),{weekday:'short',day:'numeric',month:'short'})+' · '+count.toLocaleString(locale)+label('টি স্লট',' slots'),()=>select(day));
        b.dataset.date=day.date; dates.append(b);
      }
      select(data.days.find(d=>saved.startsWith(d.date)) || data.days.find(d=>d.slots.some(s=>s.available)) || data.days[0]);
    } catch {
      if(index===sequence) panel.textContent=label('তারিখ ও সময় লিখুন। অনুরোধ পাঠানোর সময় খালি সময় যাচাই করা হবে।','Enter a date and time. Availability is checked on submission.');
    }
  }
  chamber.addEventListener('change',()=>{field.value='';refresh();});
  form.addEventListener('submit',e=>{if(!field.value){e.preventDefault();panel.prepend(label('একটি সময় বেছে নিন। ','Please select a time. '));}});
  refresh();
})();
