// SPDX-License-Identifier: AGPL-3.0-only
// Ứng dụng thật mở từng tệp mẫu, sửa đúng chỗ ghi trong đáp án, lưu, đóng, rồi features.py đọc lại và so. Vòng hai mở lại, sửa chỗ khác.
//   node tests/compat/roundtrip.mjs <thư mục cài> <thư mục mẫu do make.py tạo> <thư mục kết quả> [--only DOCX-01,XLSX] [--rounds 1|2] [--scope public|full] [--hidden]
// Kết quả: ket-qua.json, mỗi tệp gồm thời gian mở, thông báo ứng dụng hiện ra, và những chỗ khác đáp án. known.json liệt kê lỗi đã biết kèm mã việc sẽ sửa.
// Mã 1 khi có tệp không trọn vẹn ngoài danh sách đó, hoặc khi một lỗi đã biết không còn nữa mà danh sách chưa bỏ nó đi. Mã 3 khi chưa chạy đủ: thiếu mẫu, thiếu
// lần sửa, hoặc chỉ chạy một phần bằng --only. ledger.py lập kế hoạch và đối chiếu.
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { addPdfText, closeFile, goTo, python, realTools } from '../m0/app_tools.mjs';
import { Page, targets } from '../m0/cdp.mjs';

const [app, samples, out, ...rest] = process.argv.slice(2), take = (name, or) => { const i = rest.indexOf(name); return i < 0 ? or : rest[i + 1]; };
if (!out) { console.log('cần thư mục cài, thư mục mẫu và thư mục kết quả'); process.exit(2); }
const only = take('--only', '').split(',').filter(Boolean), rounds = +take('--rounds', 1), scope = ['--scope', take('--scope', 'public'), ...(only.length ? ['--only', only.join()] : [])], hidden = rest.includes('--hidden');
const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Z]:)/i, '$1')), sleep = ms => new Promise(r => setTimeout(r, ms)), J = 'main/index';
const planned = python('../compat/ledger.py', 'plan', path.resolve(samples), ...scope);
if (planned.status) { console.log(planned.err || planned.out); process.exit(2); }
const plan = JSON.parse(planned.out), list = plan.files;
for (const x of [...plan.missing, ...plan.wrong]) console.log(`THIẾU  ${x}`);
const known = JSON.parse(fs.readFileSync(path.join(decodeURI(HERE), 'known.json'), 'utf8'));
// Bản lưu và kết quả của lượt trước không được đứng thay cho lượt này
fs.rmSync(path.join(out, 'tep'), { recursive: true, force: true });
fs.rmSync(path.join(out, 'ket-qua.json'), { force: true });
fs.mkdirSync(path.join(out, 'tep'), { recursive: true });
const t = realTools({ app: path.resolve(app), out: path.resolve(out), hidden, window: take('--window', '1366x768') });

const READY = `(() => { const e = window.Asc && Asc.editor || window.editor; const d = [...document.querySelectorAll('.asc-window')].filter(x => x.getClientRects().length && x.querySelector('.dlg-btn, button[result], input[type=password]'));
  const mask = document.querySelector('.asc-loadmask, .loadmask'); return { loaded: !!e && !!(e.isDocumentLoadComplete ?? e.wbModel), busy: !!mask && mask.offsetParent !== null, ask: d.some(x => x.querySelector('input[type=password]')), said: d.map(x => x.innerText.replace(/\\s+/g, ' ').trim().slice(0, 300)) }; })()`;
const press = (page, selector) => page.eval(`(() => { const b = [...document.querySelectorAll(${JSON.stringify(selector)})].filter(e => e.getClientRects().length).at(-1); if (!b) return null; const r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`, J).then(at => at && page.click(...at).then(() => true));

// Bấm vào vùng soạn thảo. Bong bóng giới thiệu chức năng mới hiện muộn và che chỗ cần bấm, nên phải đóng trước
async function tap(page, x, y) {
  for (let i = 0; i < 12; i++) {
    if (await page.eval(`!!document.elementFromPoint(${x}, ${y})?.closest('#editor_sdk')`, J)) { await page.click(x, y); await sleep(250); return; }
    if (!await press(page, '.synch-tip-root .btn-div, .synch-tip-root .show-link label, .synch-tip-root .close')) await sleep(200);
    await sleep(250);
  }
  throw new Error('chỗ cần bấm bị che');
}

