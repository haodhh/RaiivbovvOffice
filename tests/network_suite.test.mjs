// SPDX-License-Identifier: AGPL-3.0-only
// Bộ thử mạng không được nói "không gửi gì" khi nguồn đo mù. Chạy không cần Office: node --test tests/network_suite.test.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, test } from 'node:test';
import { catalog, python } from './m0/app_tools.mjs';
import { OUTSIDE, runNetwork } from './m0/network_suite.mjs';

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'rbv-mang-'));
after(() => fs.rmSync(root, { recursive: true, force: true }));
const json = value => ({ status: 0, out: JSON.stringify(value) + '\n', err: '', timedOut: false });
let turn = 0;

// events(giai đoạn, thời điểm giữa giai đoạn, địa chỉ đối chứng, tên đối chứng): các dòng mà Windows ghi được
async function go({ events, change = {}, profile = 'qualification' } = {}) {
  const dir = path.join(root, String(++turn)), samples = path.join(dir, 'mau'), out = path.join(dir, 'ra');
  fs.mkdirSync(samples, { recursive: true });
  fs.mkdirSync(out, { recursive: true });
  for (const f of Object.values(catalog.samples)) fs.writeFileSync(path.join(samples, f), 'mẫu');
  const said = [], calls = [];
  let clock = 1000, blocked = false;
  const row = (t, kind, to, port = 443, bytes = 0) => ({ t, process: 'editors_helper.exe', kind, to, port, bytes });
  const usual = (name, t, at, asked) => name === 'control' ? [row(t, 'tcp-noi', '127.0.0.1', 5000), row(t, 'dns', asked), row(t, 'dns', OUTSIDE), row(t, 'tcp-gui', '2.3.4.5', 80, 99)] : [row(t, 'dns', 'wpad')];
  const fake = {
    say: t => said.push(t), now: () => clock += 10, sleep: async ms => { clock += ms; }, catalog,
    python: (script, ...args) => {
      if (script === 'manifest.py') return json({ status: 'PASS', reason: null, commit: 'a'.repeat(40) });
      if (script === 'read_netlog.py') return json({ status: 'PASS', reason: null, events: 9, outside: [], names: {}, wpad: 1 });
      if (script === 'print_check.py') return json({ status: 'PASS', reason: null, note: '2 trang' });
      if (script === 'typing_kit.py' && args[0] === 'check') return json([{ right: 20, total: 20, problems: [] }]);
      if (script === 'net_check.py') {
        const phases = JSON.parse(fs.readFileSync(args[1], 'utf8'));
        const rows = phases.flatMap(p => (events || usual)(p.name, (p.from + p.to) / 2, p.allow[0], p.allow[1], row));
        fs.writeFileSync(args[0], JSON.stringify({ events: rows.length, processes: ['editors.exe x1'], rows }));
      }
      return python(script, ...args);
    },
    isRunning: async () => false, profile: what => { calls.push(`profile${what}`); return ''; },
    start: async log => { calls.push(log); return { seconds: 1 }; }, control: async () => '127.0.0.1:5000/doi-chung', request: async () => !blocked, tour: async () => ['recents'],
    open: async () => ({ id: '1', state: { loaded: true } }), edit: async ({ after: then }) => { await then({}); return { saved: true }; }, print: async () => true,
    create: async ({ kind }) => { calls.push(`tạo ${kind}`); }, closeById: async () => {}, close: async () => ({ closed: true, left: 0, seconds: 1 }),
    trace: what => { calls.push(`trace${what}`); return ''; }, block: what => { blocked = what === '-On'; calls.push(`block${what}`); return ''; },
  };
  const t = { ...fake, ...change }, code = await runNetwork({ app: dir, samples, out, profile, pack: '', idle: 15, command: [] }, t);
  const book = JSON.parse(fs.readFileSync(path.join(out, 'results.json'), 'utf8'));
  return { code, book, calls, said: said.join('\n'), usual, of: id => book.cases.find(c => c.id === `network.${id}`) };
}

test('đủ và yên: đạt, wpad được nêu riêng, hồ sơ và tường lửa được trả lại', async () => {
  const r = await go();
  assert.equal(r.code, 0, r.said);
  assert.equal(r.of('new.idle').actual.wpad, 1);
  assert.ok(r.of('new.idle').actual.seconds >= 900 && r.of('new.start').actual.seconds >= 90);
  assert.ok(r.calls.includes('block-Off') && r.calls.at(-1) === 'profile-Restore');
});

test('Chromium tự hỏi tên máy qua cổng 53: vẫn là thấy được, nhưng chỉ hỏi tên thì chưa đủ', async () => {
  const seen = data => ({ events: (name, t, at, asked, row) => name === 'control' ? [row(t, 'tcp-gui', '127.0.0.1', 5000, 9), row(t, 'dns', asked), row(t, 'udp-gui', '168.63.129.16', 53, 162), ...(data ? [row(t, 'tcp-gui', '2.3.4.5', 80, 361)] : [])] : [] });
  assert.equal((await go(seen(true))).of('outside').status, 'PASS');
  const r = await go(seen(false));
  assert.equal(r.of('outside').status, 'BLOCKED');
  assert.match(r.of('outside').reason, /Dữ liệu: không/);
});

