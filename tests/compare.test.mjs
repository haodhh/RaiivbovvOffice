// SPDX-License-Identifier: AGPL-3.0-only
// Phép so ô bảng tính phải bác được những kết quả sai mà một ngưỡng rộng sẽ bỏ qua, và không báo động giả.
import assert from 'node:assert/strict';
import test from 'node:test';
import { differences, differs, step } from './m0/compare.mjs';

const wrong = (want, got) => assert.notEqual(differs(want, got), '', `${JSON.stringify(got)} được coi là ${JSON.stringify(want)}`);
const right = (want, got) => assert.equal(differs(want, got), '');

test('số tiền lớn: lệch một đồng cũng là sai', () => {
  for (const got of ['1000000000001', '999999999999', '1000000500000', '999999500000', '1000000000000.4', '999999999999.99']) wrong(1e12, got);
  right(1e12, '1000000000000');
  right(1e12, '1E+12');
  wrong(1e15, '1000000000000001');
  right(1e15, '1000000000000000');
});

test('lỗi công thức, mất trang, trống, không đọc được đều không phải là số', () => {
  for (const got of ['#VALUE!', '#N/A', '#REF!', '#DIV/0!', 'mất trang', '', ' ', null, undefined, 'NaN', 'Infinity', '-Infinity', NaN, Infinity, true, '1 000 000 000 000', '1.000.000.000.000', '1,000,000,000,000', '0x10', '12abc']) wrong(1e12, got);
  for (const got of ['', null, undefined, '#N/A', 'mất trang', false]) wrong(0, got);
});

test('giá trị hợp lệ vẫn qua', () => {
  right(0, '0'); right(0, 0); right(0, '-0');
  right(-15000, '-15000'); right(-0.5, '-0.5');
  right(1234.5, '1234.5'); right(0.3, String(0.1 + 0.2)); right(35.1, '35.1');
  right(46402, '46402');                                  // ngày 15/01/2027 theo số ngày của bảng tính
  right(46402.604166667, String(46402 + 14.5 / 24));      // 14:30 cùng ngày, đáp án làm tròn chín số lẻ
  right(1e12 + 0.1 + 0.2, String(1e12 + 0.3));
});

test('số lẻ: lệch một haléř, một phần nghìn đều bị bác', () => {
  wrong(1234.56, '1234.57'); wrong(1234.56, '1234.55'); wrong(1234.56, '1234.561'); wrong(0.08, '0.0801'); wrong(24.5, '24.500001');
  wrong(98765432.1, '98765432.11'); wrong(46402.5, '46402.51'); wrong(46402, '46403');
});

test('chữ, đúng sai, lỗi mong đợi và ô phải trống', () => {
  right('Trong hạn', 'Trong hạn'); wrong('Trong hạn', 'Quá hạn'); wrong('Trong hạn', ''); wrong('12', 12); wrong('0012', '12');
  right(true, 'TRUE'); right(false, 'FALSE'); wrong(true, 'FALSE'); wrong(true, '1');
  right({ error: '#N/A' }, '#N/A'); wrong({ error: '#N/A' }, '#VALUE!'); wrong({ error: '#N/A' }, '');
  for (const blank of ['', null]) { right(blank, ''); for (const got of ['0', 0, ' ', '#N/A', null, undefined, false]) wrong(blank, got); }
});

test('đáp án hỏng thì dừng, không coi là đạt', () => {
  for (const want of [undefined, NaN, Infinity, {}, { error: 5 }]) assert.throws(() => differs(want, '1'));
});

test('so cả sổ: thiếu trang, ô trống ngoài ý muốn, ô thừa', () => {
  const want = { 'Bảng lương': { J8: 12050000, B9: '', K8: null }, 'Phụ': { A1: 'x' } };
  assert.deepEqual(differences(want, { 'Bảng lương': { J8: '12050000' }, 'Phụ': { A1: 'x' } }), []);
  const out = differences(want, { 'Bảng lương': { J8: '12050001', B9: '0', Z99: 'rác' } });
  assert.equal(out.length, 4);
  assert.match(out.join('\n'), /Bảng lương!J8 ra 12050001, phải là 12050000, lệch 1\n.*B9 ra "0", phải để trống\n.*Z99 ra "rác", phải để trống\nmất trang Phụ/);
  assert.match(differences({ A: { A1: 5 } }, { A: {} }).join(), /A!A1 ra "", phải là số 5/);
});

test('khoảng cách giữa hai số thực', () => {
  assert.equal(step(1), Number.EPSILON);
  assert.equal(step(2 ** 40), 2 ** -12);
  assert.ok(step(1e12) < 2e-4);
});