// Mở tệp, nhập mật khẩu nếu được hỏi, ghi lại mọi thông báo rồi bấm nút mặc định
async function open(file, password) {
  const before = new Set((await targets()).map(x => x.id)), start = Date.now(), said = [];
  await t.desk().run(path.join(app, 'editors.exe'), [file], out);
  let target, page, state, asked = false;
  while (!(target = (await targets()).find(x => !before.has(x.id) && x.type === 'page'))) { if (Date.now() - start > 45000) throw new Error('không mở được thẻ mới'); await sleep(80); }
  for (;;) {
    if (Date.now() - start > 90000) throw new Error(`không nạp xong: ${JSON.stringify(state)}`);
    try { page ??= await Page.open(target.id, true); state = await page.eval(READY, J); } catch { page?.close(); page = undefined; await sleep(120); continue; }
    if (state.ask && password && !asked) { asked = true; await press(page, '.asc-window input[type=password]'); await page.send('Input.insertText', { text: password }); await page.key('Enter', 'Enter', 13); await sleep(500); continue; }
    if (state.loaded && !state.busy) break;
    await sleep(100);
  }
  const seconds = (Date.now() - start) / 1000;
  await page.focus();
  await sleep(700);
  for (let i = 0; i < 4; i++) {
    state = await page.eval(READY, J);
    if (!state.said.length) break;
    said.push(...state.said);
    if (!await press(page, '.asc-window .dlg-btn.primary, .asc-window .dlg-btn')) break;
    await sleep(400);
  }
  return { page, seconds, said };
}

const flat = 'const flat = s => String(s).replace(/\\s+/g, " ").trim();';
const place = {
  async docx(page, step) {
    const why = await page.eval(`(() => { ${flat} const d = Asc.editor.WordControl.m_oLogicDocument, want = flat(${JSON.stringify(step.after)}), all = d.GetAllParagraphs({ All: true });
      const p = all.find(p => flat(p.GetText()) === want) || all.find(p => flat(p.GetText()).endsWith(want)); if (!p) return 'không thấy đoạn cần sửa'; p.MoveCursorToEndPos(false); p.Document_SetThisElementCurrent(true); return ''; })()`, J);
    if (why) throw new Error(why);
    await page.send('Input.insertText', { text: step.type });
  },
  async xlsx(page, step) {
    await goTo(page, `'${step.sheet}'!${step.cell}`);
    await page.send('Input.insertText', { text: step.type });
    await page.key('Enter', 'Enter', 13);
  },
  async pptx(page, step) {
    await page.eval(`Asc.editor.WordControl.GoToPage(${step.slide - 1}); 1`, J);
    await sleep(500);
    const at = await page.eval(`(() => { const w = Asc.editor.WordControl, s = w.m_oLogicDocument.GetCurrentSlide(), find = l => { for (const x of l) { const y = x.spTree ? find(x.spTree) : x.getObjectName?.() === ${JSON.stringify(step.shape)} ? x : null; if (y) return y; } };
      const b = find(s.cSld.spTree); if (!b) return null;
      const down = b.getBodyPr().anchor === 1 ? b.extY / 2 : Math.min(6, b.extY / 2), c = [b.transform.TransformPointX(b.extX / 2, down), b.transform.TransformPointY(b.extX / 2, down)];   // bấm vào dòng chữ: chỗ trống trong ô giữ chỗ không nhận con trỏ
      const p = w.m_oDrawingDocument.ConvertCoordsToCursorWR(c[0], c[1], s.num), r = document.querySelector('#editor_sdk').getBoundingClientRect(); return [r.x + p.X, r.y + p.Y]; })()`, J);
    if (!at) throw new Error(`không thấy hình "${step.shape}"`);
    await tap(page, ...at);
    if (!await page.eval(`!!Asc.editor.WordControl.m_oLogicDocument.GetCurrentSlide().graphicObjects.getTargetDocContent()`, J)) throw new Error('bấm vào chữ mà con trỏ không vào');
    await page.key('End', 'End', 35, 2);
    await page.send('Input.insertText', { text: step.type });
  },
  async pdf(page, step) {
    if (step.field) {
      const at = await page.eval(`(() => { const v = Asc.editor.getDocumentRenderer(), f = v.doc.widgets.find(w => w.GetFullName() === ${JSON.stringify(step.field)}), [a, b, c, d] = f.GetRect(), k = 25.4 / 72, p = v.ConvertCoordsToCursor((a + c) / 2 * k, (b + d) / 2 * k, f.GetPage()), r = document.querySelector('#id_viewer').getBoundingClientRect(); return [r.x + p.x, r.y + p.y]; })()`, J);
      await tap(page, ...at);
      await page.send('Input.insertText', { text: step.type });
      await page.key('Tab', 'Tab', 9);
      return;
    }
    const k = 25.4 / 72, [w] = JSON.parse(fs.readFileSync(path.join(samples, `${step.id}.json`), 'utf8')).keep.sizes[step.page - 1], x = step.at[0] * k, y = step.at[1] * k;
    await page.eval(`Asc.editor.zoomFitToPage(); Asc.editor.goToPage(${step.page - 1}); 1`, J);   // cả trang nằm trong vùng nhìn thấy
    await sleep(700);
    await addPdfText(page, { x, y, w: Math.min(120, w * k - x - 8), h: 10 }, step.page - 1);
    await page.send('Input.insertText', { text: step.type });
  },
};

