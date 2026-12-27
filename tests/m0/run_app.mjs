// SPDX-License-Identifier: AGPL-3.0-only
// Thử cả bốn trình soạn thảo của một bản cài trong một lệnh, không cần người bấm:
// mở tệp mẫu, gõ 20 câu Telex rồi VNI, lưu, đọc lại từ đĩa, nhờ WPS và Windows mở lại, đo mạng.
//   node tests/m0/run_app.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [tùy chọn]
//     --profile smoke|qualification   smoke (mặc định) chạy được khi máy không có WPS và không dùng để nghiệm thu
//     --package <zip|exe>             gói mà bản này đi ra, để hồ sơ truy được nguồn; bắt buộc khi nghiệm thu
//     --only xlsx,docx                chỉ chạy vài loại tệp, để chẩn đoán
//     --unikey telex|vni              gõ bằng phím thật qua bộ gõ đang bật trên máy, theo kiểu gõ mà nó đang đặt
//     --hidden                        chạy trên một màn hình ẩn, không làm phiền người đang dùng máy
//     --window 1024x768               cỡ cửa sổ; --minutes 25 thời hạn của cả lượt
// Ứng dụng chạy đúng như người dùng mở, không có cờ chặn mạng nào. Phím là giả lập, xem typing_sim.mjs. Với --unikey,
// cửa sổ thử lên trên cùng khoảng 15 giây cho mỗi tệp; động vào chuột là nó dừng, máy rảnh lại thì gõ tiếp.
// Kết quả: results.json, summary.md, manifest.json, ket-qua.txt. Mã thoát như report.py.
import path from 'node:path';
import { runSuite } from './app_suite.mjs';
import { realTools } from './app_tools.mjs';

export function options(argv) {
  const args = [...argv], o = { profile: '', only: [], method: '', pack: '', hidden: false, window: '', minutes: 25, command: ['run_app.mjs', ...argv] };
  const take = name => { const i = args.indexOf(name); if (i < 0) return ''; const [, v] = args.splice(i, 2); if (!v || v.startsWith('--')) throw new Error(`${name} cần giá trị`); return v; };
  const flag = name => { const i = args.indexOf(name); if (i >= 0) args.splice(i, 1); return i >= 0; };
  o.profile = take('--profile'); o.only = take('--only').split(',').filter(Boolean); o.method = take('--unikey'); o.pack = take('--package');
  o.hidden = flag('--hidden'); o.window = take('--window'); o.minutes = +(take('--minutes') || o.minutes);
  if (args.length !== 3 || args.some(a => a.startsWith('--'))) throw new Error('cần đúng ba thư mục: bản cài, tệp mẫu, kết quả');
  [o.app, o.samples, o.out] = args.map(p => path.resolve(p));
  if (!['', 'smoke', 'qualification'].includes(o.profile)) throw new Error('--profile chỉ nhận smoke hoặc qualification');
  if (!['', 'telex', 'vni'].includes(o.method)) throw new Error('--unikey chỉ nhận telex hoặc vni');
  if (o.window && !/^\d+x\d+$/.test(o.window)) throw new Error('--window có dạng 1024x768');
  if (o.profile === 'qualification' && (o.only.length || o.method)) throw new Error('nghiệm thu chạy đủ mọi mục, không đi cùng --only hay --unikey');
  if (o.method && o.hidden) throw new Error('bộ gõ thật chỉ gõ được vào màn hình đang hiện, không đi cùng --hidden');
  o.profile = o.method ? 'real-keys' : o.only.length ? 'selection' : o.profile || 'smoke';
  if (o.pack) o.pack = path.resolve(o.pack);
  return o;
}

if (process.argv[1]?.endsWith('run_app.mjs')) {
  let o;
  try { o = options(process.argv.slice(2)); } catch (e) { console.log(`${e.message}\nnode tests/m0/run_app.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--profile smoke|qualification] [--package <zip|exe>] [--only xlsx,docx] [--unikey telex|vni] [--hidden] [--window 1024x768]`); process.exit(2); }
  // Không gọi process.exit khi các kết nối còn đang đóng: Node trên Windows có thể dừng với mã khác
  process.exitCode = await runSuite(o, realTools(o));
}
