// SPDX-License-Identifier: AGPL-3.0-only
// Rà soát hợp đồng: giữ thay đổi và nhận xét của hai người qua hai vòng lưu, chấp nhận hết, từ chối hết, xử lý từng thay đổi, bản sạch không còn dấu vết, tự gõ khi đang
// theo dõi, so sánh hai bản.
//   node tests/compat/review.mjs <thư mục cài> <thư mục kết quả> [--hidden]
// Mẫu, đáp án và bộ đọc tệp nằm trong review_files.py.
import fs from 'node:fs';
import path from 'node:path';
import { closeFile, python, realTools } from '../m0/app_tools.mjs';
import { Page, targets } from '../m0/cdp.mjs';

const [app, out, ...rest] = process.argv.slice(2), sleep = ms => new Promise(r => setTimeout(r, ms)), J = 'main/index', same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
if (!out) { console.log('node tests/compat/review.mjs <thư mục cài> <thư mục kết quả> [--hidden]'); process.exit(2); }
const folder = path.resolve(out), t = realTools({ app: path.resolve(app), out: folder, hidden: rest.includes('--hidden'), window: '1366x768' });
fs.mkdirSync(folder, { recursive: true });
const made = python('../compat/review_files.py', 'make', folder);
if (made.status) { console.log(made.err || made.out); process.exit(2); }
const want = JSON.parse(made.out), read = (f, raw) => JSON.parse(python('../compat/review_files.py', 'read', f, ...(raw ? ['raw'] : [])).out), real = r => r.changes.filter(c => c[3]), kinds = r => real(r).map(c => c.join(' | ')).join('\n');
let bad = 0;

async function with_file(name, source, work) {
  const file = path.join(folder, name);
  if (source) fs.copyFileSync(path.join(folder, source), file);
  const o = await t.open(file);
  if (!o.state?.loaded) throw new Error('không mở được');
  const page = await Page.open(o.id, true);
  try {
    await page.focus();
    await sleep(900);
    await work(page, file);
    const s = await page.save(file);
    if (!s.saved) throw new Error('bấm lưu mà tệp không đổi');
    await closeFile(page);
  } finally { page.close(); }
  return file;
}
async function step(what, work) {
  let why = '';
  try { why = await work() || ''; } catch (e) { why = e.message.slice(0, 600); }
  bad += !!why;
  console.log(`${why ? 'SAI ' : 'ĐẠT '}  ${what}${why ? `: ${why}` : ''}`);
}
const call = (page, js) => page.eval(`(() => { const api = Asc.editor; ${js}; return 1; })()`, J);
const end = async (page, text) => { await call(page, 'api.WordControl.m_oLogicDocument.MoveCursorToEndPos()'); await page.send('Input.insertText', { text }); await sleep(300); };
const differ = (got, lines, table, more = {}) => {
  const say = [];
  if (!same(got.lines, lines)) say.push(`chữ: ${JSON.stringify(got.lines.find((l, i) => l !== lines[i]) ?? 'thiếu đoạn')}, phải là ${JSON.stringify(lines.find((l, i) => l !== got.lines[i]) ?? 'hết')}`);
  if (table && !same(got.tables[0], table)) say.push(`bảng: ${JSON.stringify(got.tables[0])}`);
  for (const [k, v] of Object.entries(more)) if (!same(got[k], v)) say.push(`${k}: ${JSON.stringify(got[k]).slice(0, 200)}, phải là ${JSON.stringify(v).slice(0, 200)}`);
  return say.join('; ');
};

