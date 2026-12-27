// SPDX-License-Identifier: AGPL-3.0-only
// Tệp CSV và TSV mở ra, sửa một ô, lưu, ba vòng liền: mọi ô khác phải còn nguyên từng ký tự, và tệp giữ dấu ngăn cột, bảng mã, dấu đầu tệp của nó.
//   node tests/compat/csv.mjs <thư mục cài> <thư mục kết quả> [--only tên] [--rounds 3] [--hidden]
// Mẫu và đáp án nằm trong csv_files.py. Hộp chọn bảng mã được bấm Đồng ý như người dùng thường làm.
import fs from 'node:fs';
import path from 'node:path';
import { closeFile, goTo, python, realTools } from '../m0/app_tools.mjs';
import { Page, targets } from '../m0/cdp.mjs';

const [app, out, ...rest] = process.argv.slice(2), take = (name, or) => { const i = rest.indexOf(name); return i < 0 ? or : rest[i + 1]; }, sleep = ms => new Promise(r => setTimeout(r, ms)), J = 'main/index';
if (!out) { console.log('node tests/compat/csv.mjs <thư mục cài> <thư mục kết quả> [--only tên] [--rounds 3] [--hidden]'); process.exit(2); }
const only = take('--only', ''), rounds = +take('--rounds', 3), t = realTools({ app: path.resolve(app), out: path.resolve(out), hidden: rest.includes('--hidden'), window: '1366x768' }), folder = path.resolve(out, 'tep');
fs.mkdirSync(folder, { recursive: true });
const made = JSON.parse(python('../compat/csv_files.py', 'make', folder).out), list = made.filter(e => !only || e.name.startsWith(only));
const DIALOG = `(() => { const d = [...document.querySelectorAll('.asc-window')].filter(e => e.getClientRects().length && e.querySelector('#id-codepages-combo')).at(-1), b = d?.querySelector('.dlg-btn[result=ok], .btn.primary'); if (!b) return null; const r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`;
const LOADED = `!!(window.Asc && Asc.editor && Asc.editor.isDocumentLoadComplete)`;

async function open(file) {
  const before = new Set((await targets()).map(x => x.id)), start = Date.now(); let target, page, asked = false;
  await t.desk().run(path.join(app, 'editors.exe'), [file], out);
  while (!(target = (await targets()).find(x => !before.has(x.id) && x.type === 'page'))) { if (Date.now() - start > 45000) throw new Error('không mở được thẻ mới'); await sleep(80); }
  for (;;) {
    if (Date.now() - start > 60000) throw new Error('không nạp xong');
    try {
      page ??= await Page.open(target.id, true);
      if (await page.eval(LOADED, J)) break;
      const at = !asked && await page.eval(DIALOG, J);
      if (at) { await sleep(900); await page.shot(path.join(out, `${path.basename(file)}-hoi.png`)); await page.click(...await page.eval(DIALOG, J)); asked = true; await sleep(300); continue; }
    } catch { page?.close(); page = undefined; }
    await sleep(120);
  }
  await page.focus();
  await sleep(900);
  return { page, asked };
}

let bad = 0;
await t.start();
for (const e of list) {
  const file = path.join(folder, e.name), said = [];
  let error = '';
  try {
    for (let n = 1; n <= rounds; n++) {
      const { page, asked } = await open(file);
      if (!asked) said.push('không hỏi bảng mã');
      try {
        if (n === 1) await page.shot(path.join(out, `${e.name}.png`));
        await goTo(page, e.edit);
        await page.send('Input.insertText', { text: `lan ${n}` });
        await page.key('Enter', 'Enter', 13);
        await sleep(300);
        const s = await page.save(file);
        if (!s.saved) throw new Error(`vòng ${n}: bấm lưu mà tệp không đổi`);
        await closeFile(page);
      } finally { page.close(); }
      const r = JSON.parse(python('../compat/csv_files.py', 'check', file, e.name, String(n)).out);
      if (r.length) { error = `vòng ${n}: ${r.length} chỗ khác\n        ${r.slice(0, 14).join('\n        ')}`; break; }
    }
  } catch (x) { error = x.message.slice(0, 300); }
  bad += !!error;
  console.log(`${error ? 'KHÁC' : 'ĐẠT '}  ${e.name}  ${e.about}${error ? `: ${error}` : ''}`);
}
const closed = await t.close();
console.log(bad ? `${bad}/${list.length} tệp đổi` : `Tất cả đạt, ${rounds} vòng; đóng ứng dụng: ${closed.closed ? 'sạch' : `còn ${closed.left} tiến trình`}`);
process.exit(bad || !closed.closed ? 1 : 0);
