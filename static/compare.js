(() => {
  const buttons = [...document.querySelectorAll("[data-compare-id]")];
  const tray = document.querySelector("[data-compare-tray]");
  if (!tray) return;
  const key = "best-doctors-compare-v1";
  const bn = document.documentElement.lang === "bn";
  let selection;
  try {
    const stored = JSON.parse(sessionStorage.getItem(key) || "[]");
    selection = Array.isArray(stored) ? stored.filter(item => item && /^\d+$/.test(item.id) && typeof item.name === "string").slice(0, 3) : [];
  } catch {selection = [];}
  const list = tray.querySelector("ul");
  function update() {
    buttons.forEach(button => {
      const chosen = selection.some(item => item.id === button.dataset.compareId);
      button.hidden = false;
      button.disabled = !chosen && selection.length >= 3;
      button.setAttribute("aria-pressed", String(chosen));
      button.querySelector("span").textContent = chosen ? (bn ? "তুলনায় যুক্ত" : "Selected") : (bn ? "তুলনা করুন" : "Compare");
    });
    tray.hidden = !selection.length;
    list.replaceChildren();
    const params = new URLSearchParams();
    selection.forEach(item => {
      params.append("id", item.id);
      const li = document.createElement("li");
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = item.name + " ×";
      remove.setAttribute("aria-label", (bn ? "বাদ দিন " : "Remove ") + item.name);
      remove.onclick = () => change(selection.filter(other => other.id !== item.id));
      li.append(remove);
      list.append(li);
    });
    tray.querySelector("a").search = params.toString();
  }
  function change(items) {
    selection = items;
    try {sessionStorage.setItem(key, JSON.stringify(items));} catch {}
    update();
  }
  buttons.forEach(button => button.addEventListener("click", () => {
    const id = button.dataset.compareId;
    if (selection.some(item => item.id === id)) change(selection.filter(item => item.id !== id));
    else if (selection.length < 3) change([...selection, {id, name:button.dataset.compareName}]);
  }));
  tray.querySelector("[data-clear]").onclick = () => change([]);
  update();
})();
