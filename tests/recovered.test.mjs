// SPDX-License-Identifier: AGPL-3.0-only
import assert from 'node:assert/strict';
import test from 'node:test';
import { measure, told } from './m0/recovered.mjs';

// Năm tài liệu gõ lần lượt rồi cùng bị tắt ở giây 100
const AT = 100000, typed = (from, n = 6) => Array.from({ length: n }, (_, i) => [`k${from}${i}z`, (from + i) * 1000]);

test('không mất dấu nào: mất 0, dù tài liệu đã để yên rất lâu', () => {
  const quiet = measure(typed(10), [], AT, 60), late = measure(typed(94), [], AT, 60);
  assert.deepEqual([quiet.lost, quiet.gone, quiet.age, quiet.why], [0, 0, 85, '']);
  assert.deepEqual([late.lost, late.gone, late.age, late.why], [0, 0, 1, '']);
  assert.match(told(quiet), /mất 0\/6 dấu; dấu cuối còn lại gõ 85 giây/);
});

test('cùng mất hai dấu cuối: tuổi thay đổi bị mất tính tới lúc tắt thật, không tính theo tệp', () => {
  const m = typed(94), old = typed(10);
  assert.deepEqual([measure(m, ['k944z', 'k945z'], AT, 60).lost, measure(m, ['k944z', 'k945z'], AT, 60).why], [2, '']);
  const r = measure(old, ['k104z', 'k105z'], AT, 60);           // gõ xong rồi để yên 85 giây mà vẫn mất: chương trình đã có đủ thời gian để giữ
  assert.equal(r.lost, 86);
  assert.match(r.why, /86 giây trước lúc tắt, quá 60 giây/);
});

test('đúng mức thì đạt, quá mức một phần mười giây thì không', () => {
  const m = [['a1', 0], ['a2', 40000]];
  assert.equal(measure(m, ['a2'], 100000, 60).why, '');
  assert.match(measure(m, ['a2'], 100100, 60).why, /60\.1 giây/);
});

test('mất ở giữa thì sai, dù dấu cuối còn', () => {
  for (const gone of [['k940z'], ['k942z'], ['k942z', 'k943z'], ['k941z', 'k945z']]) assert.match(measure(typed(94), gone, AT, 60).why, /ở giữa/, gone.join());
});

test('không còn gì, không có gì để đo, hay số liệu mâu thuẫn thì không đạt', () => {
  const m = typed(94);
  assert.match(measure(m, m.map(x => x[0]), AT, 60).why, /không còn dấu nào/);
  assert.match(measure([], [], AT, 60).why, /chưa gõ dấu nào/);
  assert.match(measure(m, [], undefined, 60).why, /lúc nào/);
  assert.match(measure(m, [], NaN, 60).why, /lúc nào/);
  assert.match(measure(m, [], 95000, 60).why, /không khớp/);
  assert.match(measure([['a', 5], ['b', 3]], [], AT, 60).why, /không khớp/);
  assert.match(measure(m, ['k999z'], AT, 60).why, /chưa từng gõ/);
});
