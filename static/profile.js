(() => {
  const header = document.querySelector("body > header");
  const links = [...document.querySelectorAll(".profile-links a")];
  const sections = links.map(link => document.querySelector(link.hash));
  function updateSection() {
    const offset = (header?.offsetHeight || 0) + document.querySelector(".profile-links").offsetHeight + 20;
    document.documentElement.style.setProperty("--profile-header-height", (header?.offsetHeight || 0) + "px");
    let active = 0;
    sections.forEach((section, index) => {
      if (section && section.getBoundingClientRect().top <= offset) active = index;
    });
    links.forEach((link, index) => {
      if (index === active) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    });
  }
  if (links.length) {
    let pending = false;
    const refresh = () => {
      if (pending) return;
      pending = true;
      requestAnimationFrame(() => {updateSection(); pending = false;});
    };
    updateSection();
    addEventListener("scroll", refresh, {passive:true});
    addEventListener("resize", refresh);
  }
  const filter = document.querySelector("[data-condition-filter]");
  if (filter) {
    filter.hidden = false;
    filter.querySelector("input").addEventListener("input", event => {
      const q = event.target.value.trim().toLocaleLowerCase();
      const entries = [...document.querySelectorAll("[data-condition]")];
      entries.forEach(item => {item.hidden = !item.dataset.condition.toLocaleLowerCase().includes(q);});
      document.querySelector("[data-condition-empty]").hidden = entries.some(item => !item.hidden);
    });
  }
  const save = document.querySelector("[data-save-profile]");
  if (save) {
    const key = "best-doctors-saved-" + save.dataset.saveProfile;
    const bn = document.documentElement.lang === "bn";
    const update = () => {
      const saved = localStorage.getItem(key) === "1";
      save.setAttribute("aria-pressed", String(saved));
      save.querySelector("span").textContent = saved ? (bn ? "সংরক্ষিত" : "Saved") : (bn ? "সংরক্ষণ করুন" : "Save doctor");
    };
    try {
      update();
      save.hidden = false;
      save.addEventListener("click", () => {
        try {
          if (localStorage.getItem(key)) localStorage.removeItem(key);
          else localStorage.setItem(key, "1");
          update();
        } catch {save.hidden = true;}
      });
    } catch {save.hidden = true;}
  }
  document.querySelectorAll("[data-book-chamber]").forEach(link => {
    link.addEventListener("click", () => {
      const select = document.querySelector("#booking select[name=chamber]");
      if (select) {select.value = link.dataset.bookChamber; select.dispatchEvent(new Event("change", {bubbles:true}));}
    });
  });
})();
