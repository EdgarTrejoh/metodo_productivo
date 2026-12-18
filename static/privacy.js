(() => {
  const index = document.querySelector('.privacy-main .legal-index');
  const mobile = matchMedia('(max-width: 850px)');
  const adapt = () => { index.open = !mobile.matches; };
  adapt();
  mobile.addEventListener('change', adapt);

  // Mantener el retorno a la página de origen después de recorrer el índice.
  index.addEventListener('click', (event) => {
    const link = event.target.closest('a[href^="#"]');
    if (!link || event.defaultPrevented || event.button !== 0 ||
        event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const heading = document.getElementById(link.hash.slice(1));
    if (!heading) return;
    event.preventDefault();
    history.replaceState(history.state, '', link.hash);
    heading.focus({ preventScroll: true });
    heading.scrollIntoView();
  });

  const region = document.querySelector('.privacy-table-scroll');
  const hint = document.querySelector('.privacy-table-hint');
  function measure() {
    const scrollable = region.scrollWidth > region.clientWidth + 1;
    hint.hidden = !scrollable;
    if (scrollable) region.tabIndex = 0;
    else region.removeAttribute('tabindex');
  }
  measure();
  if ('ResizeObserver' in window) new ResizeObserver(measure).observe(region);
  else window.addEventListener('resize', measure);
})();
