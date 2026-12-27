// SPDX-License-Identifier: AGPL-3.0-only
// Sắp xếp nhiều khóa, lọc, sửa và xóa khi đang lọc, kéo điền, loại trùng, nhóm dòng, ô khóa trên một bảng 60 dòng hàng. Sau mỗi bước mã, tên, giá, công thức, màu của
// từng dòng phải còn đi với nhau, rồi tệp lưu ra được đọc lại bằng trình đọc khác.
//   node tests/compat/table_ops.mjs <thư mục cài> <thư mục kết quả> [--hidden]
// Dữ liệu và phép so tệp nằm trong table_files.py.
import fs from 'node:fs';
import path from 'node:path';
import { closeFile, goTo, python, realTools } from '../m0/app_tools.mjs';
import { Page } from '../m0/cdp.mjs';

const [app, out, ...rest] = process.argv.slice(2), sleep = ms => new Promise(r => setTimeout(r, ms)), J = 'main/index';
if (!out) { console.log('node tests/compat/table_ops.mjs <thư mục cài> <thư mục kết quả> [--hidden]'); process.exit(2); }
const folder = path.resolve(out), file = path.join(folder, 'kho.xlsx'), t = realTools({ app: path.resolve(app), out: folder, hidden: rest.includes('--hidden'), window: '1366x768' });
fs.mkdirSync(folder, { recursive: true });
const made = python('../compat/table_files.py', 'make', file);
if (made.status) { console.log(made.err || made.out); process.exit(2); }
const list = JSON.parse(made.out), goods = Object.fromEntries(list.map(g => [g.code, g])), LAST = list.length + 1, order = new Intl.Collator('vi');
// Điều phải thấy: thứ tự dòng (mã, số lượng, có tô nền), dòng nào ẩn, mức nhóm của dòng
let rows = list.map(g => ({ code: g.code, count: g.count, tint: g.tint })), hidden = new Set(), levels = {}, foot = LAST + 2, bad = 0, page;
const copy = () => JSON.stringify([rows, [...hidden], levels, foot]), back = s => { let h; [rows, h, levels, foot] = JSON.parse(s); hidden = new Set(h); };

