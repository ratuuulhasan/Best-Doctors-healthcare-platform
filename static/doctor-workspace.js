(() => {
  const account = document.querySelector('.dw-account');
  if (account) {
    document.addEventListener('click', e => {
      if (!account.contains(e.target) || e.target.closest('a')) account.open = false;
    });
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape' && account.open) {
        account.open = false;
        account.querySelector('summary').focus();
      }
    });
    account.addEventListener('focusout', e => {
      if (e.relatedTarget && !account.contains(e.relatedTarget)) account.open = false;
    });
  }
  const sidebar = document.querySelector('.dw-sidebar');
  if (sidebar) {
    const compact = matchMedia('(max-width:1100px)');
    const resize = () => { sidebar.open = !compact.matches; };
    resize();
    compact.addEventListener('change', resize);
    const highlight = () => {
      for (const link of document.querySelectorAll('.dw-links a')) {
        const here = new URL(location.href);
        if (here.hash === '#visits' && here.searchParams.get('show') !== 'online') here.search = '';
        if (link.href === here.href) link.setAttribute('aria-current','page');
        else link.removeAttribute('aria-current');
      }
    };
    highlight();
    window.addEventListener('hashchange', highlight);
  }
})();
