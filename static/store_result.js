(() => {
  const panel = document.getElementById('store-result-state');
  if (!panel) return;
  const title = document.getElementById('store-result-state-title');
  const message = document.getElementById('store-result-message');
  const update = document.getElementById('store-result-update');
  const restart = document.getElementById('store-result-restart');
  const payment = document.getElementById('store-result-payment');
  const paymentLabel = document.getElementById('store-result-payment-label');
  const paymentDate = document.getElementById('store-result-payment-date');
  const entitlement = document.getElementById('store-result-entitlement');
  const access = document.getElementById('store-result-access');
  const byId = id => document.getElementById(id);
  const copy = byId('copy');
  copy.hidden = false;
  copy.addEventListener('click', async () => {
    const reference = byId('reference');
    const feedback = byId('copy-status');
    try {
      await navigator.clipboard.writeText(reference.textContent);
      feedback.textContent = 'Copiada';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(reference);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      feedback.textContent = 'Referencia seleccionada. Cópiala manualmente.';
    }
  });

  // La proyección del servidor decide los permisos. El estado solo ordena las acciones.
  const consult = byId('consult');
  const indicator = byId('refresh');
  function arrangeRestart() {
    if (panel.dataset.state === 'confirmed' && !restart.hidden) {
      restart.parentNode.insertBefore(restart, byId('back-text'));
    }
  }
  arrangeRestart();
  if (panel.dataset.terminal === 'true') return;
  indicator.hidden = false;

  function present(status) {
    const {state, terminal, can_restart, entitlement_granted} = status;
    if (!['pending', 'observed', 'confirmed', 'issue', 'closed'].includes(state) ||
        ![terminal, can_restart, entitlement_granted].every(value => typeof value === 'boolean') ||
        ![status.title, status.message, status.payment_date_label, status.paid_at_display]
          .every(value => typeof value === 'string')) {
      throw new Error('Invalid status payload');
    }

    panel.dataset.state = state;
    panel.dataset.terminal = String(terminal);
    if (title.textContent !== status.title) title.textContent = status.title;
    if (message.textContent !== status.message) message.textContent = status.message;
    payment.hidden = !status.paid_at_display;
    paymentLabel.textContent = status.payment_date_label;
    paymentDate.textContent = status.paid_at_display;
    entitlement.hidden = !entitlement_granted;
    access.hidden = !entitlement_granted;

    const closed = state === 'closed';
    const backPrimary = closed && !can_restart;
    byId('back-primary').hidden = !backPrimary;
    byId('back-text').hidden = backPrimary;
    byId('support').hidden = byId('ref-hint').hidden = state !== 'issue';
    byId('recover-access').hidden = state !== 'confirmed';
    byId('recover-purchase').hidden = state === 'confirmed';
    consult.className = 'tool-action tool-action-' +
      (state === 'pending' || state === 'observed' ? 'primary' : 'secondary');
    restart.hidden = !can_restart;
    byId('restart-note').hidden = closed;
    byId('restart').className = 'tool-action tool-action-' + (closed ? 'primary' : 'secondary');
    arrangeRestart();
    update.textContent = '';
  }

  const deadline = performance.now() + 60000;
  let stopped = false;
  let nextTimer = null;
  let inFlight = null;

  function stop(terminal) {
    if (stopped) return;
    stopped = true;
    indicator.hidden = true;
    window.clearTimeout(nextTimer);
    window.clearTimeout(deadlineTimer);
    if (inFlight) inFlight.abort();
    if (!terminal) {
      update.textContent = 'Terminó la actualización automática. Puedes consultar el estado de nuevo.';
    }
  }

  const deadlineTimer = window.setTimeout(() => stop(false), 60000);

  async function refresh() {
    if (stopped) return;
    if (performance.now() >= deadline) {
      stop(false);
      return;
    }
    const controller = new AbortController();
    inFlight = controller;
    try {
      const response = await fetch(panel.dataset.statusUrl, {
        credentials: 'same-origin', cache: 'no-store',
        headers: {'Accept': 'application/json'}, signal: controller.signal
      });
      if (stopped || performance.now() >= deadline) {
        stop(false);
        return;
      }
      if (!response.ok) throw new Error('temporary');
      const status = await response.json();
      if (stopped || performance.now() >= deadline) {
        stop(false);
        return;
      }
      present(status);
      if (status.terminal) {
        stop(true);
        return;
      }
    } catch (_) {
      if (stopped) return;
      update.textContent = 'No se pudo actualizar el estado en este momento. La actualización automática seguirá intentando. Puedes consultar de nuevo.';
    } finally {
      if (inFlight === controller) inFlight = null;
    }
    if (stopped) return;
    const remaining = deadline - performance.now();
    if (remaining <= 0) stop(false);
    else nextTimer = window.setTimeout(refresh, Math.min(3000, remaining));
  }

  nextTimer = window.setTimeout(refresh, 3000);
})();
