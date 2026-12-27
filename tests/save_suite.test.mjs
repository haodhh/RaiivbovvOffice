// SPDX-License-Identifier: AGPL-3.0-only
// Bộ thử lưu hỏng phải bắt được mọi kiểu nói dối của ứng dụng. Chạy không cần Office: node --test tests/save_suite.test.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, test } from 'node:test';
import { catalog, python } from './m0/app_tools.mjs';
import { runSave, wrong } from './m0/save_suite.mjs';

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'rbv-luu-'));
after(() => fs.rmSync(root, { recursive: true, force: true }));
const json = value => ({ status: 0, out: JSON.stringify(value) + '\n', err: '', timedOut: false });
let turn = 0;

test('chỉ hai cặp được coi là đúng', () => {
  assert.equal(wrong({ disk: 'old', said: 'unsaved', alert: 'x' }), '');
  assert.equal(wrong({ disk: 'new', said: 'saved', alert: '' }), '');
  for (const bad of [{ disk: 'missing', said: 'saved' }, { disk: 'missing', said: 'unsaved', alert: 'x' }, { disk: 'broken', said: 'saved' }, { disk: 'old', said: 'saved' }, { disk: 'new', said: 'unsaved', alert: 'x' },
    { disk: 'old', said: 'unsaved', alert: '' }, { disk: 'old', said: 'unsaved', alert: 'x', must: 'new' }, { disk: 'new', said: 'saved', alert: '', must: 'old' }]) assert.notEqual(wrong(bad), '', JSON.stringify(bad));
});

// save(tệp, nội dung mới, sự cố đang có) là cách ứng dụng giả ghi tệp, trả về [đã lưu chưa, thông báo]
// watch: ứng dụng có để ý tệp bị nơi khác sửa không
async function go({ save, disk = true, profile = 'qualification', watch = true, offer = 'dùng chung (2).docx' }) {
  const dir = path.join(root, String(++turn)), samples = path.join(dir, 'mau'), out = path.join(dir, 'ra');
  fs.mkdirSync(samples, { recursive: true });
  for (const f of Object.values(catalog.samples)) fs.writeFileSync(path.join(samples, f), 'mẫu\n');
  const said = [], calls = [];
  let fault = '', crash = false;
  const t = {
    say: x => said.push(x), catalog: { ...catalog, save_rounds: catalog.save_rounds }, sleep: async () => {}, isRunning: async () => false, start: async () => ({ seconds: 1 }), close: async () => ({ closed: true, left: 0 }),
    python: (script, ...args) => script === 'manifest.py' ? json({ status: 'PASS', commit: 'a'.repeat(40) }) : script === 'doc_has.py' ? json((text => ({ readable: text.startsWith('mẫu'), missing: args.slice(1).filter(m => !text.includes(m)) }))(fs.readFileSync(args[0], 'utf8'))) : python(script, ...args),
    faults: async () => {}, endFaults: () => {}, deny: (_, on) => { fault = on ? 'folder' : ''; }, gone: async () => { crash = false; fault = ''; },
    async fault(c) {
      calls.push(c.do);
      if (c.do === 'disk') { if (!disk) throw new Error('cần quyền quản trị'); fs.mkdirSync(c.mount, { recursive: true }); return {}; }
      if (c.do === 'hold') fault = 'write'; else if (c.do === 'converter') fault = 'converter'; else if (c.do === 'crash') { crash = true; fault = 'crash'; } else if (c.do === 'detach') fault = 'gone'; else if (c.do !== 'attach' && c.do !== 'wait') fault = '';
      if (c.do === 'attach') fault = '';
      if (c.do === 'wait') { const was = fault; fault = ''; return { killed: was ? 1 : 0 }; }
      return {};
    },
    async edit(file) {
      let text = fs.readFileSync(file, 'utf8'), seen = text, elsewhere = false, state = { said: 'saved', alert: '', open: true };
      const put = async () => {
        elsewhere = watch && fs.existsSync(file) && fs.readFileSync(file, 'utf8') !== seen;
        if (elsewhere) return;
        const [ok, alert] = await save(file, text, fs.existsSync(path.join(path.dirname(file), 'day.bin')) ? 'full' : fault); state = { said: ok ? 'saved' : 'unsaved', alert, open: true };
        if (ok) seen = fs.existsSync(file) ? fs.readFileSync(file, 'utf8') : '';
      };
      const aside = async () => { if (!elsewhere) return null; const to = path.join(path.dirname(file), offer); fs.writeFileSync(to, text); state = { said: 'saved', alert: '', open: true }; return { offered: offer }; };
      return { type: async x => { text += x + '\n'; state = { ...state, said: 'unsaved' }; }, save: put, closeAndSave: put, aside, settled: async () => state, dismiss: async () => {}, shot: async () => {}, close: async () => {} };
    },
  };
  // Ổ giả không đầy thật, nên coi một lần ghi vào day.bin là đủ
  const append = fs.appendFileSync;
  fs.appendFileSync = (f, ...rest) => { if (String(f).endsWith('day.bin')) { fs.writeFileSync(f, 'x'); throw Object.assign(new Error('đầy'), { code: 'ENOSPC' }); } return append(f, ...rest); };
  let code;
  try { code = await runSave({ app: dir, samples, out, profile, pack: '', command: [] }, t); } finally { fs.appendFileSync = append; }
  const book = JSON.parse(fs.readFileSync(path.join(out, 'results.json'), 'utf8'));
  return { code, book, calls, said: said.join('\n'), of: id => book.cases.find(c => c.id === `save.${id}`) };
}
const honest = (file, text, fault) => { if (['write', 'converter', 'full', 'gone', 'crash'].includes(fault)) return [false, 'Chưa lưu được']; fs.writeFileSync(file, text); return [true, '']; };

test('ứng dụng lưu an toàn và nói thật: đạt đủ mọi mục', async () => {
  const r = await go({ save: honest });
  assert.equal(r.code, 0, r.said);
  assert.equal(r.of('write.docx').actual, catalog.save_rounds);
  assert.ok(r.of('closing').status === 'PASS' && r.calls.includes('detach'));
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
  const r = await go({ save: (file, text, fault) => { if (fault === 'write') { lost = text.split('\n').at(-2); return [false, 'x']; } fs.writeFileSync(file, lost ? text.replace(lost, '') : text); return [true, '']; } });
  assert.match(r.of('write.docx').reason, /sau sự cố/);
});

test('không có quyền tạo ổ thử: smoke bỏ qua, nghiệm thu thì vướng', async () => {
  assert.equal((await go({ save: honest, disk: false, profile: 'smoke' })).code, 0);
  assert.equal((await go({ save: honest, disk: false })).of('full.docx').status, 'BLOCKED');
});