const run = js => page.eval(`(() => { const api = Asc.editor, wb = api.wbModel, view = api.wb, w = view.getWorksheet(), select = a => w.setSelection(new Asc.Range(...a)); ${js} })()`, J);
const totals = () => { const sum = f => rows.reduce((n, r) => n + f(r), 0), price = r => goods[r.code].price; return { D: sum(r => r.count ?? 0), E: rows.reduce((n, r, i) => n + (hidden.has(i + 2) ? 0 : r.count ?? 0), 0), F: sum(r => (r.count ?? 0) * price(r)), G: sum(r => goods[r.code].group === 'Đồ uống' ? (r.count ?? 0) * price(r) : 0), C: rows.length }; };
async function look() {
  const seen = await run(`const s = wb.getWorksheetByName('Kho'), out = []; for (let r = 1; r < ${LAST}; r++) { const row = { hidden: s.getRowHidden(r), v: [] }; for (let c = 0; c < 8; c++) row.v.push(s.getCell3(r, c).getValueWithoutFormat());
    row.f = s.getCell3(r, 5).getFormula(); const fill = s.getCell3(r, 0).getFillColor(); row.tint = !!fill && fill.getRgb() === 0xFFF2CC; out.push(row); }
    return { rows: out, foot: ['C', 'D', 'E', 'F', 'G'].map(c => s.getRange2(c + ${foot}).getValueWithoutFormat()) };`);
  const wrong = [];
  for (const [i, r] of rows.entries()) {
    const g = goods[r.code], at = i + 2, x = seen.rows[i], want = [r.code, g.name, g.group, r.count === null ? '' : String(r.count), String(g.price), String((r.count ?? 0) * g.price), null, g.store];
    const no = want.findIndex((v, c) => v !== null && x.v[c] !== v);
    if (no >= 0) wrong.push(`dòng ${at}: ${x.v.join(' | ')}; phải là ${want.join(' | ')}`);
    else if (x.f !== `D${at}*E${at}`) wrong.push(`dòng ${at}: công thức ${x.f}`);
    else if (x.tint !== r.tint) wrong.push(`dòng ${at}, mã ${r.code}: ${x.tint ? 'có' : 'mất'} màu nền`);
    else if (!!x.hidden !== hidden.has(at)) wrong.push(`dòng ${at}, mã ${r.code}: ${x.hidden ? 'đang ẩn' : 'đang hiện'}`);
  }
  for (let i = rows.length; i < seen.rows.length && i + 2 < foot - 1; i++) if (seen.rows[i].v.some(v => v !== '')) wrong.push(`dòng ${i + 2} phải trống: ${seen.rows[i].v.join(' | ')}`);
  const sums = totals(); for (const [i, c] of ['C', 'D', 'E', 'F', 'G'].entries()) if (Number(seen.foot[i]) !== sums[c]) wrong.push(`${c}${foot}: ${seen.foot[i]}, phải là ${sums[c]}`);
  return wrong;
}
async function step(what, act, expect) {
  let why = '';
  try {
    await act();
    await sleep(350);
    expect?.();
    const wrong = await look();
    if (wrong.length) why = `${wrong.length} chỗ sai\n        ${wrong.slice(0, 8).join('\n        ')}`;
  } catch (e) { why = e.message.slice(0, 500); }
  bad += !!why;
  console.log(`${why ? 'SAI ' : 'ĐẠT '}  ${what}${why ? `: ${why}` : ''}`);
  if (why) await page.shot(path.join(folder, `loi-${bad}.png`)).catch(() => {});
}
const press = (key, code, vk, how = 0) => page.key(key, code, vk, how), undo = () => press('z', 'KeyZ', 90, 2), redo = () => press('y', 'KeyY', 89, 2);
const sort = keys => run(`const O = Asc.c_oAscSortOptions, was = (select([0, 0, 8, ${LAST - 1}]), api.asc_getSortProps(false)), p = new Asc.CSortProperties(); if (!was.asc_getHasHeaders()) return 'hộp Sắp xếp không nhận ra dòng tiêu đề'; p.asc_setHasHeaders(true); p.asc_setColumnSort(true);
  p.asc_setLevels(${JSON.stringify(keys)}.map(([i, down]) => { const l = new Asc.CSortPropertiesLevel(); l.asc_setIndex(i); l.asc_setSortBy(O.ByValue); l.asc_setDescending(down ? O.Descending : O.Ascending); return l; })); p.asc_setSelection(was.asc_getSelection()); api.asc_setSortProps(p, false); return '';`).then(r => { if (r) throw new Error(r); });
// Mở bảng lọc của một cột như bấm nút mũi tên ở tiêu đề, rồi chọn giá trị cần hiện
const filter = (cell, keep) => run(`let got; const take = f => got = f; api.asc_registerCallback('asc_onSetAFDialog', take); select([${cell}, 0, ${cell}, 0]); w.showAutoFilterOptionsFromActiveCell(); api.asc_unregisterCallback('asc_onSetAFDialog', take);
  if (!got) return 'không mở được bảng lọc'; const keep = ${JSON.stringify(keep)}; got.asc_getValues().forEach(v => v.asc_setVisible(keep.includes(v.asc_getText()))); got.asc_getFilterObj().asc_setType(Asc.c_oAscAutoFilterTypes.Filters); api.asc_applyAutoFilter(got); return '';`).then(r => { if (r) throw new Error(r); });
const drag = async (from, to) => {                             // kéo ô vuông ở góc vùng chọn
  const at = await run(`const r = document.querySelector('#ws-canvas-graphic-overlay, #ws-canvas').getBoundingClientRect(), right = c => w.getCellLeft(c + 1, 0), bottom = v => w.getCellTop(v + 1, 0); select([${from}]); return [r.x + right(${from[2]}) - 1, r.y + bottom(${from[3]}) - 1, r.x + right(${from[2]}) - 20, r.y + bottom(${to}) - 6];`);
  await sleep(250);
  await page.drag(...at);
};

