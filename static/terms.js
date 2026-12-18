// El índice queda abierto y navegable si no se ejecuta JavaScript.
(() => {
  const index = document.querySelector('.terms-main .legal-index');
  const mobile = matchMedia('(max-width: 850px)');
  const adapt = () => { index.open = !mobile.matches; };
  adapt();
  mobile.addEventListener('change', adapt);
})();
