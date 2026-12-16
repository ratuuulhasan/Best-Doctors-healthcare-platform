(() => {
  const mobile = matchMedia("(max-width: 640px)");
  function layout() {
    document.querySelectorAll(".bd-foot details").forEach(group => {
      group.open = !mobile.matches;
    });
  }
  layout();
  mobile.addEventListener("change", layout);

  const bar = document.querySelector(".bd-notices");
  if (!bar) return;
  const controls = bar.querySelector(".bd-controls");
  const key = item => "bd.notice." + item.dataset.version;
  const items = Array.from(bar.querySelectorAll(".bd-notice")).filter(item => {
    try { item.hidden = !!sessionStorage.getItem(key(item)); } catch {}
    return !item.hidden;
  });
  let index = 0;
  function measure() {
    const item = items[index];
    if (!item) return;
    const text = item.querySelector(".bd-message");
    const toggle = item.querySelector("[data-expand]");
    const open = toggle.getAttribute("aria-expanded") === "true";
    text.classList.toggle("compact", !open);
    toggle.hidden = !open && text.scrollHeight <= text.clientHeight + 1;
    toggle.textContent = open ? toggle.dataset.less : toggle.dataset.more;
  }
  function show(i) {
    bar.hidden = !items.length;
    if (bar.hidden) return;
    index = (i + items.length) % items.length;
    items.forEach((item, n) => { item.hidden = n !== index; });
    controls.hidden = items.length < 2;
    controls.querySelector("span").textContent = (index + 1) + " / " + items.length;
    measure();
  }
  items.forEach(item => {
    const close = item.querySelector("[data-dismiss]");
    if (close) {
      close.hidden = false;
      close.onclick = () => {
        try { sessionStorage.setItem(key(item), "1"); } catch {}
        item.hidden = true;
        items.splice(index, 1);
        show(index);
        const target = items[index] || document.querySelector(".bd-brand a");
        target.tabIndex = -1;
        target.focus({preventScroll:true});
      };
    }
    const toggle = item.querySelector("[data-expand]");
    toggle.onclick = () => {
      toggle.setAttribute("aria-expanded", toggle.getAttribute("aria-expanded") !== "true");
      measure();
    };
  });
  controls.querySelector("[data-prev]").onclick = () => show(index - 1);
  controls.querySelector("[data-next]").onclick = () => show(index + 1);
  show(0);
  window.addEventListener("resize", measure);
  document.fonts.ready.then(measure);
})();
