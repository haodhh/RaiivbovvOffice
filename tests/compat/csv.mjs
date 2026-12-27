// SPDX-License-Identifier: AGPL-3.0-only
// Tệp CSV và TSV mở ra, sửa một ô, lưu, ba vòng liền: mọi ô khác phải còn nguyên từng ký tự, và tệp giữ dấu ngăn cột, bảng mã, dấu đầu tệp, kiểu xuống dòng của nó.
// Rồi gõ chữ mà bảng mã của tệp không ghi được: phải hỏi trước, bấm Hủy thì tệp còn nguyên, lưu bản UTF-8 riêng thì đủ chữ.
//   node tests/compat/csv.mjs <thư mục cài> <thư mục kết quả> [--only tên,tên] [--rounds 3] [--hidden]
// Mẫu và đáp án nằm trong csv_files.py. Hộp chọn bảng mã được bấm Đồng ý như người dùng thường làm.
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { closeFile, goTo, python, realTools } from '../m0/app_tools.mjs';
import { Page, targets } from '../m0/cdp.mjs';

const [app, out, ...rest] = process.argv.slice(2), take = (name, or) => { const i = rest.indexOf(name); return i < 0 ? or : rest[i + 1]; }, sleep = ms => new Promise(r => setTimeout(r, ms)), J = 'main/index';
if (!out) { console.log('node tests/compat/csv.mjs <thư mục cài> <thư mục kết quả> [--only tên,tên] [--rounds 3] [--hidden]'); process.exit(2); }
const only = take('--only', ''), rounds = +take('--rounds', 3), t = realTools({ app: path.resolve(app), out: path.resolve(out), hidden: rest.includes('--hidden'), window: '1366x768' }), folder = path.resolve(out, 'tep');
fs.mkdirSync(folder, { recursive: true });
const made = JSON.parse(python('../compat/csv_files.py', 'make', folder).out), wanted = name => !only || only.split(',').some(x => name.startsWith(x)), list = made.filter(e => wanted(e.name)), hash = f => crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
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
// Hộp hỏi trước khi mất chữ: nội dung và chỗ bấm từng nút. Không có hộp nào thì null
const question = page => page.eval(`(() => { const d = [...document.querySelectorAll('.asc-window')].filter(e => e.getClientRects().length && e.querySelector('.dlg-btn')).at(-1); if (!d) return null;
  return { text: d.innerText.replace(/\\s+/g, ' ').trim(), buttons: Object.fromEntries([...d.querySelectorAll('.dlg-btn')].map(b => { const r = b.getBoundingClientRect(); return [b.getAttribute('result'), [r.x + r.width / 2, r.y + r.height / 2]]; })) }; })()`, J);
const type = async (page, cell, text) => { await goTo(page, cell); await page.send('Input.insertText', { text }); await page.key('Enter', 'Enter', 13); await sleep(300); };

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
        await type(page, e.edit, `lan ${n}`);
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

// Bảng giá của máy tính tiền Séc, người dùng gõ thêm tên hàng tiếng Việt. Ghi thẳng thì mọi chữ ấy thành dấu hỏi mà không ai biết
if (wanted('sklad.csv')) {
  const file = path.join(folder, 'bang-gia.csv'), copy = path.join(folder, 'bản UTF-8.csv'), said = 'Trà sữa đá';
  const fresh = path.resolve(out, 'goc');
  let error = '', page;
  try {
    fs.mkdirSync(fresh, { recursive: true });
    const source = python('../compat/csv_files.py', 'make', fresh);
    fs.copyFileSync(path.join(fresh, 'sklad.csv'), file);
    const first = hash(file);
    if (source.status) throw new Error(source.err);
    ({ page } = await open(file));
    const save = () => page.key('s', 'KeyS', 83, 2), ask = async () => { for (const start = Date.now(); Date.now() - start < 6000; await sleep(150)) { const q = await question(page); if (q) return q; } return null; };
    await type(page, 'H1', said);
    await save();
    let q = await ask();
    if (!q) throw new Error(hash(file) === first ? 'không hỏi gì, cũng không lưu' : 'lưu luôn mà không hỏi, chữ Việt mất');
    await page.shot(path.join(out, 'hoi-truoc-khi-mat-chu.png'));
    const missing = ['à', 'ữ'].filter(c => !q.text.includes(c));    // đ và á thì Windows-1250 có
    if (missing.length || !/1250|Windows/i.test(q.text) || !q.buttons.cancel || !q.buttons.ok) throw new Error(`hộp hỏi không nói rõ: ${q.text}`);
    await page.click(...q.buttons.cancel);
    await sleep(800);
    if (hash(file) !== first) throw new Error('bấm Hủy mà tệp vẫn bị ghi');
    if (!await page.eval('Asc.editor.asc_isDocumentModified()', J)) throw new Error('bấm Hủy rồi mà ứng dụng coi như đã lưu');
    await save();
    q = await ask();
    if (!q) throw new Error('lần lưu thứ hai không hỏi nữa');
    await page.click(...q.buttons.ok);
    await t.pickFile(copy, 'hộp Lưu bản UTF-8', { textOnly: true });
    await sleep(800);
    if (hash(file) !== first) throw new Error('lưu bản riêng mà tệp cũ bị đổi');
    let r = JSON.parse(python('../compat/csv_files.py', 'copy', copy, 'sklad.csv', said).out);
    if (r.length) throw new Error(`bản UTF-8: ${r.join('; ')}`);
    // Từ đây đang làm việc trên bản riêng: lưu tiếp thì không hỏi, và ghi vào bản đó
    await type(page, 'H1', `${said} 2`);
    const again = await page.save(copy);
    if (!again.saved || await question(page)) throw new Error('lưu tiếp vào bản UTF-8 không được, hoặc vẫn hỏi');
    r = JSON.parse(python('../compat/csv_files.py', 'copy', copy, 'sklad.csv', `${said} 2`).out);
    if (r.length || hash(file) !== first) throw new Error(`lưu tiếp: ${r.join('; ') || 'tệp cũ bị đổi'}`);
    await closeFile(page);
  } catch (x) { error = x.message.slice(0, 400); await page?.shot(path.join(out, 'hoi-truoc-khi-mat-chu-loi.png')).catch(() => {}); }
  page?.close();
  bad += !!error;
  console.log(`${error ? 'SAI ' : 'ĐẠT '}  chữ không ghi được vào bảng mã của tệp: hỏi trước, Hủy giữ nguyên tệp, bản UTF-8 riêng đủ chữ${error ? `: ${error}` : ''}`);
}
const closed = await t.close();
console.log(bad ? `${bad} mục SAI` : `Tất cả đạt, ${rounds} vòng; đóng ứng dụng: ${closed.closed ? 'sạch' : `còn ${closed.left} tiến trình`}`);
process.exit(bad || !closed.closed ? 1 : 0);
