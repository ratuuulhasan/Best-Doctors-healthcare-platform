(() => {
  const endpoint = document.currentScript.dataset.updates;
  const pending = () => [...document.querySelectorAll('[data-unpaid-booking]')];
  let busy = false;
  async function refresh() {
    if (busy || document.hidden) return;
    const nodes = pending();
    if (!nodes.length) {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', refresh);
      return;
    }
    busy = true;
    try {
      const ids = [...new Set(nodes.map(node => node.dataset.unpaidBooking))];
      for (let i = 0; i < ids.length; i += 50) {
        const query = new URLSearchParams();
        ids.slice(i, i + 50).forEach(id => query.append('id', id));
        const response = await fetch(endpoint + '?' + query, {mode: 'same-origin', cache: 'no-store'});
        if (!response.ok || response.redirected) return;
        const updates = await response.json();
        for (const node of nodes) {
          const html = updates[node.dataset.unpaidBooking];
          if (html) {
            node.innerHTML = html;
            delete node.dataset.unpaidBooking;
          }
        }
      }
    } catch {
      // Keep the last server-rendered status and try again on the next tick.
    } finally {
      busy = false;
    }
  }
  if (!pending().length) return;
  const timer = setInterval(refresh, 30000);
  document.addEventListener('visibilitychange', refresh);
})();
