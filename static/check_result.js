(() => {
  const form = document.getElementById('exit');
  const open = document.getElementById('exit-btn');
  const panel = document.getElementById('confirm');
  const cancel = document.getElementById('exit-no');
  const confirm = document.getElementById('exit-yes');

  function showConfirmation(visible) {
    panel.hidden = !visible;
    open.hidden = visible;
    (visible ? cancel : open).focus();
  }

  form.addEventListener('submit', event => {
    if (!panel.hidden && event.submitter === confirm) return;
    event.preventDefault();
    showConfirmation(true);
  });
  cancel.addEventListener('click', () => showConfirmation(false));
  form.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !panel.hidden) {
      event.preventDefault();
      showConfirmation(false);
    }
  });
})();
