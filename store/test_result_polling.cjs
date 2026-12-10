const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'store_result.js'), 'utf8');

function page(fetch) {
  let now = 0;
  let timerId = 0;
  const timers = new Map();
  const nodes = new Map();
  for (const id of ['store-result-state', 'store-result-state-title',
                    'store-result-message', 'store-result-update',
                    'store-result-restart', 'store-result-payment',
                    'store-result-payment-label', 'store-result-payment-date',
                    'store-result-entitlement', 'store-result-access']) {
    nodes.set(id, {textContent: '', hidden: false, dataset: {statusUrl: '/status/'}});
  }
  const window = {
    setTimeout(callback, delay) {
      const id = ++timerId;
      timers.set(id, {at: now + delay, callback});
      return id;
    },
    clearTimeout(id) { timers.delete(id); },
  };
  vm.runInNewContext(source, {
    document: {getElementById: id => nodes.get(id)}, window,
    performance: {now: () => now}, fetch, AbortController,
  });
  async function advance(milliseconds) {
    const target = now + milliseconds;
    while (true) {
      const next = [...timers].sort((a, b) => a[1].at - b[1].at)[0];
      if (!next || next[1].at > target) break;
      now = next[1].at;
      timers.delete(next[0]);
      next[1].callback();
      for (let i = 0; i < 6; i++) await Promise.resolve();
    }
    now = target;
    for (let i = 0; i < 6; i++) await Promise.resolve();
  }
  return {advance, nodes, timers};
}

test('cancels a pending fetch at 60 seconds from page initialization', async () => {
  let requests = 0;
  let aborted = 0;
  const browser = page((_, options) => {
    requests += 1;
    return new Promise((_, reject) => options.signal.addEventListener('abort', () => {
      aborted += 1;
      reject(new Error('aborted'));
    }));
  });
  await browser.advance(3000);
  assert.equal(requests, 1);
  await browser.advance(57000);
  assert.equal(aborted, 1);
  assert.match(browser.nodes.get('store-result-update').textContent,
               /Terminó la actualización automática/);
  await browser.advance(10000);
  assert.equal(requests, 1);
});

test('stops after a terminal result without starting another fetch', async () => {
  let requests = 0;
  const browser = page(async () => {
    requests += 1;
    return {ok: true, json: async () => ({title: 'Confirmada', message: 'Acceso concedido',
      can_restart: true, terminal: true})};
  });
  await browser.advance(3000);
  assert.equal(browser.nodes.get('store-result-state-title').textContent, 'Confirmada');
  assert.equal(browser.nodes.get('store-result-restart').hidden, false);
  await browser.advance(90000);
  assert.equal(requests, 1);
});

test('shows the observed payment date without claiming a granted right', async () => {
  const browser = page(async () => ({ok: true, json: async () => ({
    title: 'Pago observado', message: 'Entrega retenida',
    can_restart: false, terminal: false, paid_at_display: '10/12/2026 14:09',
    payment_date_label: 'Fecha de pago observado', entitlement_granted: false,
  })}));
  await browser.advance(3000);
  assert.equal(browser.nodes.get('store-result-payment').hidden, false);
  assert.equal(browser.nodes.get('store-result-payment-label').textContent,
               'Fecha de pago observado');
  assert.equal(browser.nodes.get('store-result-entitlement').hidden, true);
  assert.equal(browser.nodes.get('store-result-access').hidden, true);
});

test('shows the granted right after polling confirms and stops querying', async () => {
  let requests = 0;
  const browser = page(async () => {
    requests += 1;
    return {ok: true, json: async () => ({
      title: 'Compra confirmada', message: 'Derecho concedido',
      can_restart: false, terminal: true, paid_at_display: '10/12/2026 14:09',
      payment_date_label: 'Fecha de pago', entitlement_granted: true,
    })};
  });
  await browser.advance(3000);
  assert.equal(browser.nodes.get('store-result-payment-date').textContent,
               '10/12/2026 14:09');
  assert.equal(browser.nodes.get('store-result-entitlement').hidden, false);
  assert.equal(browser.nodes.get('store-result-access').hidden, false);
  await browser.advance(90000);
  assert.equal(requests, 1);
});

test('keeps requests sequential and reports temporary errors without payment claims', async () => {
  let requests = 0;
  let resolveFirst;
  const browser = page(() => {
    requests += 1;
    if (requests === 1) return new Promise(resolve => { resolveFirst = resolve; });
    return Promise.resolve({ok: false});
  });
  await browser.advance(3000);
  await browser.advance(20000);
  assert.equal(requests, 1);
  resolveFirst({ok: true, json: async () => ({title: 'Pendiente', message: 'En espera',
    can_restart: false, terminal: false})});
  for (let i = 0; i < 6; i++) await Promise.resolve();
  await browser.advance(3000);
  assert.equal(requests, 2);
  assert.match(browser.nodes.get('store-result-update').textContent,
               /No se pudo actualizar/);
  assert.doesNotMatch(browser.nodes.get('store-result-update').textContent, /pago falló/);
});
