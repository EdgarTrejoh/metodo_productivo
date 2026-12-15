(() => {
  'use strict';

  const copy = document.getElementById('copy');
  const reference = document.getElementById('reference');
  const feedback = document.getElementById('copy-status');
  copy.hidden = false;
  copy.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(reference.textContent);
      feedback.textContent = 'Referencia copiada.';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(reference);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      feedback.textContent = 'Copia manualmente la referencia seleccionada.';
    }
  });

  const form = document.getElementById('download-form');
  if (!form) return;

  const button = form.querySelector('button');
  const status = document.getElementById('download-status');
  let timer;
  function unlock() {
    clearTimeout(timer);
    button.disabled = false;
    status.textContent = '';
  }

  form.addEventListener('submit', event => {
    if (button.disabled) {
      event.preventDefault();
      return;
    }
    button.disabled = true;
    status.textContent = 'Espera unos segundos antes de volver a solicitar el archivo.';
    timer = setTimeout(unlock, 4000);
  });
  window.addEventListener('pageshow', unlock);
})();
