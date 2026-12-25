// SPDX-License-Identifier: AGPL-3.0-only
// Thử cả bốn trình soạn thảo của một bản cài trong một lệnh, không cần người bấm:
// mở tệp mẫu, gõ 20 câu Telex rồi VNI, lưu, đọc lại từ đĩa, nhờ WPS và Windows mở lại, đo mạng.
//   node tests/m0/run_app.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả>
// Ứng dụng chạy đúng như người dùng mở, không có cờ chặn mạng nào. Phím là giả lập, xem typing_sim.mjs.
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Page, targets } from './cdp.mjs';
import { openFile } from './open_files.mjs';
import { typeAll } from './typing_sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const [app, samples, out] = process.argv.slice(2).map(p => path.resolve(p));
if (!out) { console.log('node tests/m0/run_app.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả>'); process.exit(2); }
const exe = path.join(app, 'editors.exe'), log = path.join(out, 'netlog.json');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const lines = [];
let failed = 0;
const say = text => { console.log(text); lines.push(text); };
const test = (ok, text) => { failed += !ok; say(`${ok ? 'ĐẠT' : 'SAI'}  ${text}`); };
const run = (cmd, args) => spawnSync(cmd, args, { encoding: 'utf8', env: { ...process.env, PYTHONUTF8: '1' } });
const python = (...args) => run('python', [path.join(here, args[0]), ...args.slice(1)]);
const powershell = (file, ...args) => run('powershell', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(here, file), ...args]);

// Chuyển tới một ô: gõ địa chỉ vào ô tên ở góc trái rồi Enter
async function goTo(page, cell) {
  await page.click(...await page.center('#ce-cell-name'));
  await page.key('a', 'KeyA', 65, 2);
  await page.send('Input.insertText', { text: cell });
  await page.key('Enter', 'Enter', 13);
  await sleep(300);
}

// Đặt con trỏ vào chỗ còn trống của tệp mẫu
const place = {
  '.docx': async page => { await page.eval('Asc.editor.WordControl.m_oLogicDocument.MoveCursorToEndPos(); 1', 'main/index'); return { enter: true }; },
  '.xlsx': page => goTo(page, 'A40'),
  '.pptx': async page => {                                // bấm vào khung nội dung rồi Ctrl+End
    const [x, y] = await page.eval(`(() => { const w = Asc.editor.WordControl, s = w.m_oLogicDocument.GetCurrentSlide(), b = s.cSld.spTree[1],
      c = w.m_oDrawingDocument.ConvertCoordsToCursorWR(b.x + b.extX / 2, b.y + 6, s.num), r = document.querySelector('#editor_sdk').getBoundingClientRect(); return [r.x + c.X, r.y + c.Y]; })()`, 'main/index');
    await page.click(x, y);
    await page.key('End', 'End', 35, 2);
    return { enter: true };
  },
  '.pdf': async page => {                                 // bật sửa PDF, chọn Hộp văn bản, kéo một khung dưới phần chữ
    await page.click(...await page.center('#slot-btn-tb-edit-mode button'));
    await page.click(...await page.center('.pdfedit .slot-instext button.inner-box-icon'));
    await sleep(600);
    const [cx] = await page.center('#editor_sdk');
    await page.drag(cx - 370, 500, cx + 365, 640);
    await sleep(800);
  },
};