await t.start();
try {
  await step('sửa rồi lưu hai vòng: còn đủ thay đổi, người, ngày, chữ, nhận xét và lời đáp', async () => {
    for (const n of [1, 2]) {
      const file = await with_file('giu.docx', n === 1 && 'hop-dong.docx', page => end(page, ` Lần ${n}.`)), got = read(file), lines = [...want.review.lines.slice(0, -1), want.tail + (n === 1 ? ' Lần 1.' : ' Lần 1. Lần 2.')];
      const why = differ(got, lines, want.review.tables[0], { comments: want.review.comments, bold: want.review.bold, center: want.review.center });
      if (why) return `vòng ${n}: ${why}`;
      if (kinds(got) !== kinds(want.review)) return `vòng ${n}: thay đổi khác lúc đầu\n        ${real(got).filter(c => !real(want.review).some(w => same(w, c))).map(c => `thừa ${c.join(' | ')}`).concat(real(want.review).filter(c => !real(got).some(w => same(w, c))).map(c => `thiếu ${c.join(' | ')}`)).slice(0, 8).join('\n        ')}`;
      if (got.changes.filter(c => /Change$/.test(c[0])).length !== 2) return `vòng ${n}: mất dấu đổi định dạng`;
    }
  });
  await step('chấp nhận hết', async () => {
    const got = read(await with_file('chap-nhan.docx', 'hop-dong.docx', async page => { await call(page, 'api.asc_AcceptAllChanges()'); await sleep(500); await page.shot(path.join(folder, 'chap-nhan.png')); }));
    return differ(got, [...want.accept[0], want.tail], want.accept[1], { changes: [], comments: want.review.comments, bold: 'Không được cho thuê lại.', center: ['Hai bên cùng ký tên dưới đây.'] });
  });
  await step('từ chối hết', async () => {
    const got = read(await with_file('tu-choi.docx', 'hop-dong.docx', async page => { await call(page, 'api.asc_RejectAllChanges()'); await sleep(500); }));
    return differ(got, [...want.reject[0], want.tail], want.reject[1], { changes: [], comments: want.review.comments, bold: '', center: [] });
  });
  await step('chấp nhận hết rồi hoàn tác: trở lại đủ thay đổi', async () => {
    const got = read(await with_file('hoan-tac.docx', 'hop-dong.docx', async page => { await call(page, 'api.asc_AcceptAllChanges()'); await sleep(400); await page.key('z', 'KeyZ', 90, 2); await sleep(400); await end(page, '.'); }));
    return kinds(got) === kinds(want.review) ? '' : `còn ${real(got).length} trên ${real(want.review).length} thay đổi`;
  });
  await step('từng thay đổi: chấp nhận cái thứ nhất, từ chối cái thứ hai, các cái khác đứng yên', async () => {
    const got = read(await with_file('tung-buoc.docx', 'hop-dong.docx', async page => {
      await call(page, 'api.WordControl.m_oLogicDocument.MoveCursorToStartPos(); api.asc_GetNextRevisionsChange()'); await sleep(300);
      await call(page, 'api.asc_AcceptChangesBySelection(false)'); await sleep(300);
      await call(page, 'api.WordControl.m_oLogicDocument.MoveCursorToStartPos(); api.asc_GetNextRevisionsChange()'); await sleep(300);
      await call(page, 'api.asc_RejectChangesBySelection(false)'); await sleep(300);
    }));
    const left = real(got), gone = real(want.review).filter(c => !left.some(w => same(w, c))).map(c => c[3]).sort().join(', ');
    return gone !== '10.000.000, 12.000.000' ? `đã xử lý: ${gone || 'không cái nào'}` : got.lines[1] !== 'Giá thuê mỗi tháng là  đồng, trả trước ngày 10 hằng tháng.' ? `câu còn lại: ${got.lines[1]}` : '';
  });
  await step('bản sạch: chấp nhận hết, xóa nhận xét, trong tệp không còn chữ đã xóa hay lời nhận xét', async () => {
    const file = await with_file('ban-sach.docx', 'hop-dong.docx', async page => { await call(page, 'api.asc_AcceptAllChanges(); api.asc_RemoveAllComments(false, false)'); await sleep(500); }), got = read(file, true);
    const seen = [...want.secret, ...want.review.comments.map(c => c[1])].filter(x => got.raw.includes(x.trim()));
    return differ(got, [...want.accept[0], want.tail], want.accept[1], { changes: [], comments: [] }) || (seen.length ? `tệp vẫn còn: ${seen.join(', ')}` : '');
  });
  await step('bật theo dõi rồi gõ thêm và xóa bớt: ghi đúng chữ thêm, chữ xóa, kèm tên người dùng', async () => {
    let name;
    const got = read(await with_file('tu-go.docx', 'ban-1.docx', async page => {
      await call(page, 'api.asc_SetLocalTrackRevisions(true)'); await sleep(300);
      await end(page, ' Phụ lục đính kèm.');
      for (let i = 0; i < 9; i++) await page.key('Backspace', 'Backspace', 8);      // xóa đúng phần mình vừa thêm: biến mất hẳn
      await page.key('Home', 'Home', 36);
      for (let i = 0; i < 9; i++) await page.key('Delete', 'Delete', 46);           // xóa chữ có sẵn: phải còn dấu
      await sleep(400);
      name = await page.eval(`Asc.editor.DocInfo && Asc.editor.DocInfo.get_UserInfo ? Asc.editor.DocInfo.get_UserInfo().asc_getFullName() : AscCommon.UserInfoParser && ''`, J).catch(() => '');
    }));
    const ins = real(got).filter(c => c[0] === 'ins'), del = real(got).filter(c => c[0] === 'del');
    const added = ins.map(c => c[3]).join(''), dropped = del.map(c => c[3]).join('');
    return added !== ' Phụ lục ' ? `chữ thêm: "${added}"` : dropped !== 'Hợp đồng ' ? `chữ xóa: "${dropped}"` : [...ins, ...del].some(c => !c[1] || !c[2]) ? 'thiếu tên hoặc ngày' : name && ins[0][1] !== name ? `tên trong tệp là "${ins[0][1]}", người dùng là "${name}"` : '';
  });
  await step('so sánh hai bản: kết quả ở thẻ mới, chấp nhận hết ra bản mới, từ chối hết ra bản cũ, hai tệp gốc còn nguyên', async () => {
    const files = ['ban-1.docx', 'ban-2.docx'].map(n => path.join(folder, n)), before = files.map(f => fs.readFileSync(f).toString('base64')), o = await t.open(files[0]), known = new Set((await targets()).map(x => x.id));
    const page = await Page.open(o.id, true), saved = path.join(folder, 'so-sanh.docx');
    await page.focus(); await sleep(900);
    await call(page, 'setTimeout(() => api.asc_CompareDocumentFile(new AscCommonWord.ComparisonOptions()), 0)');
    for (const start = Date.now(); !(await t.desk().ask({ do: 'file', file: files[1] })).picked; await sleep(200)) if (Date.now() - start > 15000) throw new Error('không thấy hộp chọn tệp để so sánh');
    let target; for (const start = Date.now(); !(target = (await targets()).find(x => !known.has(x.id) && x.type === 'page')); await sleep(200)) if (Date.now() - start > 30000) throw new Error('không có thẻ kết quả');
    const result = await Page.open(target.id, true);
    try {
      for (const start = Date.now(); !(await result.eval('!!(window.Asc && Asc.editor && Asc.editor.isDocumentLoadComplete && Object.keys(Asc.editor.WordControl.m_oLogicDocument.TrackRevisionsManager.Changes || {}).length)', J).catch(() => false)); await sleep(300)) if (Date.now() - start > 40000) throw new Error('thẻ kết quả không hiện thay đổi nào');
      await result.focus(); await sleep(900);
      await result.shot(path.join(folder, 'so-sanh.png'));
      await result.key('s', 'KeyS', 83, 2);
      await t.pickFile(saved, 'hộp Lưu của bản so sánh');
      await closeFile(result);
    } finally { result.close(); }
    await closeFile(page); page.close();
    if (files.some((f, i) => fs.readFileSync(f).toString('base64') !== before[i])) return 'tệp gốc bị đổi';
    if (!real(read(saved)).length) return 'tệp lưu ra không có thay đổi nào';
    for (const [name, js, lines] of [['so-moi.docx', 'api.asc_AcceptAllChanges()', want.second], ['so-cu.docx', 'api.asc_RejectAllChanges()', want.first]]) {
      const why = differ(read(await with_file(name, 'so-sanh.docx', async p => { await call(p, js); await sleep(400); })), lines);
      if (why) return `${name}: ${why}`;
    }
  });
} finally {
  const closed = await t.close();
  console.log(bad ? `${bad} mục SAI` : `Tất cả đạt; đóng ứng dụng: ${closed.closed ? 'sạch' : `còn ${closed.left} tiến trình`}`);
  process.exitCode = bad || !closed.closed ? 1 : 0;
}
