// El cálculo pertenece a Django. Al editar, el resultado anterior deja de ser válido.
const resultPanel = document.getElementById('resultado');
document.querySelector('.pe-panel form').addEventListener('input', () => {
  resultPanel.hidden = true;
  document.getElementById('stale').hidden = false;
}, { once: true });