test('gói hỏi tên gửi thẳng tới máy chủ DNS ở giai đoạn phải yên: không đạt', async () => {
  const r = await go({ events: (name, t, at, asked, row) => name === 'control' ? [row(t, 'tcp-noi', '127.0.0.1', 5000), row(t, 'dns', asked), row(t, 'udp-gui', '8.8.8.8', 53, 40), row(t, 'tcp-gui', '2.3.4.5', 80, 99)] : name === 'new.start' ? [row(t, 'udp-gui', '8.8.8.8', 53, 40)] : [] });
  assert.equal(r.of('new.start').status, 'FAIL');
  assert.equal(r.code, 1);
});

test('dò thiết bị trong mạng nội bộ khi tường lửa có quy tắc cho ứng dụng: không đạt', async () => {
  const r = await go({ events: (name, t, at, asked, row) => name === 'control' ? [row(t, 'tcp-noi', '127.0.0.1', 5000), row(t, 'dns', asked), row(t, 'dns', OUTSIDE), row(t, 'tcp-gui', '2.3.4.5', 80, 99)] : name === 'blocked' ? [row(t, 'udp-gui', '224.0.0.251', 5353, 40), row(t, 'udp-gui', '168.63.129.16', 53, 41)] : [] });
  assert.equal(r.of('lan').status, 'FAIL');
  assert.match(r.of('lan').reason, /224\.0\.0\.251/);
  assert.doesNotMatch(r.of('lan').reason, /168\./);
  assert.equal((await go()).of('lan').status, 'PASS');
});

test('nguồn đo không thấy đối chứng: không giai đoạn nào được coi là yên', async () => {
  const r = await go({ events: () => [] });
  assert.equal(r.code, 3);
  for (const id of ['trace', 'outside', 'new.start', 'new.work', 'new.idle', 'old.start']) assert.equal(r.of(id).status, 'BLOCKED', id);
});

test('không có quyền ghi sự kiện: vướng, nêu lý do, phần còn lại vẫn chạy', async () => {
  const r = await go({ change: { trace: () => 'cần quyền quản trị' } });
  assert.equal(r.code, 3);
  assert.match(r.of('trace').reason, /chưa ghi được/);
  assert.equal(r.of('offline.docx').status, 'PASS');
});

test('có thứ đi ra ở một giai đoạn: đúng giai đoạn đó sai và nêu địa chỉ', async () => {
  let normal;
  const r = await go({ events: (name, t, at, asked, row) => [...(name === 'control' ? [row(t, 'tcp-noi', '127.0.0.1', 5000), row(t, 'dns', asked), row(t, 'dns', OUTSIDE), row(t, 'tcp-gui', '2.3.4.5', 80, 99)] : []), ...(name === 'new.idle' ? [row(t, 'tcp-gui', '20.1.2.3', 443, 512), row(t, 'dns', 'update.example')] : [])] });
  assert.equal(r.code, 1, normal);
  assert.equal(r.of('new.idle').status, 'FAIL');
  assert.match(r.of('new.idle').reason, /512 byte.*20\.1\.2\.3:443.*update\.example/);
  assert.equal(r.of('new.start').status, 'PASS');
});

test('chưa làm đủ việc thì giai đoạn làm việc không được coi là yên', async () => {
  const r = await go({ change: { edit: async () => { throw new Error('không gõ được'); } } });
  assert.equal(r.of('new.work').status, 'BLOCKED');
  assert.equal(r.of('print.docx').status, 'FAIL');
  assert.equal(r.code, 1);
});

test('chặn mạng không có tác dụng: phần không có mạng vướng', async () => {
  const r = await go({ change: { request: async () => true } });
  assert.equal(r.of('block').status, 'FAIL');
  assert.equal(r.of('offline.pdf').status, 'BLOCKED');
});

test('không có máy in PDF: smoke bỏ qua, nghiệm thu thì vướng', async () => {
  assert.equal((await go({ change: { print: async () => false }, profile: 'smoke' })).of('print.docx').status, 'SKIP');
  assert.equal((await go({ change: { print: async () => false } })).of('print.docx').status, 'BLOCKED');
});

test('ứng dụng không mở khi bị chặn mạng: sai, vẫn bỏ chặn và trả hồ sơ', async () => {
  const r = await go({ change: { start: async log => { if (log === 'netlog-chan.json') throw new Error('không mở'); return { seconds: 1 }; } } });
  assert.equal(r.of('offline.start').status, 'FAIL');
  assert.equal(r.code, 1);
  assert.ok(r.calls.includes('block-Off') && r.calls.includes('profile-Restore'));
});
