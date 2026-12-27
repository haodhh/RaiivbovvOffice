// SPDX-License-Identifier: AGPL-3.0-only
// Bộ thử lưu hỏng không được báo đạt khi sự cố chưa hề xảy ra, và phải thấy tài liệu mất nội dung dù vẫn mở được.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { catalog } from './m0/app_tools.mjs';
import { go, honest } from './save_fakes.mjs';

test('sự cố không xảy ra thì không được tính là đã chịu được sự cố', async () => {
  // Bộ chuyển luôn xong trước khi kịp tắt: mọi lần lưu đều tốt, nhưng chưa chứng minh được gì
  const never = await go({ save: honest, hit: () => false });
  assert.equal(never.code, 3, never.said);
  assert.equal(never.of('converter.docx').status, 'BLOCKED');
  assert.match(never.of('converter.docx').reason, /chỉ gây được 0 sự cố thật sau 11 lượt/);
  assert.equal(never.of('closing.docx').status, 'BLOCKED');
  assert.equal(never.of('write.docx').status, 'PASS');
  // Lúc trúng lúc trượt: phải làm lại cho đủ số lượt có sự cố thật
  const some = await go({ save: honest, hit: n => n % 2 === 0 });
  assert.equal(some.of('converter.docx').status, 'PASS', some.said);
  assert.deepEqual([some.of('converter.docx').actual, some.of('converter.docx').outcome.missed > 0], [catalog.save_rounds, true]);
});

test('cấm thư mục, giữ tệp, tắt ngang mà không có tác dụng: vướng, không phải đạt', async () => {
  const open = await go({ save: honest, denied: 'đã cấm mà vẫn tạo được tệp trong thư mục' });
  assert.equal(open.code, 3);
  assert.equal(open.of('folder.pptx').status, 'BLOCKED');
  assert.match(open.of('folder.pptx').reason, /vẫn tạo được tệp/);
  const loose = await go({ save: honest, held: 'vẫn đổi tên được tệp đang giữ' });
  assert.equal(loose.of('write.xlsx').status, 'BLOCKED');
  assert.equal(loose.of('closing.xlsx').status, 'BLOCKED');
  assert.equal((await go({ save: honest, crashed: false })).of('crash.docx').status, 'BLOCKED');
});

test('tệp mở được, còn dấu vừa gõ, nhưng mất một bảng hoặc một công thức: sai', async () => {
  for (const [part, name] of [['bảng 3x2', 'bảng'], ['=SUM(D2:D30)', 'công thức'], ['ảnh chữ ký', 'ảnh']]) {
    let turn = 0;
    const r = await go({ save: (file, text, fault) => { if (fault === 'converter') return [false, 'Chưa lưu được']; if (['write', 'full', 'gone', 'crash'].includes(fault)) return honest(file, text, fault); fs.writeFileSync(file, fault === 'folder' && ++turn > 3 ? text.replace(part + '\n', '') : text); return [true, '']; } });
    assert.equal(r.code, 1, name);
    assert.match(r.of('folder.docx').reason, new RegExp(`nội dung khác bản trước.*mất ${part.replace(/[()=]/g, '\\$&')}`));
  }
  // Mất ngay từ lần lưu bình thường đầu tiên cũng phải thấy
  const first = await go({ save: (file, text, fault) => fault ? honest(file, text, fault) : (fs.writeFileSync(file, text.replace('=SUM(D2:D30)\n', '')), [true, '']) });
  assert.match(first.of('write.xlsx').reason, /lưu bình thường đã làm mất nội dung của tệp mẫu/);
});

test('đổi một số trong tệp mà không ai gõ: sai', async () => {
  const r = await go({ save: (file, text, fault) => { if (fault) return honest(file, text, fault); fs.writeFileSync(file, text.replace('bảng 3x2', text.split('\n').length > 8 ? 'bảng 3x3' : 'bảng 3x2')); return [true, '']; } });
  assert.match(r.of('write.docx').reason, /thừa bảng 3x3/);
});

test('tệp tạm bị bỏ lại: sai', async () => {
  const near = await go({ save: (file, text, fault) => { if (fault === 'write') fs.writeFileSync(path.join(path.dirname(file), '~rbv12345678.tmp'), 'x'); return honest(file, text, fault); } });
  assert.match(near.of('write.docx').reason, /sót tệp tạm cạnh tài liệu: ~rbv12345678\.tmp/);
  const far = await go({ save: (file, text, fault, temp) => { fs.writeFileSync(path.join(temp, 'OL1A2B.tmp'), 'x'); return honest(file, text, fault); } });
  assert.equal(far.of('temporary').status, 'FAIL');
});
