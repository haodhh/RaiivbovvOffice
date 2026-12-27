// SPDX-License-Identifier: AGPL-3.0-only
// Ô của tệp CSV: chỉ thành số hoặc ngày khi ghi ra lại đúng chuỗi cũ, còn lại giữ là chữ.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';

const window = {};
new Function('window', fs.readFileSync(new URL('../brand/files/sdkjs/cell/model/TextFile.js', import.meta.url), 'utf8'))(window);
const { CTextFile } = window.AscCommonExcel, VI = { decimal: ',', group: '.', dayFirst: true }, US = { decimal: '.', group: ',', dayFirst: false }, CZ = { decimal: ',', group: '\u00A0', dayFirst: true };
const file = (region, ...columns) => { const f = new CTextFile(region); columns.forEach((texts, i) => texts.forEach(t => f.look(i, t))); f.settle(); return f; };
const read = (f, text, column = 9) => { const r = f.read(column, text); return r.text !== undefined ? r.text : r.formula !== undefined ? `=${r.formula}` : r.bool !== undefined ? r.bool : r.format ? [r.number, r.format] : r.number; };
const day = (y, m, d) => Date.UTC(y, m - 1, d) / 86400000 + 25569;

test('mã hàng, mã vạch dài, mã giống số mũ và giống ngày giữ là chữ', () => {
  const f = file(VI);
  for (const t of ['0012', '00', '123456789012345678', '1E10', '2D3', '03/04', '1/2', '12-05', '+84901234567', '-0', '1,', ',5', '1.23', "'0012", '(5)', '$5', '12/2026', '#N/A', '32/13/2026', '29/02/2026', '1.2345', 'true', '  hai đầu  ', '', '-', '=1+1', "=cmd|' /C calc'!A0", '@x', '25:00', '5/1/26'])
    assert.equal(read(f, t), t);
});

test('số theo vùng Việt Nam', () => {
  const f = file(VI);
  assert.deepEqual(['1,5', '14,50', '35.000', '1.234.567,50', '-5', '0', '12%', '12,5%', '0,10', '1500000', '893123456789'].map(t => read(f, t)),
    [1.5, [14.5, '0.00'], [35000, '#,##0'], [1234567.5, '#,##0.00'], -5, 0, [0.12, '0%'], [0.125, '0.0%'], [0.1, '0.00'], 1500000, [893123456789, '0']]);
});

test('tệp tự cho biết nó viết số kiểu nào', () => {
  const f = file(VI, ['1.50', '35,000.25']);
  assert.deepEqual([f.decimal, f.group, read(f, '1.50'), read(f, '35,000.25'), read(f, '1,234')], ['.', ',', [1.5, '0.00'], [35000.25, '#,##0.00'], [1234, '#,##0']]);
  const g = file(US, ['0,350', '1.234,5']);
  assert.deepEqual([g.decimal, g.group, read(g, '1.234')], [',', '.', [1234, '#,##0']]);
  // Chỉ có số hiểu được cả hai kiểu thì theo vùng của người dùng
  assert.deepEqual([read(file(VI, ['1.234']), '1.234'), read(file(US, ['1.234']), '1.234')], [[1234, '#,##0'], 1.234]);
});

test('dấu cách ngăn hàng nghìn, kể cả khi vùng dùng dấu khác', () => {
  assert.deepEqual(read(file(VI), '1 234 567'), [1234567, '#\\ ###\\ ##0']);
  assert.deepEqual(read(file(VI), '12 000,50'), [12000.5, '#\\ ##0.00']);
  assert.deepEqual(read(file(CZ, ['1\u00A0234,50']), '1\u00A0234,50'), [1234.5, '#,##0.00']);
});

test('một mã có số 0 đứng đầu thì cả cột là mã', () => {
  const f = file(VI, ['0001', '0002', '10'], ['1', '2', '3']);
  assert.deepEqual([read(f, '10', 0), read(f, '10', 1), read(f, '1,5', 0)], ['10', 10, 1.5]);
});

