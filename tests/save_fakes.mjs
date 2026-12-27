// SPDX-License-Identifier: AGPL-3.0-only
// Ứng dụng giả, ổ đĩa giả và bộ gây sự cố giả cho các bài kiểm của bộ thử lưu. Chạy không cần Office.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after } from 'node:test';
import { catalog, python } from './m0/app_tools.mjs';
import { runSave } from './m0/save_suite.mjs';

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'rbv-luu-'));
after(() => fs.rmSync(root, { recursive: true, force: true }));
const json = value => ({ status: 0, out: JSON.stringify(value) + '\n', err: '', timedOut: false }), plans = new Map();
let turn = 0;

// Tài liệu giả là các dòng chữ: dòng đầu cho biết đọc được, sau đó là một bảng, một công thức, một ảnh
const SAMPLE = 'mẫu\nbảng 3x2\n=SUM(D2:D30)\nảnh chữ ký\n';
// save(tệp, nội dung mới, sự cố đang có) là cách ứng dụng giả ghi tệp, trả về [đã lưu chưa, thông báo]
// watch: ứng dụng có để ý tệp bị nơi khác sửa không. hit, denied, held, crash: bộ gây sự cố có làm được việc của nó không
export async function go({ save, disk = true, profile = 'qualification', watch = true, offer = 'dùng chung (2).docx', hit = () => true, denied = '', held = '', crashed = true }) {
  const dir = path.join(root, String(++turn)), samples = path.join(dir, 'mau'), out = path.join(dir, 'ra');
  fs.mkdirSync(samples, { recursive: true });
  for (const f of Object.values(catalog.samples)) fs.writeFileSync(path.join(samples, f), SAMPLE);
  const temp = path.join(dir, 'tam');
  fs.mkdirSync(temp);
  const said = [], calls = [];
  let fault = '', crash = false, waits = 0, mount;
  const t = {
    say: x => said.push(x), catalog: { ...catalog, save_rounds: catalog.save_rounds }, sleep: async () => {}, isRunning: async () => false, start: async () => { fault = ''; return { seconds: 1 }; }, close: async () => ({ closed: true, left: 0 }),
    python: (script, ...args) => script === 'manifest.py' ? json({ status: 'PASS', commit: 'a'.repeat(40) }) : script === 'doc_has.py' ? json((({ file, base, typed }) => { const lines = f => fs.readFileSync(f, 'utf8').split('\n').filter(x => x && !typed.includes(x)), text = fs.readFileSync(file, 'utf8'), a = lines(base), b = lines(file); return { readable: text.startsWith('mẫu'), reason: text.startsWith('mẫu') ? null : 'không đọc được', missing: typed.filter(m => !text.split('\n').includes(m)), changed: [...a.filter(x => !b.includes(x)).map(x => `mất ${x}`), ...b.filter(x => !a.includes(x)).map(x => `thừa ${x}`)] }; })(JSON.parse(fs.readFileSync(args[1], 'utf8')))) : script === 'report.py' && args[0] === 'plan' ? plans.get(args.join()) || (plans.set(args.join(), python(script, ...args)), plans.get(args.join())) : python(script, ...args),
    faults: async () => {}, endFaults: () => {}, temp, room: volume => fs.existsSync(path.join(volume, 'day.bin')) ? 0 : 1 << 24, deny: (_, on) => { if (on && denied) return denied; fault = on ? 'folder' : ''; return ''; }, gone: async () => { crash = false; fault = ''; },
    async fault(c) {
      calls.push(c.do);
      if (c.do === 'disk') { if (!disk) throw new Error('cần quyền quản trị'); fs.mkdirSync(mount = c.mount, { recursive: true }); return {}; }
      // Rút ổ là cả thư mục biến mất, cắm lại thì hiện ra như cũ
      if (c.do === 'detach' && fs.existsSync(mount)) fs.renameSync(mount, `${mount} đã rút`); else if (c.do === 'attach') fs.renameSync(`${mount} đã rút`, mount);
      if (c.do === 'hold' && held) throw new Error(held);
      if (c.do === 'hold') fault = 'write'; else if (c.do === 'converter') fault = 'converter'; else if (c.do === 'crash') { crash = true; fault = crashed ? 'crash' : ''; } else if (c.do === 'detach') fault = 'gone'; else if (c.do !== 'attach' && c.do !== 'wait') fault = '';
      if (c.do === 'attach') fault = '';
      if (c.do === 'wait') { const was = fault; fault = ''; const real = was === 'converter' ? hit(++waits) : !!was; return { killed: real ? 1 : 0, at: 5, seen: true }; }
      return {};
    },
    async edit(file) {
      let text = fs.readFileSync(file, 'utf8'), seen = text, elsewhere = false, state = { said: 'saved', alert: '', open: true };
      const put = async () => {
        elsewhere = watch && fs.existsSync(file) && fs.readFileSync(file, 'utf8') !== seen;
        if (elsewhere) return;
        const [ok, alert] = await save(file, text, fs.existsSync(path.join(path.dirname(file), 'day.bin')) ? 'full' : fault === 'converter' && !hit(waits + 1) ? '' : fault, temp); state = { said: ok ? 'saved' : 'unsaved', alert, open: true };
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
export const honest = (file, text, fault) => { if (['write', 'converter', 'full', 'gone', 'crash'].includes(fault)) return [false, 'Chưa lưu được']; fs.writeFileSync(file, text); return [true, '']; };