const results = [];
await t.start();
for (const e of list) {
  const answer = JSON.parse(fs.readFileSync(path.join(samples, `${e.id}.json`), 'utf8')), file = path.resolve(out, 'tep', e.file), r = { id: e.id, file: e.file, critical: e.critical, rounds: [] };
  fs.copyFileSync(path.join(samples, e.file), file);
  let step = answer.edit;
  for (let n = 1; n <= rounds && (n === 1 || step); n++) {
    const round = { n };
    let page;
    try {
      const o = await open(file, answer.keep.password?.open);
      page = o.page;
      Object.assign(round, { open: +o.seconds.toFixed(2), said: o.said });
      if (n === 1) await page.shot(path.join(out, `${e.id}.png`));
      if (step) {
        await place[e.kind](page, { ...step, id: e.id });
        await sleep(350);
        const s = await page.save(file);
        round.save = s.ms;
        if (!s.saved) round.error = 'bấm lưu mà tệp trên đĩa không đổi';
        const after = await page.eval(READY, J);
        if (after.said.length) round.said.push(...after.said.map(x => `khi lưu: ${x}`));
        if (n === rounds || !step.then) await page.shot(path.join(out, `${e.id}-sua.png`));
      }
      await closeFile(page);
    } catch (x) { round.error = x.message.slice(0, 400); await page?.shot(path.join(out, `${e.id}-loi.png`)).catch(() => {}); await closeFile(page).catch(() => {}); }
    page?.close();
    if (step && !round.error) {
      const p = python('../compat/features.py', file, '--answer', path.join(samples, `${e.id}.json`), '--after', String(n), '--json');
      try { round.diffs = JSON.parse(p.out); } catch { round.error = `đọc lại: ${(p.out + p.err).trim().slice(-400)}`; }
      if (round.diffs) r.saved = crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
    }
    r.rounds.push(round);
    step = step?.then;
  }
  r.whole = r.rounds.every(x => !x.error && !x.diffs?.length);
  if (known[e.id]) r.known = known[e.id];
  results.push(r);
  const bad = r.rounds.flatMap(x => [...(x.error ? [x.error] : []), ...(x.diffs || []).map(([w, a, b]) => `${w}: cần ${JSON.stringify(a)?.slice(0, 90)}, thấy ${JSON.stringify(b)?.slice(0, 90)}`)]);
  console.log(`${r.whole ? r.known ? 'HẾT LỖI' : 'ĐẠT ' : r.known ? 'BIẾT' : 'KHÁC'}  ${e.id} ${e.file}  mở ${r.rounds[0].open ?? '?'} giây${r.rounds[0].said?.length ? `  [${r.rounds[0].said.join(' | ').slice(0, 160)}]` : ''}${bad.length ? `\n        ${bad.slice(0, 5).join('\n        ')}${bad.length > 5 ? `\n        … thêm ${bad.length - 5} chỗ` : ''}` : ''}`);
  fs.writeFileSync(path.join(out, 'ket-qua.json'), JSON.stringify(results, null, 1) + '\n');
}
const closed = await t.close();
const old = results.filter(r => r.known && !r.whole), done = results.filter(r => r.known && r.whole);
console.log(`${results.filter(r => r.whole).length}/${results.length} tệp trọn vẹn; đóng ứng dụng: ${closed.closed ? 'sạch' : `còn ${closed.left} tiến trình`}`);
for (const r of old) console.log(`Lỗi đã biết, chưa sửa: ${r.id}, ${r.known}`);
for (const r of done) console.log(`${r.id} đã trọn vẹn: bỏ nó khỏi known.json`);
const audit = python('../compat/ledger.py', 'audit', path.resolve(samples), path.resolve(out), '--rounds', String(rounds), ...scope);
console.log(audit.out.trimEnd() || audit.err);
process.exit(!results.every(r => r.whole || r.known) || done.length || !closed.closed ? 1 : [0, 1, 3].includes(audit.status) ? audit.status : 2);
