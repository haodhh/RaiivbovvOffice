// SPDX-License-Identifier: AGPL-3.0-only
// Mẫu tài liệu: trang Mẫu hiện đủ, đúng thứ tự, có ảnh; tạo tài liệu mới từ mẫu của từng loại rồi lưu; tệp mẫu không đổi; ứng dụng tự tính ra đúng mọi công thức; đọc số tiền;
// sửa số trong từng bảng tính mẫu như người dùng thì mọi ô tính ra đúng, ô khác không đổi, tệp lưu ra và trang in cũng vậy.
//   node tests/m0/templates.mjs <thư mục cài> <thư mục kết quả> [--hidden] [--only trang,mau,tinh,<mã mẫu>]
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { closeFile, goTo, homePage, python, realTools } from './app_tools.mjs';
import { Page, targets } from './cdp.mjs';
import { differences, everyCell } from './compare.mjs';

const [app, out, ...rest] = process.argv.slice(2), sleep = ms => new Promise(r => setTimeout(r, ms)), J = 'main/index', KIND = { docx: 'word', xlsx: 'cell', pptx: 'slide' }, TAB = { docx: 0, xlsx: 1, pptx: 2 };
if (!out) { console.log('node tests/m0/templates.mjs <thư mục cài> <thư mục kết quả> [--hidden] [--only trang,mau,tinh,<mã mẫu>]'); process.exit(2); }
const folder = path.resolve(out), t = realTools({ app: path.resolve(app), out: folder, hidden: rest.includes('--hidden'), window: '1366x768' }), data = path.join(folder, 'so'), edited = path.join(folder, 'sua'), printed = path.join(folder, 'in');
for (const d of [data, edited, printed]) fs.mkdirSync(d, { recursive: true });
const at = rest.indexOf('--only'), only = at < 0 ? [] : rest[at + 1].split(','), want = (...names) => !only.length || names.some(n => only.includes(n));
const ask = (...a) => { const r = python('template_files.py', ...a); if (r.status) throw new Error(r.err || r.out); return JSON.parse(r.out); };
const list = ask('list'), sheets = ask('sheets', data), money = ask('money', data), cases = ask('scenarios', edited), root = path.join(path.resolve(app), 'converter', 'templates'), hash = f => crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
let bad = 0;
async function step(what, work) {
  let why = '';
  try { why = await work() || ''; } catch (e) { why = e.message.slice(0, 500); }
  bad += !!why;
  console.log(`${why ? 'SAI ' : 'ĐẠT '}  ${what}${why ? `: ${why}` : ''}`);
}
const some = wrong => wrong.length ? `${wrong.length} ô sai\n        ${wrong.slice(0, 8).join('\n        ')}` : '';
async function open(file) {
  const o = await t.open(file);
  if (!o.state?.loaded) throw new Error('không mở được');
  const page = await Page.open(o.id, true);
  await page.focus();
  await sleep(900);
  return page;
}
// So mọi ô của một sổ với đáp án, đọc thẳng từ sổ đang mở: cả ô phải để trống lẫn ô thừa
async function values(file, cells, picture) {
  const page = await open(file);
  try {
    if (picture) await page.shot(picture);
    const wrong = differences(cells, await page.eval(everyCell(Object.keys(cells)), J));
    await closeFile(page);
    return some(wrong);
  } finally { page.close(); }
}

