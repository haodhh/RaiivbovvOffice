// SPDX-License-Identifier: AGPL-3.0-only
// Bộ thử ứng dụng không được báo đạt khi thiếu phép thử. Chạy không cần Office: node --test tests/app_suite.test.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, test } from 'node:test';
import { runSuite } from './m0/app_suite.mjs';
import { catalog, python, run } from './m0/app_tools.mjs';
import { options } from './m0/run_app.mjs';

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'rbv-'));
after(() => fs.rmSync(root, { recursive: true, force: true }));
const json = value => ({ status: 0, out: JSON.stringify(value) + '\n', err: '', timedOut: false });
const right = total => json([{ file: 'x', total, right: total, wrong: [], dash: [], problems: [] }]);
let turn = 0;

// Một lượt với ứng dụng giả chạy đúng hoàn toàn, trừ những chỗ mà bài thử thay đi
async function go(o = {}, change = {}, files = Object.values(catalog.samples)) {
  const dir = path.join(root, String(++turn)), samples = path.join(dir, 'mau'), out = path.join(dir, 'ra');
  fs.mkdirSync(samples, { recursive: true });
  for (const f of files) fs.writeFileSync(path.join(samples, f), 'mẫu');
  const said = [], calls = [];
  const fake = {
    say: t => said.push(t), now: Date.now, catalog, netlog: 'netlog.json',
    python: (script, ...args) => {
      if (script === 'manifest.py') return json({ status: 'PASS', reason: null, version: '0.0.1.5', commit: 'a'.repeat(40) });
      if (script === 'read_netlog.py') return json({ status: 'PASS', reason: null, events: 9, outside: [], names: {}, sent: [], opened: [], wpad: 0, local: [1] });
      if (script === 'typing_kit.py' && args[0] === 'check') return right(args.includes('--o') ? catalog.cells : catalog.sentences);
      return python(script, ...args);
    },
    isRunning: async () => false,
    start: async () => { calls.push('start'); return { seconds: 1 }; },
    control: async () => '127.0.0.1:1/doi-chung',
    open: async () => ({ id: '1', state: { loaded: true }, seconds: 1 }),
    edit: async ({ file, kind }) => { calls.push(kind); fs.appendFileSync(file, 'thêm'); return { saved: true, ms: 9 }; },
    settle: async () => {}, close: async () => { calls.push('close'); return { closed: true, left: 0, seconds: 1 }; }, strays: () => [],
    wps: async list => ({ version: '12', files: Object.fromEntries(list.map(f => [path.basename(f), { status: 'PASS', note: 'đủ' }])) }),
    pdf: async () => ({ status: 'PASS', note: '2 trang' }),
  };
  const t = { ...fake, ...(typeof change === 'function' ? change(fake) : change) };
  const code = await runSuite({ app: dir, samples, out, profile: 'smoke', only: [], method: '', pack: '', minutes: 5, ...o }, t);
  const book = JSON.parse(fs.readFileSync(path.join(out, 'results.json'), 'utf8'));
  assert.ok(fs.existsSync(path.join(out, 'summary.md')) && fs.existsSync(path.join(out, 'ket-qua.txt')), 'phải có cả bản đọc được');
  return { code, book, said: said.join('\n'), calls, of: id => book.cases.find(c => c.id === id) };
}

test('đủ mọi mục: smoke đạt nhưng không dùng để nghiệm thu, nghiệm thu thì được', async () => {
  const smoke = await go();
  assert.equal(smoke.code, 0, smoke.said);
  assert.equal(smoke.book.verdict.accepted, false);
  const full = await go({ profile: 'qualification' });
  assert.equal(full.code, 0, full.said);
  assert.equal(full.book.verdict.accepted, true);
  assert.equal(full.book.cases.filter(c => c.id.startsWith('app.type.')).length, 8);
  assert.ok(full.book.cases.every(c => c.status === 'PASS'));
});

test('thư mục mẫu rỗng: mọi mục vướng, không mở ứng dụng', async () => {
  const r = await go({}, {}, []);
  assert.equal(r.code, 3);
  assert.deepEqual(r.calls, []);
  assert.equal(r.of('app.type.telex.docx').status, 'BLOCKED');
  assert.doesNotMatch(r.said, /Tất cả đạt/);
});

test('thiếu PDF: phần PDF vướng, phần còn lại vẫn chạy', async () => {
  const r = await go({}, {}, Object.values(catalog.samples).filter(f => !f.endsWith('.pdf')));
  assert.equal(r.code, 3);
  for (const id of ['app.type.telex.pdf', 'app.type.vni.pdf', 'app.reopen.vni.pdf']) assert.equal(r.of(id).status, 'BLOCKED', id);
  assert.match(r.of('app.type.telex.pdf').reason, /phieu-thu\.pdf/);
  assert.equal(r.of('app.type.vni.docx').status, 'PASS');
});

