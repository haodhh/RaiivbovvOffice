// SPDX-License-Identifier: AGPL-3.0-only
// Đo mọi thứ ứng dụng gửi ra mạng và thử làm việc khi không có mạng. Cần quyền quản trị, nên chỉ chạy trên máy thử.
//   node tests/m0/network.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--profile smoke|qualification] [--package <zip|exe>] [--idle 15]
// Lượt này: hồ sơ mới 90 giây, đi qua trang chủ, mở gõ lưu in đủ bốn loại, để yên --idle phút, hồ sơ cũ 90 giây, rồi chặn
// ứng dụng ở tường lửa và tạo, lưu, mở lại đủ bốn loại. Hồ sơ đang có được cất đi trong lúc thử rồi trả lại.
import path from 'node:path';
import { closeFile, powershell, realTools } from './app_tools.mjs';
import { Page } from './cdp.mjs';
import { runNetwork } from './network_suite.mjs';
import { options } from './run_app.mjs';

let o;
try {
  const args = process.argv.slice(2), i = args.indexOf('--idle'), idle = i < 0 ? 15 : +args.splice(i, 2)[1];
  if (!(idle > 0)) throw new Error('--idle cần số phút');
  o = { ...options(args), idle };
  o.command = ['network.mjs', ...process.argv.slice(2)];
  if (!['smoke', 'qualification'].includes(o.profile)) throw new Error('bộ thử này luôn chạy đủ, không nhận --only hay --unikey');
} catch (e) { console.log(e.message); process.exit(2); }

const t = realTools(o), etl = path.join(o.out, 'mang.etl'), said = r => (r.out.trim() || r.err.trim().split('\n')[0] || `mã ${r.status}`);
process.exitCode = await runNetwork(o, {
  ...t,
  start: log => t.start(path.join(o.out, log)),
  sleep: ms => new Promise(r => setTimeout(r, ms)),
  closeById: async id => { const page = await Page.open(id, true); try { await closeFile(page); } finally { page.close(); } },
  profile(what, quiet) {
    const folder = path.join(o.out, 'ho-so-cu'), r = powershell('fresh_profile.ps1', ['-Folder', folder, what], 60000);
    if (r.status === 0) return '';
    if (quiet) return `CHƯA TRẢ LẠI hồ sơ cũ, nó đang ở ${folder}: ${said(r)}`;
    throw new Error(`không cất được hồ sơ cũ: ${said(r)}`);
  },
  // Trả về lý do khi không làm được, chuỗi rỗng khi được
  trace(what) {
    const r = powershell('net_trace.ps1', ['-Etl', etl, what, '-App', o.app, '-Report', path.join(o.out, 'mang-windows.json')], 600000);
    return r.status === 0 ? '' : said(r);
  },
  block(what) { const r = powershell('block_app.ps1', ['-App', o.app, what], 120000); return r.status === 0 ? '' : said(r); },
});
