// Limpiar el estado accesible del error anterior sin intervenir el envío.
document.querySelector('.question-card .choices').addEventListener('change', (event) => {
  for (const option of event.currentTarget.querySelectorAll('[aria-invalid]')) {
    option.removeAttribute('aria-invalid');
    option.setAttribute('aria-describedby', 'hint');
  }
}, { once: true });
