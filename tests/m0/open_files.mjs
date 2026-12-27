// SPDX-License-Identifier: AGPL-3.0-only
// Mở từng tệp trong RaiivbovvOffice đang chạy và đo thời gian tới khi soạn được.
//   node tests/m0/open_files.mjs <editors.exe> <tệp> ...
import { spawn } from 'node:child_process';
import path from 'node:path';
import { Page, targets } from './cdp.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
// Trạng thái của trình soạn thảo trong khung con: đã nạp xong và cho sửa chưa
const READY = `(() => { const a = window.Asc && (Asc.editor || Asc.spreadsheet_api && window.editor); const e = a || window.editor;
  if (!e) return null; const mask = document.querySelector('.asc-loadmask, .loadmask'); const busy = mask && mask.offsetParent !== null;
  return { loaded: !!(e.isDocumentLoadComplete ?? e.wbModel), edit: !!(e.canEdit ? e.canEdit() : true), busy, title: document.title }; })()`;

// Chờ thẻ tài liệu mới hiện ra và soạn được. before: các trang đã có từ trước, start: lúc bắt đầu mở. fresh: ứng dụng
// cũng vừa được mở cùng tài liệu, nên cổng gỡ lỗi có thể chưa sẵn sàng và phải chừa trang chủ ra.
// Trả về mã trang, trạng thái và số giây tới khi soạn được.
export async function ready(before, start, fresh = false) {
  let target, state, page;
  while (Date.now() - start < 45000) {
    const all = fresh ? await targets().catch(() => []) : await targets();
    target = all.find(t => !before.has(t.id) && t.type === 'page' && (!fresh || t.url.includes('doctype')));
    if (target) break;
    await sleep(100);
  }
  if (!target) return { state: null, seconds: (Date.now() - start) / 1000 };
  while (Date.now() - start < 60000) {
    try {
      page ??= await Page.open(target.id, true);
      state = await page.eval(READY, '/main/index');
      if (state?.loaded && !state.busy) break;
    } catch { page?.close(); page = undefined; }
    await sleep(150);
  }
  page?.close();
  return { id: target.id, state, seconds: (Date.now() - start) / 1000 };
}

export async function openFile(exe, file) {
  const before = new Set((await targets()).map(t => t.id)), start = Date.now();
  spawn(exe, [file], { detached: true, stdio: 'ignore' }).unref();
  return ready(before, start);
}

if (process.argv[1]?.endsWith('open_files.mjs')) {
  const [exe, ...files] = process.argv.slice(2);
  for (const file of files) {
    const { id, state, seconds } = await openFile(exe, file);
    console.log(`${state?.loaded ? 'ĐẠT' : 'SAI'}  ${path.basename(file)}: ${id ? `soạn được sau ${seconds.toFixed(1)} giây ${JSON.stringify(state)}` : 'không mở được thẻ mới'}`);
  }
  process.exit(0);
}