try {
  await t.start();
  const o = await t.open(file);
  if (!o.state?.loaded) throw new Error('không mở được sổ');
  page = await Page.open(o.id, true);
  await page.focus();
  await sleep(1200);
  await step('vừa mở', async () => {});
  const first = copy(), before = totals();
  await step('sắp xếp theo Nhóm tăng rồi Số lượng giảm', () => sort([[2, 0], [3, 1]]), () => { rows = rows.map((r, i) => [r, i]).sort(([a, i], [b, j]) => order.compare(goods[a.code].group, goods[b.code].group) || b.count - a.count || i - j).map(x => x[0]); });
  if (JSON.stringify(totals()) !== JSON.stringify(before)) throw new Error('bài thử tự sai: tổng đổi sau khi sắp xếp');
  const sorted = copy();
  await step('hoàn tác sắp xếp', undo, () => back(first));
  await step('làm lại sắp xếp', redo, () => back(sorted));
  await step('sắp xếp theo Tên hàng tăng, có dấu tiếng Việt', () => sort([[1, 0]]), () => { rows = rows.map((r, i) => [r, i]).sort(([a, i], [b, j]) => order.compare(goods[a.code].name, goods[b.code].name) || i - j).map(x => x[0]); });
  await step('lọc Nhóm chỉ còn Đồ uống và Gia vị', async () => { await run(`select([0, 0, 8, ${LAST - 1}]); api.asc_addAutoFilter(); return 1;`); await filter(2, ['Đồ uống', 'Gia vị']); }, () => { rows.forEach((r, i) => { if (!['Đồ uống', 'Gia vị'].includes(goods[r.code].group)) hidden.add(i + 2); }); });
  const filtered = copy();
  await step('gõ 7 rồi Ctrl+Enter vào cột SL khi đang lọc: chỉ dòng đang hiện đổi', async () => { await run(`select([3, 1, 3, ${LAST - 1}]); return 1;`); await page.send('Input.insertText', { text: '7' }); await press('Enter', 'Enter', 13, 2); }, () => { rows.forEach((r, i) => { if (!hidden.has(i + 2)) r.count = 7; }); });
  await step('hoàn tác lần gõ đó', undo, () => back(filtered));
  await step('phím Delete vào cột SL khi đang lọc: chỉ dòng đang hiện bị xóa', async () => { await run(`select([3, 1, 3, ${LAST - 1}]); return 1;`); await press('Delete', 'Delete', 46); }, () => { rows.forEach((r, i) => { if (!hidden.has(i + 2)) r.count = null; }); });
  await step('hoàn tác lần xóa đó', undo, () => back(filtered));
  await step('sắp xếp SL giảm khi đang lọc: dòng ẩn đứng yên', () => sort([[3, 1]]), () => { const seen = rows.map((r, i) => [r, i]).filter(([, i]) => !hidden.has(i + 2)), done = seen.map(x => x).sort(([a, i], [b, j]) => b.count - a.count || i - j); seen.forEach(([, i], k) => { rows[i] = done[k][0]; }); });
  await step('bỏ lọc: mọi dòng hiện lại', () => run('api.asc_clearFilter(); return 1;'), () => hidden.clear());
  const whole = copy();
  await step('loại trùng theo Tên hàng: giữ dòng đầu của mỗi tên', () => run(`select([0, 0, 8, ${LAST - 1}]); const p = api.asc_getRemoveDuplicates(false); p.asc_setHasHeaders(true); p.asc_updateColumnList(); p.asc_getColumnList().forEach((c, i) => c.asc_setVisible(i === 1)); api.asc_setRemoveDuplicates(p, false); return 1;`),
    () => { const names = new Set(); rows = rows.filter(r => !names.has(goods[r.code].name) && names.add(goods[r.code].name)); });
  for (let i = 0; i < 3; i++) { const boxes = await page.eval(`[...document.querySelectorAll('.asc-window .dlg-btn.primary, .asc-window .dlg-btn')].filter(e => e.offsetParent).length`, J); if (!boxes) break; await press('Enter', 'Enter', 13); await sleep(400); }
  await step('hoàn tác loại trùng', undo, () => back(whole));
  await step('nhóm dòng 5 đến 9 rồi thu lại', async () => { await run(`select([0, 4, 16383, 8]); api.asc_group(true); return 1;`); await run(`api.asc_changeGroupDetails(false); return 1;`); }, () => { for (let r = 5; r <= 9; r++) { hidden.add(r); levels[r] = 1; } });

  // Kéo ô vuông: số, ngày qua tháng, công thức, tháng, mã
  let filled = null;
  try {
    await run(`api.asc_showWorksheet(wb.getWorksheetByName('Kéo điền').getIndex()); return 1;`);
    await sleep(500);
    await drag([0, 1, 4, 2], 7);
    await sleep(500);
    filled = await run(`const s = wb.getWorksheetByName('Kéo điền'), out = {}; for (let r = 2; r <= 8; r++) for (const c of 'ABCDE') out[c + r] = s.getRange2(c + r).getValueWithoutFormat(); out.f = s.getRange2('C8').getFormula(); return out;`);
  } catch (e) { bad++; console.log(`SAI   kéo điền: ${e.message.slice(0, 200)}`); }
  const day = i => { const d = new Date(Date.UTC(2026, 0, 30 + i)); return d; }, serial = d => String(Math.round((d - Date.UTC(1899, 11, 30)) / 86400000)), series = {};
  for (let i = 0; i < 7; i++) Object.assign(series, { [`A${i + 2}`]: String(1 + 2 * i), [`B${i + 2}`]: serial(day(i)), [`C${i + 2}`]: String((1 + 2 * i) * 10), [`D${i + 2}`]: `Tháng ${i + 1}`, [`E${i + 2}`]: `HD00${i + 1}` });
  if (filled) { const wrong = Object.entries(series).filter(([k, v]) => filled[k] !== v).map(([k, v]) => `${k}: ${filled[k]}, phải là ${v}`); if (filled.f !== 'A8*10') wrong.push(`C8 là công thức ${filled.f}`); bad += !!wrong.length; console.log(`${wrong.length ? 'SAI ' : 'ĐẠT '}  kéo ô vuông điền tiếp số, ngày, công thức, tháng, mã${wrong.length ? `: ${wrong.slice(0, 8).join('; ')}` : ''}`); }

  // Trang bị khóa: ô khóa không gõ được, ô mở khóa thì gõ được
  await goTo(page, 'Khóa!B2'); await page.send('Input.insertText', { text: '99' }); await sleep(500);
  const warned = await page.eval(`[...document.querySelectorAll('.asc-window')].filter(e => e.getClientRects().length).map(e => e.innerText.replace(/\\s+/g, ' ').trim()).join(' ')`, J);
  await press('Enter', 'Enter', 13); await sleep(300); await press('Escape', 'Escape', 27);
  await goTo(page, 'Khóa!A2'); await page.send('Input.insertText', { text: '8' }); await press('Enter', 'Enter', 13); await sleep(400);
  const locked = await run(`const s = wb.getWorksheetByName('Khóa'); return ['A2', 'B2'].map(r => s.getRange2(r).getValueWithoutFormat());`), held = locked.join() === '8,16' && warned;
  bad += !held; console.log(`${held ? 'ĐẠT ' : 'SAI '}  trang khóa: ô khóa không nhận chữ và có báo, ô mở khóa nhận${held ? '' : `: A2, B2 = ${locked.join(', ')}; lời báo "${warned}"`}`);

  const s = await page.save(file);
  if (!s.saved) throw new Error('bấm lưu mà tệp không đổi');
  await closeFile(page);
  page.close();
  const others = Object.fromEntries(Object.entries(series).map(([k, v]) => [`Kéo điền!${k}`, k[0] === 'B' ? day(+k.slice(1) - 2).toISOString().slice(0, 10) : 'DE'.includes(k[0]) ? v : Number(v)])), answer = path.join(folder, 'dap-an.json');
  Object.assign(others, { 'Khóa!A2': 8, 'Khóa!B2': 16 });
  fs.writeFileSync(answer, JSON.stringify({ goods, rows: rows.map(r => [r.code, r.count, r.tint]), hidden: [...hidden], levels, foot, area: foot, totals: totals(), cf: `D2:D${LAST}`, dv: `C2:C${LAST}`, others }));
  const r = JSON.parse(python('../compat/table_files.py', 'check', file, answer).out);
  bad += !!r.length;
  console.log(`${r.length ? 'SAI ' : 'ĐẠT '}  tệp đã lưu, đọc bằng trình khác: giá trị, công thức, màu, dòng ẩn, nhóm, điều kiện, danh sách chọn, vùng in, khóa${r.length ? `: ${r.length} chỗ khác\n        ${r.slice(0, 12).join('\n        ')}` : ''}`);
} catch (e) { bad++; console.log(`SAI   bài thử dừng: ${e.message}`); page?.close(); }
const closed = await t.close();
console.log(bad ? `${bad} mục SAI` : `Tất cả đạt; đóng ứng dụng: ${closed.closed ? 'sạch' : `còn ${closed.left} tiến trình`}`);
process.exit(bad || !closed.closed ? 1 : 0);
