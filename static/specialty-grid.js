document.querySelectorAll(".specialty-discovery").forEach((section) => {
  const search = section.querySelector(".specialty-search");
  if (!search) return;

  const input = search.querySelector("input");
  const empty = section.querySelector("[data-specialty-empty]");
  const normalize = (text) => text.normalize("NFC").toLowerCase().trim();
  const cards = Array.from(section.querySelectorAll("[data-search]"), (card) => ({
    card,
    name: normalize(card.dataset.search).replaceAll("-", " "),
  }));
  search.hidden = false;
  input.addEventListener("input", () => {
    const words = normalize(input.value).split(/\s+/);
    for (const { card, name } of cards) {
      card.hidden = !words.every((word) => name.includes(word));
    }
    empty.hidden = cards.some(({ card }) => !card.hidden);
  });
});
