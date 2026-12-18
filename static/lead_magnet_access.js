// La autorización y la cuota corresponden exclusivamente al servidor.
const confirmForm = document.getElementById('confirm-form');
if (confirmForm) {
  const button = confirmForm.querySelector('button[type="submit"]');
  confirmForm.addEventListener('submit', (event) => {
    if (button.disabled) {
      event.preventDefault();
      return;
    }
    button.disabled = true;
    confirmForm.querySelector('.dl-status').textContent =
      'Solicitud iniciada. Vuelve a abrir el enlace para consultar tus accesos restantes.';
  });
}
