// SPDX-License-Identifier: AGPL-3.0-only
// Sửa số, chèn và xóa dòng cột, Hoàn tác, Làm lại ngẫu nhiên trong sổ có công thức ngẫu nhiên. Sau mỗi bước mọi công thức phải bằng tổng tính riêng, rồi tệp lưu ra cũng vậy.
//   node tests/compat/recalc_random.mjs <thư mục cài> <thư mục kết quả> [--from 1] [--books 20] [--turns 60] [--hidden]
// Hạt giống cố định nên lượt nào cũng ra đúng những sổ ấy. Đổi --from để thử sổ khác.
import fs from 'node:fs';
import path from 'node:path';
import { closeFile, python, realTools } from '../m0/app_tools.mjs';
import { Page } from '../m0/cdp.mjs';

const [app, out, ...rest] = process.argv.slice(2), take = (name, or) => { const i = rest.indexOf(name); return i < 0 ? or : +rest[i + 1]; }, sleep = ms => new Promise(r => setTimeout(r, ms));
if (!out) { console.log('node tests/compat/recalc_random.mjs <thư mục cài> <thư mục kết quả> [--from 1] [--books 20] [--turns 60] [--hidden]'); process.exit(2); }
const from = take('--from', 1), books = take('--books', 20), turns = take('--turns', 60), folder = path.resolve(out), t = realTools({ app: path.resolve(app), out: folder, hidden: rest.includes('--hidden'), window: '1366x768' });
fs.mkdirSync(folder, { recursive: true });

// Chạy trong trang của trình bảng tính. Mô hình riêng: trang -> "dòng,cột" -> { v } hoặc { f: [[hệ số, trang, r1, c1, r2, c2], ...] }; vùng đã bị xóa hết là null, tức #REF!
function play(spec, start, turns) {
  const wb = Asc.editor.wbModel, view = Asc.editor.wb, names = ['Một', 'Hai'], ws = Object.fromEntries(names.map(n => [n, wb.getWorksheetByName(n)])), REF = '#REF!';
  const col = n => { let s = ''; while (n) { const r = (n - 1) % 26; s = String.fromCharCode(65 + r) + s; n = (n - 1 - r) / 26; } return s; };
  const spot = ref => { const m = /([A-Z]+)(\d+)/.exec(ref); let c = 0; for (const x of m[1]) c = c * 26 + x.charCodeAt(0) - 64; return `${m[2]},${c}`; };
  let seed = start * 104729 + 7, model = Object.fromEntries(names.map(n => [n, new Map()]));
  const dice = n => { seed = (seed * 1103515245 + 12345) % 2147483648; return Math.floor(seed / 2147483648 * n); };
  for (const [k, v] of Object.entries(spec.data)) { const [s, ref] = k.split('!'); model[s].set(spot(ref), { v }); }
  for (const [k, { f, t }] of Object.entries(spec.cells)) { const [s, ref] = k.split('!'); model[s].set(spot(ref), { f, t: `${k} = ${t}` }); }
  function answer() {
    const memo = {}, all = {};
    const value = (s, r, c) => {
      const k = `${s},${r},${c}`, e = model[s].get(`${r},${c}`);
      if (k in memo) return memo[k];
      if (!e?.f) return memo[k] = e ? e.v : 0;
      let v = 0;
      for (const part of e.f) {
        if (!part) return memo[k] = REF;
        const [times, s2, r1, c1, r2, c2] = part;
        for (let i = r1; i <= r2; i++) for (let j = c1; j <= c2; j++) { const x = value(s2, i, j); if (x === REF) return memo[k] = REF; v += times * x; }
      }
      return memo[k] = v;
    };
    for (const s of names) { all[s] = {}; for (const [k, e] of model[s]) if (e.f) { const [r, c] = k.split(',').map(Number); all[s][col(c) + r] = value(s, r, c); } }
    return all;
  }
  function look() {
    const bad = [];
    for (const [s, cells] of Object.entries(answer())) for (const [ref, want] of Object.entries(cells)) {
      const cell = ws[s].getRange2(ref), got = cell.getValueWithoutFormat();
      if (want === REF ? got !== REF : got === '' || Math.abs(Number(got) - want) > 1e-9 * Math.max(1, Math.abs(want)) || isNaN(Number(got))) bad.push(`${s}!${ref} (lúc đầu ${model[s].get(spot(ref)).t}, nay ${cell.getFormula()}) hiện ${got}, phải là ${want}`);
    }
    return bad;
  }
  // Hai đầu của một đoạn sau khi chèn n dòng trước p, hoặc xóa n dòng kể từ p
  const shift = (a, b, p, n, del) => { if (!del) return [a >= p ? a + n : a, b >= p ? b + n : b]; const last = p + n - 1; if (a >= p && b <= last) return null; return [a > last ? a - n : a >= p ? p : a, b > last ? b - n : b >= p ? p - 1 : b]; };
  function shape(s, row, p, n, del) {
    const next = {};
    for (const t of names) {
      next[t] = new Map();
      for (const [k, e] of model[t]) {
        let [r, c] = k.split(',').map(Number);
        if (t === s) { const to = shift(row ? r : c, row ? r : c, p, n, del); if (!to) continue; if (row) r = to[0]; else c = to[0]; }
        next[t].set(`${r},${c}`, !e.f ? e : { t: e.t, f: e.f.map(part => {
          if (!part || part[1] !== s) return part;
          const [times, s2, r1, c1, r2, c2] = part, to = row ? shift(r1, r2, p, n, del) : shift(c1, c2, p, n, del);
          return to && (row ? [times, s2, to[0], c1, to[1], c2] : [times, s2, r1, to[0], r2, to[1]]);
        }) });
      }
    }
    model = next;
  }
  const copy = () => Object.fromEntries(names.map(n => [n, new Map(model[n])])), past = [], future = [], log = [], count = { sửa: 0, chèn: 0, xóa: 0, 'hoàn tác': 0, 'làm lại': 0 };
  let bad = look();
  if (bad.length) return { when: 'vừa mở', bad: bad.length, some: bad.slice(0, 6) };
  for (let n = 1; n <= turns; n++) {
    const what = dice(100);
    let said;
    if (what < 45) {
      const list = [...model['Một']].filter(([, e]) => !e.f);
      if (!list.length) break;
      const [k, was] = list[dice(list.length)], [r, c] = k.split(',').map(Number), some = dice(199) - 99, v = some === was.v ? some + 1 : some;    // gõ lại đúng số cũ thì không có gì để hoàn tác
      past.push(copy()); future.length = 0;
      model['Một'].set(k, { v });
      Asc.editor.asc_showWorksheet(ws['Một'].getIndex());
      ws['Một'].getRange2(col(c) + r).setValue(String(v));
      said = 'sửa'; log.push(`Một!${col(c)}${r} = ${v}`);
    } else if (what < 80) {
      const s = names[dice(4) ? 0 : 1], row = dice(3) > 0, del = dice(100) < 40, p = 1 + dice(row ? 26 : 12), many = 1 + dice(3), I = Asc.c_oAscInsertOptions, D = Asc.c_oAscDeleteOptions;
      past.push(copy()); future.length = 0;
      shape(s, row, p, many, del);
      Asc.editor.asc_showWorksheet(ws[s].getIndex());
      const sheet = view.getWorksheet();
      sheet.setSelection(row ? new Asc.Range(0, p - 1, 16383, p + many - 2) : new Asc.Range(p - 1, 0, p + many - 2, 1048575));
      if (del) sheet.changeWorksheet('delCell', row ? D.DeleteRows : D.DeleteColumns); else sheet.changeWorksheet('insCell', row ? I.InsertRows : I.InsertColumns);
      said = del ? 'xóa' : 'chèn'; log.push(`${s}: ${said} ${many} ${row ? 'dòng' : 'cột'} tại ${row ? p : col(p)}`);
    } else {
      const back = what < 92, [a, b] = back ? [past, future] : [future, past];
      if (!a.length) continue;
      b.push(copy());
      model = a.pop();
      if (back) Asc.editor.asc_Undo(); else Asc.editor.asc_Redo();
      said = back ? 'hoàn tác' : 'làm lại'; log.push(said);
    }
    count[said]++;
    bad = look();
    if (bad.length) return { when: `bước ${n}`, last: log.slice(-6), bad: bad.length, some: bad.slice(0, 6) };
  }
  return { count, answer: answer() };
}