test('ngày giữ đúng cách viết', () => {
  const f = file(VI);
  assert.deepEqual(read(f, '05/01/2026'), [day(2026, 1, 5), 'dd\\/mm\\/yyyy']);
  assert.deepEqual(read(f, '5/1/2026'), [day(2026, 1, 5), 'd\\/m\\/yyyy']);
  assert.deepEqual(read(f, '2026-01-05'), [day(2026, 1, 5), 'yyyy\\-mm\\-dd']);
  assert.deepEqual(read(f, '05.01.2026'), [day(2026, 1, 5), 'dd\\.mm\\.yyyy']);
  assert.deepEqual(read(f, '05/01/2026 14:30'), [day(2026, 1, 5) + 14.5 / 24, 'dd\\/mm\\/yyyy\\ hh:mm']);
  assert.deepEqual(read(f, '08:05'), [(8 * 60 + 5) / 1440, 'hh:mm']);
  assert.deepEqual(read(file(US), '05/01/2026'), [day(2026, 5, 1), 'mm\\/dd\\/yyyy']);
  // Một ngày 31 cho biết thứ tự của cả tệp
  assert.deepEqual(read(file(US, ['31/12/2026']), '05/01/2026'), [day(2026, 1, 5), 'dd\\/mm\\/yyyy']);
  assert.deepEqual(read(file(VI, ['12/31/2026']), '05/01/2026'), [day(2026, 5, 1), 'mm\\/dd\\/yyyy']);
});

test('khoảng trắng hai đầu là một phần của tệp: số vẫn là số, và ghi lại đúng chuỗi cũ', () => {
  const f = file(VI);
  assert.deepEqual([' 14,50 ', '  7', '1,5 ', ' 35.000', ' 12% ', ' -5 ', '0 '].map(t => read(f, t)),
    [[14.5, '\\ 0.00\\ ;\\ \\-0.00\\ '], [7, '\\ \\ 0;\\ \\ \\-0'], [1.5, '0.0\\ '], [35000, '\\ #,##0;\\ \\-#,##0'], [0.12, '\\ 0%\\ ;\\ \\-0%\\ '], [-5, '\\ 0\\ ;\\ \\-0\\ '], [0, '0\\ ']]);
  assert.deepEqual(read(f, ' 05/01/2026 '), [day(2026, 1, 5), '\\ dd\\/mm\\/yyyy\\ ']);
  assert.deepEqual(read(f, ' 08:05'), [(8 * 60 + 5) / 1440, '\\ hh:mm']);
  // Không có định dạng nào giữ được khoảng trắng của TRUE, công thức, hay dấu cách lạ: để nguyên là chữ
  for (const t of [' TRUE ', 'TRUE ', ' ="0012"', '\u00A014,50', '14,50\t', ' 0012 ', '\n5', ' ', '   ']) assert.equal(read(f, t), t);
  assert.deepEqual([' TRUE ', ' 0012 ', ' '].map(t => f.read(9, t).guard), [true, true, true]);
});

test('nhớ những chữ ngoài ASCII mà tệp đã có', () => {
  const f = file(CZ, ['Kód', 'kůň', '0012'], ['12 €']);
  assert.deepEqual([...f.letters].sort(), ['ó', 'ů', 'ň', '€'].sort());
});

test('chữ gõ lại sẽ thành thứ khác thì được đánh dấu là văn bản', () => {
  const f = file(VI), guard = t => f.read(9, t).guard;
  assert.deepEqual(['0012', '=1+1', '1E10', 'true', '+84', '03/04', "'x"].map(guard), Array(7).fill(true));
  assert.deepEqual(['Cà phê', 'abc 12', 'Đá', 'x=1'].map(guard), Array(4).fill(false));
});

test('chỉ công thức giữ số 0 cho Excel là còn chạy', () => {
  const f = file(VI);
  assert.equal(read(f, '="0012"'), '="0012"');
  assert.deepEqual([f.read(0, '="0012"').formula, f.read(0, '=A1+1').formula, f.read(0, 'TRUE').bool], ['"0012"', undefined, true]);
});
