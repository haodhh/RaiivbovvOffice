// SPDX-License-Identifier: AGPL-3.0-only
// Bộ thử lưu hỏng phải bắt được mọi kiểu nói dối của ứng dụng. Chạy không cần Office: node --test tests/save_suite.test.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test } from 'node:test';
import { catalog } from './m0/app_tools.mjs';
import { wrong } from './m0/save_suite.mjs';
import { go, honest } from './save_fakes.mjs';

test('chỉ hai cặp được coi là đúng', () => {
  assert.equal(wrong({ disk: 'old', said: 'unsaved', alert: 'x' }), '');
  assert.equal(wrong({ disk: 'new', said: 'saved', alert: '' }), '');
  for (const bad of [{ disk: 'missing', said: 'saved' }, { disk: 'missing', said: 'unsaved', alert: 'x' }, { disk: 'broken', said: 'saved' }, { disk: 'old', said: 'saved' }, { disk: 'new', said: 'unsaved', alert: 'x' },
    { disk: 'broken', what: 'mất bảng', said: 'saved' }, { disk: 'old', said: 'unsaved', alert: '' }, { disk: 'old', said: 'unsaved', alert: 'x', must: 'new' }, { disk: 'new', said: 'saved', alert: '', must: 'old' }]) assert.notEqual(wrong(bad), '', JSON.stringify(bad));
});

test('ứng dụng lưu an toàn và nói thật: đạt đủ mọi mục', async () => {
  const r = await go({ save: honest });
  assert.equal(r.code, 0, r.said);
  assert.equal(r.of('write.docx').actual, catalog.save_rounds);
  assert.ok(r.of('closing.pdf').status === 'PASS' && r.of('temporary').status === 'PASS' && r.calls.includes('detach'));
  assert.deepEqual(r.of('write.docx').outcome, { old: catalog.save_rounds, new: 0, missed: 0 });
  assert.deepEqual(r.of('crash.xlsx').at, Array(catalog.save_rounds).fill(5));
});

test('tệp bị nơi khác sửa: ghi đè lặng lẽ hay đề nghị đúng tên cũ đều là sai', async () => {
  assert.equal((await go({ save: honest })).of('changed').status, 'PASS');
  assert.match((await go({ save: honest, watch: false })).of('changed').reason, /ghi đè lên bản của người khác mà không báo/);
  assert.match((await go({ save: honest, offer: 'dùng chung.docx' })).of('changed').reason, /vẫn ghi đè/);
  assert.equal((await go({ save: honest, disk: false })).of('changed').status, 'BLOCKED');
});

test('ghi hỏng mà báo đã lưu: sai', async () => {
  const r = await go({ save: (file, text, fault) => fault === 'write' ? [true, ''] : honest(file, text, fault) });
  assert.equal(r.code, 1);
  assert.match(r.of('write.xlsx').reason, /báo đã lưu nhưng tệp vẫn là bản cũ/);
  assert.equal(r.of('converter.xlsx').status, 'PASS');
});

test('tệp biến mất hoặc hỏng: sai và dừng tài liệu đó', async () => {
  const gone = await go({ save: (file, text, fault) => { if (fault !== 'full') return honest(file, text, fault); fs.rmSync(file); return [true, '']; } });
  assert.match(gone.of('full.docx').reason, /tệp biến mất/);
  const cut = await go({ save: (file, text, fault) => { if (fault !== 'crash') return honest(file, text, fault); fs.writeFileSync(file, 'nửa'); return [false, '']; } });
  assert.match(cut.of('crash.pdf').reason, /tệp hỏng/);
});

test('mất chữ đã gõ trong lúc hỏng cũng là sai', async () => {
  let lost = '';
  const r = await go({ save: (file, text, fault) => { if (['full', 'gone', 'crash', 'converter'].includes(fault)) return honest(file, text, fault); if (fault === 'write') { lost = text.split('\n').at(-2); return [false, 'x']; } fs.writeFileSync(file, lost ? text.replace(lost, '') : text); return [true, '']; } });
  assert.match(r.of('write.docx').reason, /sau sự cố/);
});

test('không có quyền tạo ổ thử: smoke bỏ qua, nghiệm thu thì vướng', async () => {
  assert.equal((await go({ save: honest, disk: false, profile: 'smoke' })).code, 0);
  assert.equal((await go({ save: honest, disk: false })).of('full.docx').status, 'BLOCKED');
});
