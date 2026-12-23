// SPDX-License-Identifier: AGPL-3.0-only
// Mở từng tệp trong RaiivbovvOffice đang chạy và đo thời gian tới khi soạn được.
//   node tests/m0/open_files.mjs <editors.exe> <tệp> ...
import { spawn } from 'node:child_process';
import path from 'node:path';
import { Page, targets } from './cdp.mjs';

const [exe, ...files] = process.argv.slice(2);
const sleep = ms => new Promise(r => setTimeout(r, ms));
// Trạng thái của trình soạn thảo trong khung con: đã nạp xong và cho sửa chưa
const READY = `(() => { const a = window.Asc && (Asc.editor || Asc.spreadsheet_api && window.editor); const e = a || window.editor;
  if (!e) return null; const mask = document.querySelector('.asc-loadmask, .loadmask'); const busy = mask && mask.offsetParent !== null;
  return { loaded: !!(e.isDocumentLoadComplete ?? e.wbModel), edit: !!(e.canEdit ? e.canEdit() : true), busy, title: document.title }; })()`;

for (const file of files) {
  const name = path.basename(file), before = new Set((await targets()).map(t => t.id)), start = Date.now();
  spawn(exe, [file], { detached: true, stdio: 'ignore' }).unref();
  let target, state, page;
  while (Date.now() - start < 45000) {
    target = (await targets()).find(t => !before.has(t.id) && t.type === 'page');
    if (target) break;
    await sleep(100);
  }
  if (!target) { console.log(`SAI  ${name}: không mở được thẻ mới`); continue; }
  while (Date.now() - start < 60000) {
    try {
      page ??= await Page.open(target.id, true);
      state = await page.eval(READY, '/main/index');
      if (state?.loaded && !state.busy) break;
    } catch { page?.close(); page = undefined; }
    await sleep(150);
  }
  console.log(`${state?.loaded ? 'ĐẠT' : 'SAI'}  ${name}: soạn được sau ${((Date.now() - start) / 1000).toFixed(1)} giây ${JSON.stringify(state)}`);
  page?.close();
}
process.exit(0);
