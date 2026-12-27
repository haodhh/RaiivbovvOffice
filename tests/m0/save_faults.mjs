// SPDX-License-Identifier: AGPL-3.0-only
// Lưu khi có sự cố, trên ứng dụng thật: lệnh ghi thất bại giữa chừng, bộ chuyển bị tắt, thư mục không cho tạo tệp, ổ đầy, ổ bị
// rút, tắt ngang. Phần ổ đĩa cần quyền quản trị. Chỉ đụng tới bản sao trong thư mục kết quả.
//   node tests/m0/save_faults.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--profile smoke|qualification] [--package <zip|exe>] [--hidden]
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { backToPdfText, closeFile, positions, realTools, run } from './app_tools.mjs';
import { Page, targets } from './cdp.mjs';
import { Desk } from './desk.mjs';
import { options } from './run_app.mjs';
import { runSave } from './save_suite.mjs';

let o;
try { o = options(process.argv.slice(2)); o.command[0] = 'save_faults.mjs'; if (!['smoke', 'qualification'].includes(o.profile)) throw new Error('bộ thử này luôn chạy đủ, không nhận --only hay --unikey'); }
catch (e) { console.log(e.message); process.exit(2); }

const t = realTools(o), sleep = ms => new Promise(r => setTimeout(r, ms)), 
  // Mã định danh chứ không phải tên: máy trùng tên với tài khoản thì lệnh cấm theo tên áp vào máy, và không cấm ai cả
  user = `*${run('powershell', ['-NoProfile', '-Command', '[Security.Principal.WindowsIdentity]::GetCurrent().User.Value'], { ms: 30000 }).out.trim()}`;
const STATE = `(() => { const shown = [...document.querySelectorAll('.asc-window')].filter(e => e.getClientRects().length && e.querySelector('.dlg-btn, button[result]')), a = Asc.editor;
  return { modified: !!(a.isDocumentModified ? a.isDocumentModified() : a.asc_isDocumentModified()), busy: a.canSave === false || a.isLongAction(), alert: shown.map(e => e.innerText.replace(/\\s+/g, ' ').trim().slice(0, 200)).join(' | ') }; })()`;
