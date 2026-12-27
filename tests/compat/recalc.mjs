// SPDX-License-Identifier: AGPL-3.0-only
// Sửa từng ô như người dùng rồi xem mọi ô phụ thuộc có ra số đúng ngay trên màn hình, Hoàn tác và Làm lại từng bước, lưu, đọc tệp bằng trình đọc khác, mở lại.
//   node tests/compat/recalc.mjs <thư mục cài> <thư mục kết quả> [--only tên] [--hidden]
// Mẫu, các bước và đáp án nằm trong recalc_files.py.
import fs from 'node:fs';
import path from 'node:path';
import { closeFile, goTo, python, realTools } from '../m0/app_tools.mjs';
import { Page } from '../m0/cdp.mjs';

const [app, out, ...rest] = process.argv.slice(2), sleep = ms => new Promise(r => setTimeout(r, ms)), J = 'main/index', at = rest.indexOf('--only'), only = at < 0 ? '' : rest[at + 1];
if (!out) { console.log('node tests/compat/recalc.mjs <thư mục cài> <thư mục kết quả> [--only tên] [--hidden]'); process.exit(2); }
const t = realTools({ app: path.resolve(app), out: path.resolve(out), hidden: rest.includes('--hidden'), window: '1366x768' }), kept = path.resolve(out, 'mau'), folder = path.resolve(out, 'tep');
for (const d of [kept, folder]) fs.mkdirSync(d, { recursive: true });
const made = python('../compat/recalc_files.py', 'make', kept);
if (made.status) { console.log(made.err || made.out); process.exit(2); }
const list = JSON.parse(made.out).filter(b => !only || b.name.startsWith(only));

// Giá trị đang có ở những ô này, đọc thẳng từ sổ đang mở
const read = (page, cells) => page.eval(`(() => { const wb = Asc.editor.wbModel, out = {};
  for (const [s, refs] of Object.entries(${JSON.stringify(cells)})) { const ws = wb.getWorksheetByName(s); out[s] = {}; for (const r of refs) out[s][r] = ws ? ws.getRange2(r).getValueWithoutFormat() : 'mất trang'; }
  return out; })()`, J);
const same = (want, got) => typeof want === 'number' ? got !== '' && Math.abs(Number(got) - want) <= 1e-9 * Math.max(1, Math.abs(want)) : got === (want === null ? '' : want.error ?? want);
async function look(page, state, when) {
  const got = await read(page, Object.fromEntries(Object.entries(state).map(([s, c]) => [s, Object.keys(c)]))), bad = [];
  for (const [s, cells] of Object.entries(state)) for (const [r, want] of Object.entries(cells)) if (!same(want, got[s][r])) bad.push(`${s}!${r} hiện ${JSON.stringify(got[s][r])}, phải là ${JSON.stringify(want?.error ?? want)}`);
  if (bad.length) throw new Error(`${when}: ${bad.length} ô sai\n        ${bad.slice(0, 12).join('\n        ')}`);
}
async function open(file) {
  const o = await t.open(file);
  if (!o.state?.loaded) throw new Error('không mở được');
  const page = await Page.open(o.id, true);
  await page.focus();
  await sleep(1200);
  return page;
}

let bad = 0;
await t.start();
for (const b of list) {
  const file = path.join(folder, b.name), counts = b.states.map(s => Object.values(s).reduce((n, c) => n + Object.keys(c).length, 0));
  fs.copyFileSync(path.join(kept, b.name), file);
  let error = '', slow = 0;
  try {
    let page = await open(file);
    try {
      await look(page, b.states[0], 'vừa mở');
      for (const [i, s] of b.steps.entries()) {
        await goTo(page, `'${s.sheet}'!${s.cell}`);
        await page.send('Input.insertText', { text: s.text });
        const begin = Date.now();
        await page.key('Enter', 'Enter', 13);
        await sleep(200);
        await look(page, b.states[i + 1], `sau bước ${i + 1} (${s.about}: ${s.sheet}!${s.cell} = ${s.text})`);
        slow = Math.max(slow, Date.now() - begin - 200);
      }
      await page.shot(path.join(out, `${b.name}.png`));
      for (let i = b.steps.length - 1; i >= 0; i--) { await page.key('z', 'KeyZ', 90, 2); await sleep(250); await look(page, b.states[i], `hoàn tác bước ${i + 1}`); }
      for (let i = 0; i < b.steps.length; i++) { await page.key('y', 'KeyY', 89, 2); await sleep(250); await look(page, b.states[i + 1], `làm lại bước ${i + 1}`); }
      const s = await page.save(file);
      if (!s.saved) throw new Error('bấm lưu mà tệp không đổi');
      await closeFile(page);
    } finally { page.close(); }
    const r = JSON.parse(python('../compat/recalc_files.py', 'check', file, b.name, String(b.steps.length), path.join(kept, b.name)).out);
    if (r.length) throw new Error(`trong tệp đã lưu: ${r.length} chỗ khác\n        ${r.slice(0, 12).join('\n        ')}`);
    page = await open(file);
    try { await look(page, b.states.at(-1), 'mở lại'); await closeFile(page); } finally { page.close(); }
  } catch (e) { error = e.message; }
  bad += !!error;
  console.log(`${error ? 'SAI ' : 'ĐẠT '}  ${b.name}  ${b.about}: ${b.steps.length} bước, ${counts[0]} ô mỗi bước${error ? `: ${error}` : `, chậm nhất ${slow} ms`}`);
}
const closed = await t.close();
console.log(bad ? `${bad}/${list.length} sổ sai` : `Tất cả đạt; đóng ứng dụng: ${closed.closed ? 'sạch' : `còn ${closed.left} tiến trình`}`);
process.exit(bad || !closed.closed ? 1 : 0);
