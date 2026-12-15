// Mantener la caja completa a la vista, con el mismo margen arriba y abajo.
(() => {
  const box = document.getElementById('buybox');
  if (!box) return;

  const update = () => {
    const inset = parseFloat(getComputedStyle(box).getPropertyValue('--box-inset'));
    const fits = box.getBoundingClientRect().height + 2 * inset <= window.innerHeight;
    box.classList.toggle('sticky-fit', fits);
  };

  window.addEventListener('resize', update);
  if ('ResizeObserver' in window) {
    new ResizeObserver(update).observe(box, { box: 'border-box' });
  }
  update();
})();
