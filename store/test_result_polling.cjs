const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'store_result.js'), 'utf8');

function page(fetch, terminal = false) {
  let now = 0;
  let timerId = 0;
  const timers = new Map();
  const nodes = new Map();
  for (const id of ['store-result-state', 'store-result-state-title',
                    'store-result-message', 'store-result-update',
                    'store-result-restart', 'store-result-payment',
                    'store-result-payment-label', 'store-result-payment-date',
                    'store-result-entitlement', 'store-result-access', 'refresh',
                    'copy', 'consult', 'support', 'back-primary', 'back-text',
                    'recover-access', 'recover-purchase', 'ref-hint', 'restart-note', 'restart']) {
    nodes.set(id, {textContent: '', hidden: ['copy', 'refresh'].includes(id),
      parentNode: {insertBefore() {}}, addEventListener() {}, dataset: {}});
    if (id === 'store-result-state') {
      nodes.get(id).dataset = {statusUrl: '/status/?pedido=selected', terminal: String(terminal),
        state: terminal ? 'confirmed' : 'pending'};
    }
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
    return {ok: true, json: async () => ({...projection('confirmed'), title: 'Confirmada', message: 'Acceso concedido',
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
    state: 'observed', title: 'Pago observado', message: 'Entrega retenida',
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
      state: 'confirmed', title: 'Compra confirmada', message: 'Derecho concedido',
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
  resolveFirst({ok: true, json: async () => ({...projection('pending'), title: 'Pendiente', message: 'En espera',
    can_restart: false, terminal: false})});
  for (let i = 0; i < 6; i++) await Promise.resolve();
  await browser.advance(3000);
  assert.equal(requests, 2);
  assert.match(browser.nodes.get('store-result-update').textContent,
               /No se pudo actualizar/);
  assert.doesNotMatch(browser.nodes.get('store-result-update').textContent, /pago falló/);
});

function projection(state, overrides = {}) {
  return {
    state, title: state, message: 'Servidor: ' + state,
    terminal: true, can_restart: false, payment_date_label: 'Fecha de pago',
    paid_at_display: '', entitlement_granted: false, ...overrides,
  };
}

test('keeps the selected order during a failure, observation and confirmation', async () => {
  const calls = [];
  const answers = [
    null,
    projection('observed', {terminal: false, payment_date_label: 'Fecha de pago observado',
      paid_at_display: '15/12/2026 10:30'}),
    projection('confirmed', {entitlement_granted: true, paid_at_display: '15/12/2026 10:32'}),
  ];
  const browser = page(async (url, options) => {
    calls.push([url, options.credentials, options.cache]);
    const value = answers.shift();
    return {ok: !!value, json: async () => value};
  });
  const get = id => browser.nodes.get(id);
  await browser.advance(2999);
  assert.equal(calls.length, 0);
  await browser.advance(1);
  assert.equal(get('store-result-state').dataset.state, 'pending');
  assert.match(get('store-result-update').textContent, /No se pudo/);
  assert.equal(get('refresh').hidden, false);
  await browser.advance(3000);
  assert.equal(get('store-result-state').dataset.state, 'observed');
  assert.equal(get('store-result-update').textContent, '');
  assert.equal(get('store-result-payment-label').textContent, 'Fecha de pago observado');
  assert.equal(get('store-result-access').hidden, true);
  await browser.advance(3000);
  assert.equal(get('store-result-payment-label').textContent, 'Fecha de pago');
  assert.equal(get('store-result-payment-date').textContent, '15/12/2026 10:32');
  assert.equal(get('store-result-access').hidden, false);
  assert.equal(get('recover-access').hidden, false);
  assert.equal(get('recover-purchase').hidden, true);
  assert.equal(get('refresh').hidden, true);
  assert.equal(browser.timers.size, 0);
  assert.deepEqual(calls, Array(3).fill(['/status/?pedido=selected', 'same-origin', 'no-store']));
});

for (const [state, canRestart, primary] of [
  ['issue', false, 'support'], ['closed', false, 'back-primary'],
  ['closed', true, 'restart'], ['confirmed', false, 'recover-access'],
]) {
  test('renders ' + state + ' with primary action ' + primary, async () => {
    const payload = projection(state, {can_restart: canRestart});
    const {advance, nodes, timers} = page(async () => ({ok: true, json: async () => payload}));
    await advance(3000);
    assert.equal(nodes.get('store-result-state').dataset.state, state);
    assert.equal(nodes.get('store-result-message').textContent, payload.message);
    assert.equal(nodes.get('store-result-restart').hidden, !canRestart);
    assert.equal(nodes.get('store-result-access').hidden, true);
    assert.equal(nodes.get('ref-hint').hidden, state !== 'issue');
    assert.equal(nodes.get(primary).hidden, false);
    assert.equal(nodes.get('back-text').hidden, primary === 'back-primary');
    assert.match(nodes.get('consult').className, /secondary/);
    if (canRestart) assert.match(nodes.get('restart').className, /primary/);
    assert.equal(nodes.get('refresh').hidden, true);
    assert.equal(timers.size, 0);
  });
}

test('terminal first render supports copying without polling', async () => {
  const browser = page(() => assert.fail('unexpected request'), true);
  assert.equal(browser.nodes.get('copy').hidden, false);
  assert.equal(browser.nodes.get('refresh').hidden, true);
  assert.equal(browser.timers.size, 0);
});

test('ignores a late response and preserves the last known message on timeout', async () => {
  let finish;
  const {advance, nodes} = page(() => new Promise(resolve => { finish = resolve; }));
  await advance(60000);
  finish({ok: true, json: async () => projection('closed')});
  await advance(3000);
  assert.equal(nodes.get('store-result-state').dataset.state, 'pending');
  assert.equal(nodes.get('refresh').hidden, true);
  assert.match(nodes.get('store-result-update').textContent, /Terminó la actualización/);
});
