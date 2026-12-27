// SPDX-License-Identifier: AGPL-3.0-only
// Các phần (section) của bài trình chiếu khi trang được dời, thêm, xóa, hoàn tác. Mỗi bước lưu rồi đọc lại từ đĩa.
//   node tests/compat/sections.mjs <thư mục cài> <thư mục bộ mẫu> <thư mục kết quả> [--hidden]
import fs from 'node:fs';
import path from 'node:path';
import { closeFile, realTools } from '../m0/app_tools.mjs';
import { Page } from '../m0/cdp.mjs';

const args = process.argv.slice(2), hidden = args.includes('--hidden'), [app, samples, out] = args.filter(a => a !== '--hidden').map(a => path.resolve(a)), sleep = ms => new Promise(r => setTimeout(r, ms));
if (!out) { console.log('node tests/compat/sections.mjs <thư mục cài> <thư mục bộ mẫu> <thư mục kết quả> [--hidden]'); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
const DOC = 'Asc.editor.WordControl.m_oLogicDocument', SHOW = 'Asc.editor.WordControl.GoToPage';
// Tên bước, việc làm, và số trang của từng phần phải thấy trên đĩa sau khi lưu
const STEPS = [
  ['mở rồi sửa chữ', `${SHOW}(0); ${DOC}.addNextSlide(); Asc.editor.Undo(); ${DOC}.addNextSlide(); ${DOC}.deleteSlides([${DOC}.Slides[1]]); 1`, [[1, 2], [3, 4, 5, 6], [7, 8]]],
  ['dời trang 1 xuống sau trang 5', `${SHOW}(0); for (let i = 0; i < 4; i++) ${DOC}.moveSlidesNextPos(); 1`, [[1], [2, 3, 4, 5, 6], [7, 8]]],
  ['hoàn tác bốn lần', `for (let i = 0; i < 4; i++) Asc.editor.Undo(); 1`, [[1, 2], [3, 4, 5, 6], [7, 8]]],
  ['thêm một trang sau trang 6', `${SHOW}(5); ${DOC}.addNextSlide(); 1`, [[1, 2], [3, 4, 5, 6, 7], [8, 9]]],
  ['xóa hai trang cuối', `${DOC}.deleteSlides(${DOC}.Slides.slice(-2)); 1`, [[1, 2], [3, 4, 5, 6, 7], []]],
  ['dời trang cuối lên đầu', `${SHOW}(${DOC}.Slides.length - 1); ${DOC}.moveSelectedSlidesToStart(); 1`, [[1, 2, 3], [4, 5, 6, 7], []]]
];
const t = realTools({ app, out, hidden, window: '1366x768' }), file = path.join(out, 'phan.pptx');
let bad = 0, running = false;
const say = (ok, what, why) => { bad += !ok; console.log(`${ok ? 'ĐẠT ' : 'SAI '}  ${what}${ok ? '' : `: ${why}`}`); };
try {
  if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
  fs.copyFileSync(path.join(samples, fs.readdirSync(samples).find(f => f.startsWith('pptx-09-') && f.endsWith('.pptx'))), file);
  const read = () => JSON.parse(t.python('../compat/sections.py', file).out.trim().split('\n').at(-1)), names = read().map(s => s[0]);
  await t.start();
  running = true;
  const opened = await t.open(file), page = await Page.open(opened.id, true);
  await page.focus();
  await sleep(800);
  for (const [name, code, want] of STEPS) {
    await page.eval(code, 'main/index');
    await sleep(500);
    const saved = await page.save(file), got = read();
    const same = JSON.stringify(got) === JSON.stringify(names.map((n, i) => [n, want[i]]));
    say(saved.saved && same, name, saved.saved ? `cần ${JSON.stringify(want)}, thấy ${JSON.stringify(got)}` : 'không lưu được');
  }
  await closeFile(page);
  page.close();
  const closed = await t.close();
  running = false;
  say(closed.closed, 'đóng ứng dụng', `còn ${closed.left} tiến trình`);
} catch (e) { say(false, 'bài thử', e.message); }
finally { if (running) await t.close().catch(() => {}); }
console.log(bad ? `${bad} bước SAI` : 'Các phần đi đúng theo trang');
process.exit(bad ? 1 : 0);
