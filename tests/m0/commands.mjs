// SPDX-License-Identifier: AGPL-3.0-only
// Ô Tìm lệnh ở bốn trình soạn thảo: mở bằng Alt+Q, gõ tên lệnh không dấu hoặc tên quen gọi, Enter thì lệnh chạy thật.
//   node tests/m0/commands.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--hidden] [--inject]
// --inject nạp CommandSearch.js trong kho vào ứng dụng đang chạy, để thử trước khi dựng.
import fs from 'node:fs';
import path from 'node:path';
import { closeFile, positions, realTools } from './app_tools.mjs';
import { Page } from './cdp.mjs';

const args = process.argv.slice(2), has = n => args.includes(n), [app, samples, out] = args.filter(a => !a.startsWith('--')).map(a => path.resolve(a)), sleep = ms => new Promise(r => setTimeout(r, ms)), J = 'main/index';
if (!out) { console.log('node tests/m0/commands.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--hidden] [--inject]'); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
const root = path.resolve(import.meta.dirname, '../..'), t = realTools({ app, out, hidden: has('--hidden'), window: '1366x768' }), names = t.catalog.samples;
let bad = 0, running = false;
const say = (why, what) => { bad += !!why; console.log(`${why ? 'SAI ' : 'ĐẠT '}  ${what}${why ? `: ${why}` : ''}`); };
const BOLD = `document.querySelector('#id-toolbar-btn-bold').classList.contains('active')`, DOC = 'Asc.editor.WordControl.m_oLogicDocument', SHEET = 'Asc.editor.wbModel.getActiveWs()';
// Loại tài liệu: [việc, chữ gõ vào ô tìm, tên lệnh phải đứng đầu, làm gì trước, biểu thức phải đúng sau đó (was: giá trị trước khi chạy)]
const CASES = {
  docx: [
    ['tên quen gọi, không dấu', 'in dam', 'Đậm', '', `${BOLD} !== was`, BOLD],
    ['lệnh trong bảng chọn mở hộp thoại', 'chen bang tuy chinh', 'Chèn bảng tùy chỉnh', '', `[...document.querySelectorAll('.asc-window')].some(w => w.getClientRects().length)`],
    ['ô nhập trên thanh công cụ', 'font', 'Phông chữ', '', `!!document.activeElement.closest('.fonts')`],
    ['bảng chọn ở thẻ khác', 'kho giay', 'Kích thước', '', `document.querySelector('.toolbar li.active a').dataset.tab === 'layout' && [...document.querySelectorAll('#tlbtn-pagesize .dropdown-menu')].some(m => m.getClientRects().length)`],
    ['mục trong Tệp', 'tuy chon', 'Cài đặt nâng cao', '', `!!document.querySelector('#file-menu-panel').getClientRects().length`]
  ],
  xlsx: [
    ['tên quen gọi của bảng tính', 'tron o', 'Gộp và căn giữa', `Asc.editor.wb.getWorksheet().setSelection(new Asc.Range(7, 2, 8, 2)); 1`, `!!${SHEET}.getMergedByCell(2, 7)`],
    ['lệnh có dấu gõ không dấu', 'bo gop o', 'Bỏ gộp ô', '', `!${SHEET}.getMergedByCell(2, 7)`],
    ['cố định hàng', 'co dinh dong', null, '', `!!${SHEET}.sheetViews[0].pane`]
  ],
  pptx: [['tên quen gọi của trình chiếu', 'slide moi', 'Thêm slide', '', `${DOC}.Slides.length === was + 1`, `${DOC}.Slides.length`]],
  pdf: [['PDF', 'boi vang', 'Tô sáng', '', `document.querySelector('.toolbar').innerHTML.length > 0`]]
};
const altQ = async p => { for (const type of ['rawKeyDown', 'keyUp']) await p.send('Input.dispatchKeyEvent', { type, key: 'q', code: 'KeyQ', windowsVirtualKeyCode: 81, modifiers: 1 }); await sleep(250); };
const state = p => p.eval(`(() => { const c = Common.UI.CommandSearch; return c.box ? { focus: document.activeElement === c.input[0], all: c.commands.length, first: c.shown[0] && c.shown[0].name, hits: c.shown.slice(0, 5).map(x => x.name + ' [' + x.where + ']') } : null; })()`, J);

try {
  if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
  await t.start();
  running = true;
  for (const kind of Object.keys(CASES)) {
    const file = path.join(out, names[kind]);
    fs.copyFileSync(path.join(samples, names[kind]), file);
    const opened = await t.open(file), page = await Page.open(opened.id, true);
    await page.focus();
    await sleep(1200);
    if (has('--inject')) {
      await page.eval(`window.localStorage.removeItem('commands-recent'); Common.UI.CommandSearch = ${JSON.stringify(words(kind))}; ${fs.readFileSync(path.join(root, 'brand/files/web-apps/apps/common/main/lib/controller/CommandSearch.js'), 'utf8')}; Common.UI.CommandSearch.init(); 1`, J);
    }
    await positions[kind](page, { sentences: 'H3' }).catch(() => {});
    await altQ(page);
    const s = await state(page);
    say(!s ? 'không mở' : !s.focus ? 'ô nhập không có con trỏ' : s.all < 40 ? `chỉ có ${s.all} lệnh` : '', `${kind}: Alt+Q mở ô Tìm lệnh${s ? `, ${s.all} lệnh` : ''}`);
    await page.send('Input.insertText', { text: 'khongcolenhnay' });
    await sleep(120);
    await page.shot(path.join(out, `${kind}-khong-co.png`));
    await page.key('Escape', 'Escape', 27);
    await sleep(200);
    say(await state(page) ? 'còn mở' : await page.eval(`document.activeElement.id === 'area_id' || document.activeElement.tagName === 'BODY' || !!document.activeElement.closest('#editor_sdk, #ce-cell-content')`, J) ? '' : 'con trỏ không về tài liệu', `${kind}: Esc đóng ô và trả con trỏ về tài liệu`);
    for (const [what, text, first, before, after, was] of CASES[kind]) {
      let why = '';
      try {
        if (before) await page.eval(before, J);
        const old = was ? await page.eval(was, J) : null;
        await altQ(page);
        await page.send('Input.insertText', { text });
        await sleep(200);
        const now = await state(page);
        await page.shot(path.join(out, `${kind}-${text.replace(/ /g, '-')}.png`));
        if (!now?.hits.length) { why = 'không có kết quả'; await page.key('Escape', 'Escape', 27); }
        else if (first && now.first !== first) { why = `đứng đầu là ${now.hits.join(', ')}`; await page.key('Escape', 'Escape', 27); }
        else if (after) {
          await page.key('Enter', 'Enter', 13);
          await sleep(900);
          if (!await page.eval(`(() => { const was = ${JSON.stringify(old)}; return ${after}; })()`, J)) why = 'bấm Enter mà lệnh không có tác dụng';
          await page.shot(path.join(out, `${kind}-${text.replace(/ /g, '-')}-xong.png`));
          for (let i = 0; i < 2; i++) { await page.key('Escape', 'Escape', 27); await sleep(150); }
          await page.focus();
        } else await page.key('Escape', 'Escape', 27);
        await sleep(200);
      } catch (e) { why = e.message.slice(0, 300); }
      say(why, `${kind}: ${what}, gõ "${text}"`);
    }
    await page.save(file);
    await closeFile(page);
    page.close();
  }
  const closed = await t.close();
  running = false;
  say(closed.closed ? '' : `còn ${closed.left} tiến trình`, 'đóng ứng dụng');
} catch (e) { say(e.message, 'bài thử'); }
finally { if (running) await t.close().catch(() => {}); }
console.log(bad ? `${bad} mục SAI` : 'Tất cả đạt');
process.exit(bad ? 1 : 0);

// Chữ của ô Tìm lệnh theo ngôn ngữ giao diện, khi nạp thẳng từ kho
function words(kind) {
  const vi = JSON.parse(fs.readFileSync(path.join(root, 'i18n/vi/editors.json'), 'utf8')), js = fs.readFileSync(path.join(root, 'brand/files/web-apps/apps/common/main/lib/controller/CommandSearch.js'), 'utf8');
  return Object.fromEntries([...js.matchAll(/^ {4}(text\w+): '(.*)',$/gm)].map(m => [m[1], vi[m[2]] || (m[2] === 'File' ? 'Tệp' : m[2])]));
}