test('đuôi sai: tính là thiếu, và nêu tên tệp lạ', async () => {
  const r = await go({}, {}, ['bang-ke.xls', 'bao-cao.pptx', 'de-nghi-thanh-toan.docx', 'phieu-thu.pdf']);
  assert.equal(r.code, 3);
  assert.equal(r.of('app.cells.telex.xlsx').status, 'BLOCKED');
  assert.match(r.said, /bang-ke\.xls/);
});

test('trình kiểm treo: bị dừng đúng hạn và không thành đạt', async () => {
  const start = Date.now(), hung = run(process.execPath, ['-e', 'setTimeout(() => {}, 60000)'], { ms: 700 });
  assert.ok(hung.timedOut && Date.now() - start < 10000);
  const r = await go({}, fake => ({ python: (s, ...a) => s === 'typing_kit.py' && a[0] === 'check' ? hung : fake.python(s, ...a) }));
  assert.equal(r.code, 3);
  assert.match(r.of('app.type.telex.docx').reason, /quá giờ/);
});

test('tài liệu không mở được: mục đó sai, các mục phụ thuộc vướng', async () => {
  const r = await go({}, fake => ({ open: async f => f.endsWith('.docx') ? { state: null, seconds: 60 } : fake.open(f) }));
  assert.equal(r.code, 1);
  assert.equal(r.of('app.type.vni.docx').status, 'FAIL');
  assert.equal(r.of('app.reopen.telex.docx').status, 'BLOCKED');
  assert.equal(r.of('app.type.telex.xlsx').status, 'PASS');
});

test('lỗi Python: vướng kèm dòng lỗi, kể cả khi hỏng lúc lấy phím hoặc lúc chấm sổ', async () => {
  const crash = { status: 1, out: '', err: 'Traceback\nIndexError: hỏng', timedOut: false };
  const check = await go({}, fake => ({ python: (s, ...a) => s === 'typing_kit.py' && a[0] === 'check' ? crash : fake.python(s, ...a) }));
  assert.equal(check.code, 3);
  assert.match(check.of('app.type.telex.pdf').reason, /IndexError/);
  const keys = await go({}, fake => ({ python: (s, ...a) => s === 'typing_kit.py' && a[0] === 'keys' ? crash : fake.python(s, ...a) }));
  assert.equal(keys.code, 3);
  assert.deepEqual(keys.calls, [], 'chưa có phím thì chưa mở ứng dụng');
  assert.match(keys.book.error, /0 câu/);
  let judged = 0;
  const dir = go({}, fake => ({ python: (s, ...a) => s === 'report.py' && a[0] === 'judge' ? (judged++, crash) : fake.python(s, ...a) }));
  await assert.rejects(dir);                                  // không có summary.md, vì không chấm được
  assert.equal(judged, 1);
});

test('không có WPS: smoke bỏ qua được, nghiệm thu thì không', async () => {
  const none = { wps: async () => ({ absent: true, files: {} }) };
  const smoke = await go({}, none);
  assert.equal(smoke.code, 0);
  assert.equal(smoke.of('app.reopen.telex.docx').status, 'SKIP');
  const full = await go({ profile: 'qualification' }, none);
  assert.equal(full.code, 3);
  assert.equal(full.of('app.reopen.telex.docx').status, 'BLOCKED');
  const stuck = await go({}, { wps: async () => ({ problem: 'WPS không trả lời trong 3 phút' }) });
  assert.equal(stuck.code, 3);
});

test('WPS đọc khác nội dung: sai, dù WPS mở được', async () => {
  const r = await go({}, { wps: async list => ({ files: Object.fromEntries(list.map(f => [path.basename(f), { status: 'FAIL', reason: 'đoạn 3 khác' }])) }) });
  assert.equal(r.code, 1);
});

test('--only: chỉ chạy phần được chọn, nói rõ phần bỏ, không nghiệm thu', async () => {
  const r = await go({ profile: 'selection', only: ['xlsx'] });
  assert.equal(r.code, 0);
  assert.deepEqual(r.calls, ['start', 'xlsx', 'xlsx', 'close']);
  assert.equal(r.of('app.type.telex.pdf').status, 'SKIP');
  assert.equal(r.book.verdict.accepted, false);
});