let faults;
process.exitCode = await runSave(o, {
  ...t, sleep,
  faults: async () => { faults = await Desk.script('faults.ps1', ['-Folder', o.app]); },
  fault: command => faults.ask(command, 60000),
  endFaults: () => faults?.end(),
  temp: os.tmpdir(),
  room: volume => { const s = fs.statfsSync(volume); return s.bavail * s.bsize; },
  // Cấm hoặc cho lại việc tạo tệp. Cấm thì trả về lý do nếu chưa cấm được thật: phải tự tạo thử một tệp và bị từ chối
  deny: (folder, on) => {
    const r = run('icacls', on ? [folder, '/deny', `${user}:(WD,AD)`] : [folder, '/remove:d', user], { ms: 30000 }), probe = path.join(folder, 'thu-quyen.tmp');
    if (r.status) { if (on) return `icacls trả về ${r.status}: ${(r.out + r.err).trim().slice(0, 160)}`; throw new Error(`không trả lại được quyền của ${folder}`); }
    let refused = '';
    try { fs.writeFileSync(probe, 'x'); fs.rmSync(probe, { force: true }); } catch (e) { refused = e.code; }
    if (!on) { if (refused) throw new Error(`đã trả quyền mà vẫn không tạo được tệp trong ${folder}: ${refused}`); return ''; }
    return !refused ? 'đã cấm mà vẫn tạo được tệp trong thư mục' : ['EPERM', 'EACCES'].includes(refused) ? '' : `thử tạo tệp thì gặp lỗi khác: ${refused}`;
  },
  gone: async () => { for (let i = 0; await targets().then(() => true, () => false); i++) { if (i > 50) throw new Error('ứng dụng còn chạy sau khi tắt ngang'); await sleep(100); } await sleep(300); t.leave(); },
  async edit(file, kind) {
    const { id, state } = await t.open(file);
    if (!state?.loaded) throw new Error('không mở được tài liệu');
    const page = await Page.open(id, true);
    await page.focus();
    await sleep(500);
    await positions[kind](page, { sentences: 'A40' });
    let typed = 0;
    const enter = () => page.key('Enter', 'Enter', 13), open = async () => (await targets().catch(() => [])).some(x => x.id === id);
    return {
      type: async text => { if (kind === 'pdf' && typed++) await backToPdfText(page); await enter(); await page.send('Input.insertText', { text }); if (kind === 'xlsx') await enter(); await sleep(250); },
      save: () => page.key('s', 'KeyS', 83, 2),
      // Xong khi ứng dụng rảnh lại: hoặc hết dấu chưa lưu, hoặc có thông báo
      async settled() {
        await sleep(400);
        for (const start = Date.now(); ; await sleep(150)) {
          if (!await open()) return { said: 'saved', alert: '', open: false };
          const s = await page.eval(STATE, 'main/index').catch(() => ({ busy: true }));
          if (!s.busy && (!s.modified || s.alert)) { await sleep(250); const n = await page.eval(STATE, 'main/index'); return { said: n.modified ? 'unsaved' : 'saved', alert: n.alert, open: true }; }
          if (Date.now() - start > 20000) return { said: s.modified ? 'unsaved' : 'saved', alert: s.alert || '', open: true };
        }
      },
      async dismiss() {
        for (let i = 0; i < 5; i++) {
          const at = await page.eval(`(() => { const b = [...document.querySelectorAll('.asc-window')].filter(e => e.getClientRects().length).flatMap(e => [...e.querySelectorAll('.dlg-btn.primary, .dlg-btn')])[0]; if (!b) return null; const r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`, 'main/index');
          if (!at) return;
          await page.click(...at);
          await sleep(300);
        }
      },
      // Đóng thẻ rồi chọn Lưu ở hộp hỏi của Windows
      async closeAndSave() {
        await page.click(...await page.center('.toolbar .tabs li a[data-tab="file"]'));
        await page.click(...await page.center('#fm-btn-exit'));
        for (let i = 0; ; i++) {
          const { dialogs } = await t.desk().ask({ do: 'dialogs' }), yes = dialogs.flatMap(d => d.texts).find(x => /^&?(Có|Yes|Ano|Lưu|Save)$/.test(x));
          if (yes) { await t.desk().ask({ do: 'answer', text: yes.replace('&', '') }); return; }
          if (i > 50) throw new Error('không thấy hộp hỏi trước khi đóng');
          await sleep(200);
        }
      },
      // Ứng dụng báo tệp đã bị nơi khác sửa rồi mở hộp Lưu: bấm OK, nhận tên nó đề nghị. Không có thông báo nào thì trả về null
      async aside() {
        const save = x => /^&?(Lưu|Save|Uložit)$/.test(x), ok = x => /^&?OK$/.test(x);
        const wait = async (test, turns) => { for (let i = 0; i < turns; i++) { const d = (await t.desk().ask({ do: 'dialogs' })).dialogs.find(test); if (d) return d; await sleep(200); } };
        const box = await wait(d => d.texts.some(ok) && !d.texts.some(save), 40);
        if (!box) return null;
        await t.desk().ask({ do: 'shot', handle: box.handle, file: `${o.out}/dung-chung-bao.png` }).catch(() => {});
        await t.desk().ask({ do: 'answer', text: box.texts.find(ok).replace('&', '') });
        const dialog = await wait(d => d.texts.some(save), 40);
        if (!dialog) return { offered: '' };
        await t.desk().ask({ do: 'shot', handle: dialog.handle, file: `${o.out}/dung-chung-luu.png` }).catch(() => {});
        // Máy mới cài giấu đuôi tệp, khi đó ô tên không có đuôi nhưng tệp ghi ra vẫn có
        const offered = dialog.name && !/\.docx$/i.test(dialog.name) ? `${dialog.name}.docx` : dialog.name || '';
        await t.desk().ask({ do: 'answer', text: dialog.texts.find(save).replace('&', '') });
        await sleep(800);
        return { offered };
      },
      shot: file => page.shot(file).catch(() => {}),
      async close() { try { await closeFile(page); } finally { page.close(); } },
    };
  },
});
