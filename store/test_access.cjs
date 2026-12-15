const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../static/store_access.js'), 'utf8');

function scenario({ exhausted = false, clipboard } = {}) {
  const events = {};
  const button = { disabled: false };
  const listen = (type, handler) => { events[type] = handler; };
  const elements = {
    reference: { textContent: 'MP-00000-00000-00000-00000-000001' },
    copy: { hidden: true, addEventListener: listen },
    'copy-status': {},
    'download-status': {},
    'download-form': exhausted ? null : { addEventListener: listen, querySelector: () => button },
  };
  const selection = {
    removeAllRanges() { this.range = null; },
    addRange(range) { this.range = range; },
  };
  const timers = new Map();
  vm.runInNewContext(source, {
    document: {
      getElementById(id) {
        assert.ok(Object.hasOwn(elements, id));
        return elements[id];
      },
      createRange: () => ({ selectNodeContents(node) { this.node = node; } }),
    },
    window: { addEventListener: listen, getSelection: () => selection },
    navigator: { clipboard },
    setTimeout(callback, delay) { timers.set(callback, delay); return callback; },
    clearTimeout(id) { timers.delete(id); },
  });
  return { elements, events, button, timers, selection };
}

test('POST nativo una vez, bloqueo temporal sin reintento y regreso desde caché', () => {
  const { events, button, timers, elements } = scenario();
  let prevented = 0;
  const submit = () => events.submit({ preventDefault() { prevented++; } });
  submit();
  assert.equal(prevented, 0);
  assert.ok(button.disabled);
  submit();
  assert.equal(prevented, 1);
  assert.equal(timers.size, 1);
  const [[unlock, delay]] = timers;
  assert.equal(delay, 4000);
  unlock();
  assert.equal(timers.size, 0);
  assert.equal(elements['download-status'].textContent, '');
  assert.equal(button.disabled, false);
  submit();
  assert.equal(prevented, 1);
  events.pageshow();
  assert.equal(button.disabled, false);
  assert.equal(timers.size, 0);
});

test('copia solo la referencia, incluso con cuota agotada', async () => {
  const values = [];
  const { elements, events } = scenario({ exhausted: true, clipboard: { writeText: s => values.push(s) } });
  assert.equal(events.submit, undefined);
  assert.equal(elements.copy.hidden, false);
  await events.click();
  assert.deepEqual(values, [elements.reference.textContent]);
});

test('selección manual si el portapapeles falta o deniega acceso', async () => {
  for (const clipboard of [undefined, { writeText: async () => { throw Error(); } }]) {
    const { elements, events, selection } = scenario({ clipboard });
    await events.click();
    assert.equal(selection.range.node, elements.reference);
    assert.match(elements['copy-status'].textContent, /manualmente/);
  }
});