// Người dùng sửa mẫu. Gõ số và ngày theo đúng vùng ứng dụng đang dùng
async function scenario(c) {
  const file = path.join(edited, `${c.id}.xlsx`);
  let page = await open(file), when = 'vừa mở';
  try {
    const region = await page.eval(`(() => { const c = AscCommon.g_oDefaultCultureInfo; return { point: c.NumberDecimalSeparator, sign: c.DateSeparator || '/', order: c.ShortDatePattern }; })()`, J);
    const typed = v => typeof v === 'number' ? String(v).replace('.', region.point) : v.percent !== undefined ? `${typed(v.percent)}%` : v.date ? region.order.split('').map(n => { const [y, m, d] = v.date.split('-'); return { 0: d, 1: d, 2: m, 3: m, 4: y, 5: y }[n]; }).join(region.sign) : v;
    const look = () => page.eval(everyCell(), J), address = (s, r) => `'${s}'!${r}`;
    const boxes = () => page.eval(`[...document.querySelectorAll('.asc-window')].filter(e => e.getClientRects().length).map(e => e.innerText.replace(/\\s+/g, ' ').trim()).join(' | ')`, J);
    let before = await look();
    for (const [i, s] of c.steps.entries()) {
      when = `bước ${i + 1}, ${s.about}`;
      const touched = new Set();
      for (const [how, sheet, ref, value] of s.do) {
        if (how === 'paste') await page.eval(`(() => { const w = Asc.editor.wbModel.getWorksheetByName(${JSON.stringify(sheet)}); w.getRange2(${JSON.stringify(ref)}).setValue(${JSON.stringify(String(value))}); return 1; })()`, J);
        else {
          await goTo(page, address(sheet, ref));
          if (how === 'clear') await page.key('Delete', 'Delete', 46);
          else { await page.send('Input.insertText', { text: typed(value) }); await page.key('Enter', 'Enter', 13); }
        }
        await sleep(how === 'refused' ? 600 : 150);
        const said = await boxes();
        if (how === 'refused') {
          if (!said) throw new Error(`gõ ${typed(value)} vào ${ref} mà không bị từ chối`);
          await page.shot(path.join(folder, `${c.id}-tu-choi-${i + 1}.png`));
          for (let n = 0; n < 4 && await boxes(); n++) { await page.key('Escape', 'Escape', 27); await sleep(300); }
          await page.key('Escape', 'Escape', 27);
          await sleep(200);
        } else if (said) throw new Error(`gõ ${JSON.stringify(value)} vào ${ref} thì hiện hộp: ${said.slice(0, 200)}`);
        if (how !== 'refused') { const [a, b = a] = ref.split(':'), n = x => [x.match(/[A-Z]+/)[0].split('').reduce((v, l) => v * 26 + l.charCodeAt(0) - 64, 0), +x.match(/\d+/)[0]], [c1, r1] = n(a), [c2, r2] = n(b), name = k => { let o = ''; while (k) { const m = (k - 1) % 26; o = String.fromCharCode(65 + m) + o; k = (k - 1 - m) / 26; } return o; }; for (let x = c1; x <= c2; x++) for (let y = r1; y <= r2; y++) touched.add(`${sheet}!${name(x)}${y}`); }
      }
      await sleep(300);
      const now = await look(), wrong = [];
      for (const [sheet, cells] of Object.entries(s.want)) for (const x of differences({ [sheet]: cells }, { [sheet]: now[sheet] && Object.fromEntries(Object.entries(now[sheet]).filter(([r]) => r in cells)) })) wrong.push(x);
      // Ô nào đổi mà không phải ô vừa sửa, cũng không phải ô tính, là dữ liệu bị làm hỏng
      for (const sheet of new Set([...Object.keys(before), ...Object.keys(now)])) {
        if (c.free.includes(sheet)) continue;
        for (const r of new Set([...Object.keys(before[sheet] || {}), ...Object.keys(now[sheet] || {})])) {
          const was = before[sheet]?.[r] ?? '', is = now[sheet]?.[r] ?? '';
          if (was !== is && !(r in (s.want[sheet] || {})) && !touched.has(`${sheet}!${r}`)) wrong.push(`${sheet}!${r} tự đổi từ ${JSON.stringify(was)} thành ${JSON.stringify(is)}`);
        }
      }
      if (wrong.length) { await page.shot(path.join(folder, `${c.id}-sai.png`)); throw new Error(some(wrong)); }
      before = now;
    }
    when = 'sau khi lưu';
    await page.shot(path.join(folder, `${c.id}-sua-xong.png`));
    const saved = await page.save(file);
    if (!saved.saved) throw new Error('bấm lưu mà tệp không đổi');
    await closeFile(page);
    page.close();
    const wrong = ask('saved', file, c.id);
    if (wrong.length) throw new Error(`trong tệp, đọc bằng trình khác: ${wrong.length} ô sai\n        ${wrong.slice(0, 8).join('\n        ')}`);
    when = 'mở lại';
    page = await open(file);
    const again = differences(before, await page.eval(everyCell(), J));
    if (again.length) throw new Error(some(again));
    await closeFile(page);
    return '';
  } catch (e) { return `${when}: ${e.message}`; }
  finally { page.close(); }
}