// Ứng dụng chỉ chạy một phiên: nếu người dùng đang mở nó thì phép thử sẽ rơi vào cửa sổ của họ
const open = run('powershell', ['-NoProfile', '-Command', `@(Get-Process editors -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq '${exe}' }).Count`]).stdout.trim();
if (open !== '0' || await targets().then(() => true, () => false)) { console.log('Hãy đóng RaiivbovvOffice rồi chạy lại.'); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
fs.rmSync(log, { force: true });
const files = fs.readdirSync(samples).filter(f => place[path.extname(f)]).sort();
const version = run('powershell', ['-NoProfile', '-Command', `(Get-Item '${exe}').VersionInfo.FileVersion`]).stdout.trim();
say(`RaiivbovvOffice ${version} ở ${app}`);
const started = Date.now();
spawn(exe, ['--remote-debugging-port=' + (process.env.CDP_PORT || '9333'), '--remote-allow-origins=*', `--log-net-log=${log}`, '--net-log-capture-mode=Everything'], { detached: true, stdio: 'ignore' }).unref();
while (!await targets().then(t => t.length, () => 0)) { if (Date.now() - started > 60000) throw new Error('ứng dụng không mở'); await sleep(100); }
say(`Cửa sổ mở sau ${((Date.now() - started) / 1000).toFixed(1)} giây`);
await sleep(3000);

try {
  for (const method of ['telex', 'vni']) {
    const dir = path.join(out, method), read = (...set) => python('typing_kit.py', 'keys', method, ...set).stdout.split(/\r?\n/).filter(Boolean);
    const keys = read(), cells = read('o');
    fs.mkdirSync(dir, { recursive: true });
    for (const name of files) {
      const file = path.join(dir, name), kind = path.extname(name);
      fs.copyFileSync(path.join(samples, name), file);
      const { id, state, seconds } = await openFile(exe, file);
      if (!state?.loaded) { test(false, `${method} ${name}: không mở được`); continue; }
      const page = await Page.open(id, true);
      try {
        await page.focus();
        const options = await place[kind](page) || {};
        await typeAll(page, keys, method, options);
        if (kind === '.xlsx') { await goTo(page, 'K2'); await typeAll(page, cells, method); }
        const saved = await page.save(file);
        await page.shot(path.join(out, `${method}-${kind.slice(1)}.png`));
        const check = python('typing_kit.py', 'check', '--app', app, file);
        test(check.status === 0 && saved.saved, `${method.padEnd(5)} ${check.stdout.trim() || check.stderr.trim()} | mở ${seconds.toFixed(1)} giây, lưu ${saved.ms} ms`);
        if (kind === '.xlsx') { const near = python('typing_kit.py', 'check', '--o', file); test(near.status === 0, `${method.padEnd(5)} ${near.stdout.trim() || near.stderr.trim()}`); }
      } catch (e) { test(false, `${method} ${name}: ${e.message}`); }
      page.close();
    }
  }
} finally {
  await sleep(Math.max(0, 90000 - (Date.now() - started)));  // bộ cập nhật của Chromium gọi lần hai sau đúng một phút
  // Đóng như người dùng bấm nút X, để Chromium ghi nốt nhật ký
  run('powershell', ['-NoProfile', '-Command', `Get-Process editors -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq '${exe}' -and $_.MainWindowHandle -ne 0 } | ForEach-Object { [void]$_.CloseMainWindow() }; Start-Sleep 4`]);
  powershell('stop_app.ps1', '-Folder', app);
}
const net = python('read_netlog.py', log).stdout.trim();
test(/^0 yêu cầu ra ngoài/.test(net), `mạng: ${net}`);

for (const method of ['telex', 'vni']) {
  const dir = path.join(out, method), office = files.filter(f => !f.endsWith('.pdf')).map(f => `'${path.join(dir, f)}'`);
  const wps = run('powershell', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', `if ([type]::GetTypeFromProgID('KWPS.Application')) { & '${path.join(here, 'wps_reopen.ps1')}' -Path ${office.join(',')} } else { 'khong co WPS' }`]).stdout.trim();
  if (/^khong co WPS/.test(wps)) say('BỎ   máy này không có WPS để mở lại');
  else test(!/^LOI/m.test(wps) && (wps.match(/^OK/gm) || []).length === office.length, `WPS mở lại ${(wps.match(/^OK/gm) || []).length}/${office.length} tệp ${method}${/^LOI/m.test(wps) ? '\n' + wps : ''}`);
  for (const f of files.filter(f => f.endsWith('.pdf'))) {
    const r = powershell('pdf_windows.ps1', '-Path', path.join(dir, f), '-Png', path.join(out, `${method}-windows.png`));
    test(r.status === 0, `Windows mở lại PDF ${method}: ${r.stdout.trim()}`);
  }
}
say(failed ? `${failed} mục SAI` : 'Tất cả đạt');
fs.writeFileSync(path.join(out, 'ket-qua.txt'), lines.join('\n') + '\n');
process.exit(failed ? 1 : 0);
