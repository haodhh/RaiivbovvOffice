// SPDX-License-Identifier: AGPL-3.0-only
// Mẫu tài liệu: trang Mẫu hiện đủ, đúng thứ tự, có ảnh; tạo tài liệu mới từ mẫu của từng loại rồi lưu; tệp mẫu không đổi; ứng dụng tự tính ra đúng mọi công thức; đọc số tiền.
//   node tests/m0/templates.mjs <thư mục cài> <thư mục kết quả> [--hidden]
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { closeFile, homePage, python, realTools } from './app_tools.mjs';
import { Page, targets } from './cdp.mjs';

const [app, out, ...rest] = process.argv.slice(2), sleep = ms => new Promise(r => setTimeout(r, ms)), J = 'main/index', KIND = { docx: 'word', xlsx: 'cell', pptx: 'slide' }, TAB = { docx: 0, xlsx: 1, pptx: 2 };
if (!out) { console.log('node tests/m0/templates.mjs <thư mục cài> <thư mục kết quả> [--hidden]'); process.exit(2); }
const folder = path.resolve(out), t = realTools({ app: path.resolve(app), out: folder, hidden: rest.includes('--hidden'), window: '1366x768' }), data = path.join(folder, 'so');
fs.mkdirSync(data, { recursive: true });
const ask = (...a) => { const r = python('template_files.py', ...a); if (r.status) throw new Error(r.err || r.out); return JSON.parse(r.out); };
const list = ask('list'), sheets = ask('sheets', data), money = ask('money', data), root = path.join(path.resolve(app), 'converter', 'templates'), hash = f => crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
let bad = 0;
async function step(what, work) {
  let why = '';
  try { why = await work() || ''; } catch (e) { why = e.message.slice(0, 500); }
  bad += !!why;
  console.log(`${why ? 'SAI ' : 'ĐẠT '}  ${what}${why ? `: ${why}` : ''}`);
}
// Mọi ô của một sổ, đọc thẳng từ sổ đang mở. Ngày so theo số ngày
async function values(file, cells, picture) {
  const o = await t.open(file);
  if (!o.state?.loaded) throw new Error('không mở được');
  const page = await Page.open(o.id, true);
  try {
    await sleep(900);
    if (picture) await page.shot(picture);
    const got = await page.eval(`(() => { const wb = Asc.editor.wbModel, out = {}; for (const [s, refs] of Object.entries(${JSON.stringify(Object.fromEntries(Object.entries(cells).map(([s, c]) => [s, Object.keys(c)])))})) { const w = wb.getWorksheetByName(s); out[s] = refs.map(r => w ? w.getRange2(r).getValueWithoutFormat() : 'mất trang'); } return out; })()`, J), wrong = [];
    for (const [s, c] of Object.entries(cells)) Object.entries(c).forEach(([r, want], i) => { const v = got[s][i]; if (typeof want === 'number' ? v === '' || Math.abs(Number(v) - want) > 1e-6 * Math.max(1, Math.abs(want)) : v !== want) wrong.push(`${s}!${r} ra ${JSON.stringify(v)}, phải là ${JSON.stringify(want)}`); });
    await closeFile(page);
    return wrong.length ? `${wrong.length} ô sai\n        ${wrong.slice(0, 8).join('\n        ')}` : '';
  } finally { page.close(); }
}

await t.start();
try {
  let home;
  const open = async () => { home = await homePage(); await home.click(...await home.eval(`(() => { const r = document.querySelector('.tool-menu a[action="templates"]').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`)); await sleep(1200); };
  const items = () => home.eval(`[...document.querySelectorAll('#idx-templates .item')].map(e => ({ name: e.querySelector('.title').textContent.trim(), kind: e.dataset.type, picture: !!e.querySelector('.box img') }))`);
  await open();
  await step(`trang Mẫu có đủ ${list.length} mẫu tiếng Việt, đúng thứ tự`, async () => {
    let seen = []; for (const end = Date.now() + 20000; Date.now() < end && seen.length < list.length; await sleep(400)) seen = await items();
    for (const k of Object.keys(KIND)) { const got = seen.filter(x => x.kind === KIND[k]).map(x => x.name).join(', '), want = list.filter(x => x.kind === k).map(x => x.name).join(', '); if (got !== want) return `${k}: thấy ${got || 'không có gì'}; phải là ${want}`; }
    return seen.length === list.length ? '' : `thấy ${seen.length} mẫu`;
  });
  await step('mẫu nào cũng có ảnh xem trước', async () => {
    let left = []; for (const end = Date.now() + 90000; Date.now() < end; await sleep(700)) { left = (await items()).filter(x => !x.picture); if (!left.length) break; }
    await home.shot(path.join(folder, 'trang-mau.png'));
    return left.length ? `chưa có ảnh: ${left.map(x => x.name).join(', ')}` : '';
  });
  for (const [kind, name, expect] of [['docx', 'Công văn', 'Nơi nhận:'], ['xlsx', 'Báo giá', 'BẢNG BÁO GIÁ'], ['pptx', 'Giới thiệu công ty', 'Những con số']]) {
    await step(`tạo ${name} từ mẫu, lưu ra: tệp thường, đủ chữ, mẫu không đổi`, async () => {
      const entry = list.find(x => x.name === name), source = path.join(root, entry.path), before = new Set((await targets()).map(x => x.id)), saved = path.join(folder, `${name}.${kind}`);
      await home.click(...await home.eval(`(() => { const r = document.querySelectorAll('#idx-nav-templates .nav-item')[${TAB[kind]}].getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`));
      await sleep(600);
      await home.click(...await home.eval(`(() => { const e = [...document.querySelectorAll('#idx-templates .item')].find(e => e.querySelector('.title').textContent.trim() === ${JSON.stringify(name)}); e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`));
      let target; for (const start = Date.now(); !(target = (await targets()).find(x => !before.has(x.id) && x.type === 'page')); await sleep(150)) if (Date.now() - start > 30000) throw new Error('bấm mẫu mà không có tài liệu mới');
      const page = await Page.open(target.id, true);
      try {
        for (const start = Date.now(); !(await page.eval('!!(window.Asc && Asc.editor && Asc.editor.isDocumentLoadComplete)', J).catch(() => false)); await sleep(200)) if (Date.now() - start > 40000) throw new Error('tài liệu mới không nạp xong');
        await page.focus(); await sleep(900);
        await page.shot(path.join(folder, `${name}.png`));
        await page.key('s', 'KeyS', 83, 2);
        await t.pickFile(saved, 'hộp Lưu');
        await closeFile(page);
      } finally { page.close(); }
      const r = ask('read', saved);
      return r.template ? 'tệp lưu ra vẫn là mẫu' : !r.text.includes(expect) ? `tệp lưu ra thiếu "${expect}"` : hash(source) !== entry.sha256 ? 'tệp mẫu đã bị đổi' : '';
    });
  }
  home.close();
  for (const s of sheets) await step(`${s.name}: ứng dụng tự tính ra đúng ${Object.values(s.cells).reduce((n, c) => n + Object.keys(c).length, 0)} ô`, () => values(path.join(data, `${s.id}.xlsx`), s.cells, path.join(folder, `${s.id}.png`)));
  await step(`đọc ${money.amounts.length} số tiền thành chữ`, () => values(path.join(data, 'doc-so.xlsx'), money.cells));
} finally {
  const closed = await t.close();
  console.log(bad ? `${bad} mục SAI` : `Tất cả đạt; đóng ứng dụng: ${closed.closed ? 'sạch' : `còn ${closed.left} tiến trình`}`);
  process.exitCode = bad || !closed.closed ? 1 : 0;
}
