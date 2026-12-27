/* `zones-list.js` over a stand-in page: three rows, one filter chip. `bun test harness/tests/js`. */
import { test, expect } from 'bun:test';
import { readFileSync } from 'node:fs';

const SRC = readFileSync(new URL('../../web/static/js/zones-list.js', import.meta.url), 'utf8');

function el(extra = {}) {
  const on = {};
  return { dataset: {}, style: {}, hidden: false, textContent: '',
    classList: { toggle() {} },
    addEventListener(k, f) { on[k] = f; }, fire(k, e = {}) { return on[k](e); }, ...extra };
}

function page() {
  const rows = ['keyed', 'open', 'open'].map(state => {
    const tr = el({ dataset: { state } });
    tr.box = el({ checked: false, closest: () => tr });
    return tr;
  });
  const chip = el({ dataset: { state: 'open' } });
  const ids = { shown: el(), pickall: el({ checked: false }), segrun: el() };
  const tbody = el();
  const document = {
    querySelectorAll(q) {
      if (q === 'tbody tr') return rows;
      if (q.includes('.chip')) return [chip];
      return rows.filter(r => !r.hidden).map(r => r.box);
    },
    querySelector: () => tbody,
    getElementById: id => ids[id] ?? null,
  };
  new Function('document', 'LIST', 'location', 'window', SRC)(document, { base: '' }, {}, el());
  return { rows, chip, ids };
}

test('select-all ticks only the rows the filter shows', () => {
  const { rows, chip, ids } = page();
  chip.fire('click');
  ids.pickall.checked = true;
  ids.pickall.fire('change');
  expect(rows.map(r => r.box.checked)).toEqual([false, true, true]);
});

test('a ticked row the filter hides is no longer counted for the segmenter', () => {
  const { rows, chip, ids } = page();
  ids.pickall.checked = true;
  ids.pickall.fire('change');
  expect(ids.segrun.textContent).toBe('segment 3 selected');
  chip.fire('click');
  expect(ids.segrun.textContent).toBe('segment 2 selected');
  expect(rows[0].box.checked).toBe(true);
});