let wrong = 0;
await t.start();
for (let seed = from; seed < from + books; seed++) {
  const file = path.join(folder, `${seed}.xlsx`), made = python('../compat/recalc_random.py', 'make', file, String(seed));
  let said = '', error = '';
  try {
    if (made.status) throw new Error(made.err || made.out);
    const o = await t.open(file), page = await Page.open(o.id, true);
    try {
      await sleep(700);
      const r = await page.eval(`(${play})(${made.out}, ${seed}, ${turns})`, 'main/index');
      if (r.bad) throw new Error(`${r.when}: ${r.bad} ô sai${r.last ? `, sau ${r.last.join('; ')}` : ''}\n        ${r.some.join('\n        ')}`);
      fs.writeFileSync(path.join(folder, `${seed}.json`), JSON.stringify(r.answer));
      const s = await page.save(file);
      if (!s.saved) throw new Error('bấm lưu mà tệp không đổi');
      await closeFile(page);
      said = Object.entries(r.count).map(([k, v]) => `${k} ${v}`).join(', ');
    } finally { page.close(); }
    const r = JSON.parse(python('../compat/recalc_random.py', 'check', file, path.join(folder, `${seed}.json`)).out);
    if (r.length) throw new Error(`trong tệp đã lưu: ${r.length} ô sai\n        ${r.slice(0, 6).join('\n        ')}`);
  } catch (e) { error = e.message.slice(0, 1500); }
  wrong += !!error;
  console.log(`${error ? 'SAI ' : 'ĐẠT '}  sổ ${seed}${error ? `: ${error}` : `: ${said}`}`);
}
const closed = await t.close();
console.log(wrong ? `${wrong}/${books} sổ sai` : `${books} sổ đều đúng, trên màn hình và trong tệp; đóng ứng dụng: ${closed.closed ? 'sạch' : `còn ${closed.left} tiến trình`}`);
process.exit(wrong || !closed.closed ? 1 : 0);
