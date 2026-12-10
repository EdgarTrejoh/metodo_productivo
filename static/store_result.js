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
  const deadline = performance.now() + 60000;
  let stopped = false;
  let nextTimer = null;
  let inFlight = null;

  function stop(terminal) {
    if (stopped) return;
    stopped = true;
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
      title.textContent = status.title;
      message.textContent = status.message;
      restart.hidden = !status.can_restart;
      payment.hidden = !status.paid_at_display;
      paymentLabel.textContent = status.payment_date_label;
      paymentDate.textContent = status.paid_at_display;
      entitlement.hidden = !status.entitlement_granted;
      access.hidden = !status.entitlement_granted;
      update.textContent = '';
      if (status.terminal) {
        stop(true);
        return;
      }
    } catch (_) {
      if (stopped) return;
      update.textContent = 'No se pudo actualizar el estado en este momento. Puedes consultarlo de nuevo.';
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