test('chỉ gõ thật: một kiểu gõ, không đo mạng, không nhờ WPS, và nói rõ', async () => {
  const r = await go({ profile: 'real-keys', method: 'vni' });
  assert.equal(r.code, 0);
  assert.equal(r.calls.filter(c => c === 'docx').length, 1);
  for (const id of ['app.type.telex.docx', 'app.network', 'app.reopen.vni.docx']) assert.equal(r.of(id).status, 'SKIP', id);
});

test('tệp trên đĩa không đổi thì sai, dù trình kiểm nói đủ câu', async () => {
  const r = await go({}, { edit: async () => ({ saved: true, ms: 1 }) });
  assert.equal(r.code, 1);
  assert.match(r.of('app.type.telex.pdf').reason, /không đổi/);
  const lost = await go({}, fake => ({ edit: async o => ({ ...await fake.edit(o), saved: false }) }));
  assert.match(lost.of('app.type.vni.xlsx').reason, /không ghi tệp/);
});

test('sai chữ và đổi dấu gạch nằm ở hai mục riêng', async () => {
  const dash = json([{ file: 'x', total: 20, right: 20, wrong: [], dash: [{ want: 'a - b', got: 'a – b' }], problems: [] }]);
  const only = await go({}, fake => ({ python: (s, ...a) => s === 'typing_kit.py' && a[0] === 'check' && !a.includes('--o') ? dash : fake.python(s, ...a) }));
  assert.equal(only.code, 0);
  assert.equal(only.of('app.dash.vni.docx').status, 'FAIL');
  assert.equal(only.of('app.dash.vni.docx').issue, 'B12');
  const wrong = json([{ file: 'x', total: 20, right: 19, wrong: [{ want: 'Cộng', got: 'Côộng' }], dash: [], problems: [] }]);
  const bad = await go({}, fake => ({ python: (s, ...a) => s === 'typing_kit.py' && a[0] === 'check' && !a.includes('--o') ? wrong : fake.python(s, ...a) }));
  assert.equal(bad.code, 1);
  assert.match(bad.of('app.type.telex.docx').reason, /Côộng/);
});

test('ứng dụng không mở, sót tiến trình, sót tệp, có lưu lượng ra ngoài', async () => {
  const dead = await go({}, { start: async () => { throw new Error('không mở trong 60 giây'); } });
  assert.equal(dead.code, 1);
  assert.equal(dead.of('app.start').status, 'FAIL');
  assert.equal((await go({}, { close: async () => ({ closed: false, left: 2, seconds: 20 }) })).of('app.close').status, 'FAIL');
  assert.equal((await go({}, { strays: () => ['debug.log'] })).of('app.stray').status, 'FAIL');
  const net = await go({}, fake => ({ python: (s, ...a) => s === 'read_netlog.py' ? json({ status: 'FAIL', reason: '1 yêu cầu', outside: [{ count: 1 }], names: {} }) : fake.python(s, ...a) }));
  assert.equal(net.of('app.network').status, 'FAIL');
});

test('hỏng giữa chừng hoặc quá thời hạn vẫn có sổ, vẫn đóng ứng dụng', async () => {
  const r = await go({}, fake => ({ settle: async () => { throw new Error('mất kết nối'); } }));
  assert.equal(r.code, 3);
  assert.equal(r.calls.at(-1), 'close');
  assert.equal(r.of('app.type.telex.docx').status, 'PASS');
  let clock = 0;
  const late = await go({}, { now: () => (clock += 120000) });
  assert.equal(late.code, 3);
  assert.match(late.book.error, /quá 5 phút/);
  assert.equal((await go({}, { isRunning: async () => true })).code, 3);
});

test('gọi sai lệnh bị từ chối', () => {
  const ok = options(['a', 'b', 'c', '--only', 'xlsx,pdf', '--hidden']);
  assert.deepEqual([ok.profile, ok.only, ok.hidden], ['selection', ['xlsx', 'pdf'], true]);
  assert.equal(options(['a', 'b', 'c']).profile, 'smoke');
  assert.equal(options(['a', 'b', 'c', '--unikey', 'vni']).profile, 'real-keys');
  for (const args of [[], ['a', 'b'], ['a', 'b', 'c', '--only'], ['a', 'b', 'c', '--la'], ['a', 'b', 'c', '--profile', 'nhanh'], ['a', 'b', 'c', '--unikey', 'viqr'],
    ['a', 'b', 'c', '--profile', 'qualification', '--only', 'pdf'], ['a', 'b', 'c', '--unikey', 'vni', '--hidden'], ['a', 'b', 'c', '--window', 'to']]) assert.throws(() => options(args), undefined, args.join(' '));
});