// Bảng chấm công các tháng dài ngắn, qua bộ chuyển ra PDF: không cần mở ứng dụng
if (want('in', 'vi-cham-cong')) for (const m of ask('months', path.resolve(app), printed)) await step(`trang in của bảng chấm công, ${m.case}: ${m.want.join(' / ')}`, () => m.got && m.want.every((v, i) => m.got[i] === v) ? '' : `trang in ra ${JSON.stringify(m.got)}${m.said ? `, ${m.said}` : ''}`);

await t.start();
try {
  let home;
  const show = async () => { home = await homePage(); await home.click(...await home.eval(`(() => { const r = document.querySelector('.tool-menu a[action="templates"]').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`)); await sleep(1200); };
  const items = () => home.eval(`[...document.querySelectorAll('#idx-templates .item')].map(e => ({ name: e.querySelector('.title').textContent.trim(), kind: e.dataset.type, picture: !!e.querySelector('.box img') }))`);
  if (want('trang', 'mau')) await show();
  if (want('trang')) await step(`trang Mẫu có đủ ${list.length} mẫu tiếng Việt, đúng thứ tự`, async () => {
    let seen = []; for (const end = Date.now() + 20000; Date.now() < end && seen.length < list.length; await sleep(400)) seen = await items();
    for (const k of Object.keys(KIND)) { const got = seen.filter(x => x.kind === KIND[k]).map(x => x.name).join(', '), want = list.filter(x => x.kind === k).map(x => x.name).join(', '); if (got !== want) return `${k}: thấy ${got || 'không có gì'}; phải là ${want}`; }
    return seen.length === list.length ? '' : `thấy ${seen.length} mẫu`;
  });
  if (want('trang')) await step('mẫu nào cũng có ảnh xem trước', async () => {
    let left = []; for (const end = Date.now() + 90000; Date.now() < end; await sleep(700)) { left = (await items()).filter(x => !x.picture); if (!left.length) break; }
    await home.shot(path.join(folder, 'trang-mau.png'));
    return left.length ? `chưa có ảnh: ${left.map(x => x.name).join(', ')}` : '';
  });
  if (want('mau')) for (const [kind, name, expect] of [['docx', 'Công văn', 'Nơi nhận:'], ['xlsx', 'Báo giá', 'BẢNG BÁO GIÁ'], ['pptx', 'Giới thiệu công ty', 'Những con số']]) {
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
  home?.close();
  for (const s of sheets) if (want('tinh', s.id)) await step(`${s.name}: ứng dụng tự tính ra đúng ${s.formulas} công thức, không có ô thừa`, () => values(path.join(data, `${s.id}.xlsx`), s.cells, path.join(folder, `${s.id}.png`)));
  if (want('tinh')) await step(`đọc ${money.amounts.length} số tiền thành chữ`, () => values(path.join(data, 'doc-so.xlsx'), money.cells));
  for (const c of cases) if (want('sua', c.id)) await step(`${c.name}, ${c.about}: ${c.steps.length} bước, ${c.steps.reduce((n, s) => n + s.do.length, 0)} lần sửa, lưu, mở lại`, () => scenario(c));
} finally {
  const closed = await t.close();
  console.log(bad ? `${bad} mục SAI` : `Tất cả đạt; đóng ứng dụng: ${closed.closed ? 'sạch' : `còn ${closed.left} tiến trình`}`);
  process.exitCode = bad || !closed.closed ? 1 : 0;
}
