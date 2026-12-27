// SPDX-License-Identifier: AGPL-3.0-only
// Các công cụ thật cho app_suite.mjs: mở ứng dụng, điều khiển trang qua cổng gỡ lỗi, gọi Python, WPS và Windows.
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Page, targets } from './cdp.mjs';
import { Desk } from './desk.mjs';
import { ready } from './open_files.mjs';
import { typeAll } from './typing_sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
export const catalog = JSON.parse(fs.readFileSync(path.join(here, 'catalog.json'), 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));

// Chạy một chương trình có thời hạn. status là null khi bị dừng vì quá giờ hoặc không chạy được.
export function run(cmd, args, { ms = 120000, env = {} } = {}) {
  const r = spawnSync(cmd, args, { encoding: 'utf8', timeout: ms, killSignal: 'SIGKILL', windowsHide: true, maxBuffer: 64 << 20, env: { ...process.env, PYTHONUTF8: '1', ...env } });
  return { status: r.status, out: r.stdout || '', err: r.stderr || (r.error ? String(r.error.message) : ''), timedOut: r.error?.code === 'ETIMEDOUT' };
}
export const python = (script, ...args) => run(process.env.PYTHON || 'python', [path.join(here, script), ...args]);
export const powershell = (script, args, ms) => run('powershell', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(here, script), ...args], { ms });

// Máy in có sẵn của Windows, hỏi nơi lưu rồi ghi ra PDF. Bộ thử không bao giờ in ra máy in khác.
const PRINTER = 'Microsoft Print to PDF';
const TILE = { docx: 'newDoc', xlsx: 'newXlsx', pptx: 'newPptx', pdf: 'newForm' };
export const homePage = async () => Page.open((await targets()).find(t => t.url.includes('index.html?') && !t.url.includes('doctype')).id, true);

const HOME = '.toolbar .tabs li a[data-tab="home"]';          // khi thanh thu gọn, không thẻ nào mang dấu đang chọn

// Bấm một lệnh trên thanh công cụ. Thanh đang thu gọn thì mở thẻ ra trước. Cửa sổ hẹp giấu bớt lệnh vào nút "Thêm"
// ở cuối thẻ, nên không thấy nút thì mở menu đó. selector viết từ .toolbar trở vào.
export async function command(page, selector, ms = 15000) {
  const seen = s => page.eval(`[...document.querySelectorAll(${JSON.stringify(s)})].some(e => e.offsetParent && !e.disabled && !e.classList.contains('disabled') && e.getBoundingClientRect().width > 0)`, 'main/index');
  const folded = () => page.eval(`(() => { const t = document.querySelector('.toolbar'); return t.classList.contains('folded') && !t.classList.contains('expanded'); })()`, 'main/index');
  const start = Date.now();
  for (;;) {
    if (await folded()) { await page.click(...await page.center(HOME, 3000)); await sleep(400); }
    // Lệnh dùng chung cho mọi thẻ nằm trong .panel.static, không phải trong thẻ đang chọn
    if (await seen(`.toolbar .panel ${selector}`)) { await page.click(...await page.center(`.toolbar .panel ${selector}`)); return 'thanh công cụ'; }
    if (await seen(`.toolbar .more-container ${selector}`)) { await page.click(...await page.center(`.toolbar .more-container ${selector}`)); return 'menu Thêm'; }
    if (await seen('.toolbar .panel.active .slot-btn-more button')) { await page.click(...await page.center('.toolbar .panel.active .slot-btn-more button')); await sleep(400); if (await seen(`.toolbar .more-container ${selector}`)) continue; }
    if (Date.now() - start > ms) throw new Error(`không thấy lệnh ${selector}, kể cả trong menu Thêm`);
    await sleep(150);
  }
}

// Thu gọn hoặc mở lại thanh công cụ như người dùng: bấm đúp vào thẻ đang chọn
export async function fold(page, on) {
  const is = () => page.eval(`document.querySelector('.toolbar').classList.contains('folded')`, 'main/index');
  if (await is() === on) return;
  if (on) { await page.click(...await page.center(HOME)); await sleep(500); }   // phải đang ở thẻ này thì bấm đúp mới thu gọn
  await page.click(...await page.center(HOME), 2);
  await sleep(700);
  if (await is() !== on) throw new Error(`thanh công cụ không ${on ? 'thu gọn' : 'mở lại'} được`);
}

// Chuyển tới một ô: gõ địa chỉ vào ô tên ở góc trái rồi Enter
export async function goTo(page, cell) {
  await page.click(...await page.center('#ce-cell-name'));
  await page.key('a', 'KeyA', 65, 2);
  await page.send('Input.insertText', { text: cell });
  await page.key('Enter', 'Enter', 13);
  await sleep(300);
}

// Khung chữ mới nằm dưới phần chữ có sẵn của phieu-thu.pdf, tính bằng mm trên trang rồi đổi ra điểm trên màn hình.
// Trang đang hiện ở đâu, phóng to bao nhiêu cũng được, miễn khung nằm trọn trong vùng nhìn thấy.
export const BOX = { x: 22, y: 90, w: 165, h: 28 };
export async function addPdfText(page, box = BOX, index = 0) {
  const on = `document.querySelector('#slot-btn-tb-edit-mode button')?.classList.contains('active')`;
  if (!await page.eval(on, 'main/index')) await command(page, '#slot-btn-tb-edit-mode button');
  for (const start = Date.now(); !await page.eval(`${on} && !!document.querySelector('.pdfedit .slot-instext button.inner-box-icon')`, 'main/index'); await sleep(100)) if (Date.now() - start > 15000) throw new Error('chế độ sửa PDF không bật được');
  const where = await command(page, '.pdfedit .slot-instext button.inner-box-icon');
  await sleep(600);
  const at = await page.eval(`(() => { const v = Asc.editor.getDocumentRenderer(), r = document.querySelector('#id_viewer').getBoundingClientRect(), p = (x, y) => { const c = v.ConvertCoordsToCursor(x, y, ${index}); return [r.x + c.x, r.y + c.y]; };
    return { a: p(${box.x}, ${box.y}), b: p(${box.x + box.w}, ${box.y + box.h}), view: [r.x, r.y, r.right, r.bottom] }; })()`, 'main/index');
  const [x1, y1] = at.a, [x2, y2] = at.b, [l, t, rr, bb] = at.view;
  if (x1 < l || y1 < t || x2 > rr || y2 > bb) throw new Error(`khung chữ nằm ngoài vùng nhìn thấy: ${JSON.stringify(at)}`);
  await page.drag(x1, y1, x2, y2);
  await sleep(800);
  return where;
}

// Đưa con trỏ về cuối khung chữ vừa chèn, vì sau khi lưu ứng dụng thôi chọn khung
export async function backToPdfText(page) {
  const [x, y] = await page.eval(`(() => { const r = document.querySelector('#id_viewer').getBoundingClientRect(), c = Asc.editor.getDocumentRenderer().ConvertCoordsToCursor(${BOX.x + 6}, ${BOX.y + 4}, 0); return [r.x + c.x, r.y + c.y]; })()`, 'main/index');
  await page.click(x, y);
  await sleep(250);
  await page.key('End', 'End', 35, 2);
}

// Đặt con trỏ vào chỗ còn trống của tệp mẫu
export const positions = {
  docx: async page => { await page.eval('Asc.editor.WordControl.m_oLogicDocument.MoveCursorToEndPos(); 1', 'main/index'); return { enter: true }; },
  xlsx: async (page, place) => { await goTo(page, place.sentences); return { cell: true }; },
  pptx: async page => {                                       // bấm vào khung nội dung rồi Ctrl+End
    const [x, y] = await page.eval(`(() => { const w = Asc.editor.WordControl, s = w.m_oLogicDocument.GetCurrentSlide(), b = s.cSld.spTree[1],
      c = w.m_oDrawingDocument.ConvertCoordsToCursorWR(b.x + b.extX / 2, b.y + 6, s.num), r = document.querySelector('#editor_sdk').getBoundingClientRect(); return [r.x + c.X, r.y + c.Y]; })()`, 'main/index');
    await page.click(x, y);
    await page.key('End', 'End', 35, 2);
    return { enter: true };
  },
  pdf: async page => { await addPdfText(page); return {}; },
};

// Đóng thẻ tài liệu bằng mục Đóng trong menu Tệp, chờ thẻ mất hẳn
export async function closeFile(page) {
  // Ngay sau khi lưu, ứng dụng có thể tự đóng menu Tệp vừa mở, nên không thấy mục Đóng thì mở menu lại
  for (let n = 1, at; !at; n++) {
    await page.click(...await page.center('.toolbar .tabs li a[data-tab="file"]'));
    at = await page.center('#fm-btn-exit', 2500).catch(e => { if (n === 5) throw e; });
    if (at) await page.click(...at).catch(e => { if (!/trang đã đóng/.test(e.message)) throw e; });
  }
  for (const start = Date.now(); (await targets()).some(t => t.id === page.target.id); await sleep(100)) if (Date.now() - start > 15000) throw new Error('thẻ tài liệu không đóng');
}

export function realTools(o) {
  const exe = path.join(o.app, 'editors.exe'), home = path.join(o.out, 'thu-muc-mo'), netlog = path.join(o.out, 'netlog.json');
  const port = process.env.CDP_PORT || '9333';
  let desk, server, opened = 0;
  const running = () => +run('powershell', ['-NoProfile', '-Command', "@(Get-Process editors, DesktopEditors -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($env:RBV_APP, 'OrdinalIgnoreCase') }).Count"], { ms: 60000, env: { RBV_APP: o.app } }).out.trim();

  // Gõ bằng phím thật: bộ gõ trên máy tự ghép dấu
  function realKeys(lines, options) {
    const file = path.join(o.out, 'phim.txt'), cell = options.cell;
    fs.writeFileSync(file, lines.join('\n') + '\n');
    let from = 1, first = cell ? 'Escape' : options.enter ? 'Enter' : 'End';
    for (let turn = 1; ; turn++) {
      const r = powershell('real_keys.ps1', ['-App', o.app, '-Keys', file, '-From', String(from), '-First', first], 180000);
      if (r.status === 0) return;
      const text = (r.out + r.err).trim();
      if (r.status !== 4 || turn === 8) throw new Error(`gõ phím thật: ${text}`);
      from = +text.match(/DỪNG (\d+)/)[1];                    // gõ lại cả câu dang dở, trên dòng mới hoặc trong ô đó
      if (!cell) first = 'Enter';
    }
  }

  return {
    say: text => console.log(text), now: Date.now, catalog, python, netlog,
    isRunning: async () => running() > 0 || targets().then(() => true, () => false),
    async start(log = netlog) {
      fs.rmSync(log, { force: true });
      // Mở từ một thư mục trống, như khi bấm đúp vào tài liệu. Tiến trình con vừa bị tắt ngang có thể còn giữ thư mục này thêm một lúc
      fs.rmSync(home, { recursive: true, force: true, maxRetries: 20, retryDelay: 250 });
      fs.mkdirSync(home, { recursive: true });
      desk = await Desk.open(o.app, o.hidden ? 'RaiivbovvOfficeThu' : '');
      opened = Date.now();
      await desk.run(exe, [`--remote-debugging-port=${port}`, '--remote-allow-origins=*', `--log-net-log=${log}`, '--net-log-capture-mode=Everything'], home);
      while (!await targets().then(t => t.length, () => 0)) { if (Date.now() - opened > 60000) throw new Error('ứng dụng không mở trong 60 giây'); await sleep(100); }
      const seconds = (Date.now() - opened) / 1000;
      await sleep(3000);
      if (o.window) await desk.size(...o.window.split('x').map(Number));
      return { seconds };
    },
    // Gửi một yêu cầu từ trang của chính ứng dụng tới máy chủ thử trên máy này. Nhật ký phải thấy nó thì mới đáng tin.
    async control() {
      let seen = 0;
      server = http.createServer((q, r) => { seen++; r.end('ok'); });
      await new Promise(ok => server.listen(0, '127.0.0.1', ok));
      const address = `127.0.0.1:${server.address().port}/doi-chung`;
      const page = await Page.open((await targets()).find(t => t.type === 'page').id, true);
      await page.eval(`await fetch('http://${address}', { mode: 'no-cors' }).then(() => 1, () => 0)`).catch(() => 0);
      for (let i = 0; !seen && i < 50; i++) await sleep(100);
      page.close();
      server.close();
      return address;
    },
    async open(file) {
      const before = new Set((await targets()).map(t => t.id)), start = Date.now();
      await desk.run(exe, [file], home);
      return ready(before, start);
    },
    desk: () => desk,
    leave: () => desk?.end(),                                 // ứng dụng đã bị tắt ngang, chỉ còn màn hình ẩn
    size: (w, h) => desk.size(w, h).then(() => sleep(1200)),
    closePage: closeFile,
    async edit({ page: id, kind, method, file, keys, place, picture, folded = false, after }) {
      const page = await Page.open(id, true);
      const type = (lines, options) => o.method ? realKeys(lines, options) : typeAll(page, lines, method, options);
      try {
        await page.focus();
        if (kind === 'pdf') await fold(page, folded);         // lần trước để trạng thái nào thì ứng dụng nhớ trạng thái đó
        const options = await positions[kind](page, place);
        await type(keys.sentences, options);
        if (kind === 'xlsx') { await goTo(page, place.cells); await type(keys.cells, options); }
        await sleep(300);
        const saved = await page.save(file);
        await page.shot(picture);
        if (folded) await fold(page, false);                  // thiết lập này được nhớ cho lần sau
        await after?.(page);
        await closeFile(page);
        return saved;
      } catch (e) { await page.shot(picture).catch(() => {}); throw e; }
      finally { page.close(); }
    },
    // Tạo tài liệu mới từ trang chủ, gõ, rồi lưu qua hộp Lưu của Windows
    async create({ kind, method, file, keys, picture }) {
      const home = await homePage(), before = new Set((await targets()).map(t => t.id)), start = Date.now();
      const at = await home.eval(`(() => { const r = document.querySelector('[l10n="${TILE[kind]}"]')?.getBoundingClientRect(); return r && [r.x + r.width / 2, r.y - 40]; })()`);
      if (!at) { home.close(); throw new Error('trang chủ không có ô tạo tài liệu này'); }
      await home.click(...at);
      home.close();
      const { id, state } = await ready(before, start);
      if (!state?.loaded) throw new Error('tài liệu mới không mở');
      const page = await Page.open(id, true);
      try {
        await sleep(500);
        await page.focus();
        if (kind === 'pptx') await positions.pptx(page);            // khung phụ đề: trong khung tiêu đề, Enter chỉ xuống dòng chứ không sang đoạn
        await typeAll(page, keys.sentences, method, kind === 'xlsx' ? { cell: true } : {});
        await sleep(300);
        await page.key('s', 'KeyS', 83, 2);
        await this.pickFile(file, 'hộp Lưu');
        await page.shot(picture);
        await closeFile(page);
      } catch (e) { await page.shot(picture).catch(() => {}); throw e; }
      finally { page.close(); }
    },
    // Điền đường dẫn vào hộp Mở hoặc Lưu đang chờ, rồi chờ tệp được ghi xong. textOnly: lưu ra dạng chỉ giữ chữ, ứng dụng hỏi thêm một lần và người dùng bấm OK
    async pickFile(file, what, { textOnly = false } = {}) {
      let picked = 0;
      const begun = Date.now();
      for (const start = Date.now(); !picked; await sleep(200)) {
        if (Date.now() - start > 20000) throw new Error(`không thấy ${what}`);
        picked = (await desk.ask({ do: 'file', file })).picked;
      }
      for (let start = Date.now(), last = 0, same = 0; same < 4; await sleep(200)) {
        const size = fs.existsSync(file) ? fs.statSync(file).size : 0;
        same = size && size === last ? same + 1 : 0;
        last = size;
        if (textOnly && !size && (await desk.ask({ do: 'dialogs' })).dialogs.some(d => d.title === 'RaiivbovvOffice' && d.texts.length === 2 && d.texts.some(x => /^&?OK$/.test(x)))) { await desk.ask({ do: 'answer', text: 'OK' }); textOnly = false; }
        if (Date.now() - start > 40000) {
          const { dialogs = [] } = await desk.ask({ do: 'dialogs' }).catch(() => ({}));
          // Có khi hộp nhận một tên khác và tệp nằm ở chỗ khác
          const near = [...new Set([...['Documents', 'Desktop', 'Downloads'].map(d => path.join(os.homedir(), d)), home, o.out, path.dirname(file)])].flatMap(d => { try { return fs.readdirSync(d).map(f => path.join(d, f)).filter(f => fs.statSync(f).isFile() && fs.statSync(f).mtimeMs > begun - 2000); } catch { return []; } });
          throw new Error(`${what}: tệp không được ghi${near.length ? `, mới có: ${near.join(', ').slice(0, 300)}` : ''}${dialogs.length ? `, đang hiện ${dialogs.map(d => `"${[d.title, ...d.texts].join(' | ').replace(/\s+/g, ' ').slice(0, 300)}"`).join(' và ')}` : ''}`);
        }
      }
    },
    // In bằng bảng In của ứng dụng. Trả về false khi máy không có máy in PDF của Windows.
    async print(page, file) {
      const seen = () => page.eval(`(() => ({ value: [...document.querySelectorAll('#print-combo-printer input')].find(e => e.offsetParent)?.value, list: [...document.querySelectorAll('#print-combo-printer li')].map(e => e.innerText.trim()) }))()`, 'main/index');
      await page.focus();
      await page.key('p', 'KeyP', 80, 2);
      let now = {};
      for (const start = Date.now(); !now.list?.includes(PRINTER); await sleep(250)) { now = await seen(); if (Date.now() - start > 20000) return false; }
      if (now.value !== PRINTER) {
        await page.click(...await page.center('#print-combo-printer button'));
        await sleep(400);
        await page.click(...await page.eval(`(() => { const r = [...document.querySelectorAll('#print-combo-printer li')].find(e => e.innerText.trim() === ${JSON.stringify(PRINTER)}).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`, 'main/index'));
        await sleep(500);
        now = await seen();
      }
      if (now.value !== PRINTER) throw new Error(`không chọn được ${PRINTER}, nên không in`);
      fs.rmSync(file, { force: true });
      // Ở cỡ cửa sổ mặc định, nút In của trình PDF nằm dưới mép bảng
      await page.eval(`(() => { const b = [...document.querySelectorAll('#print-btn-print, #print-btn-print-0, #print-btn-print-1')].find(e => e.offsetParent), box = b?.closest('.ps-container');
        if (box) box.scrollTop += Math.max(0, b.getBoundingClientRect().bottom - box.getBoundingClientRect().bottom + 10); return 1; })()`, 'main/index');
      await sleep(300);
      await page.click(...await page.center('#print-btn-print, #print-btn-print-0, #print-btn-print-1'));
      try { await this.pickFile(file, 'hộp lưu bản in'); } catch (e) { await page.shot(file.replace(/\.pdf$/, '-loi.png')); throw e; }
      return true;
    },
    // Đi qua mọi mục đang hiện ở cột trái của trang chủ, trả về tên các mục
    async tour() {
      const home = await homePage(), names = [];
      const items = await home.eval(`[...document.querySelectorAll('.tool-menu a[action]')].filter(a => a.offsetParent).map(a => a.getAttribute('action'))`);
      for (const action of items) {
        const at = await home.eval(`(() => { const r = document.querySelector('.tool-menu a[action="${action}"]').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
        if (action === 'open') continue;                      // mục này mở hộp chọn tệp của Windows
        await home.click(...at);
        await sleep(2000);
        await home.shot(path.join(o.out, `trang-chu-${action.replace(/\W/g, '-')}.png`));
        names.push(action);
      }
      if (items.length) await home.click(...await home.eval(`(() => { const r = document.querySelector('.tool-menu a[action="${items[0]}"]').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`));
      home.close();
      return names;
    },
    // Gửi một yêu cầu từ trang của chính ứng dụng. Trả về true khi nó tới nơi.
    async request(url) {
      const home = await homePage();
      // Phải có await trong biểu thức: không có thì CDP trả về lời hứa còn dở, và lúc nào cũng thành "đi được"
      const went = await home.eval(`await fetch(${JSON.stringify(url)}, { mode: 'no-cors', cache: 'no-store' }).then(() => true, () => false)`).finally(() => home.close());
      if (typeof went !== 'boolean') throw new Error('không biết yêu cầu có đi được không');
      return went;
    },
    settle: () => sleep(Math.max(0, 90000 - (Date.now() - opened))),  // bộ cập nhật của Chromium gọi lần hai sau đúng một phút
    async close() {
      const start = Date.now();
      let left = 0, asks;
      if (desk) {
        await desk.ask({ do: 'close' }).catch(() => {});       // như người dùng bấm nút X, để Chromium ghi nốt nhật ký
        do { await sleep(300); left = (await desk.ask({ do: 'count' }).catch(() => ({ count: -1 }))).count; } while (left && Date.now() - start < 20000);
        // Còn hộp thông báo đang chờ thì chụp lại, để biết vì sao ứng dụng chưa đóng
        if (left) for (const d of (await desk.ask({ do: 'dialogs' }).catch(() => ({ dialogs: [] }))).dialogs) { asks = 'hop-thong-bao.png'; await desk.ask({ do: 'shot', handle: d.handle, file: path.join(o.out, asks) }).catch(() => {}); }
        desk.end();
      }
      const seconds = (Date.now() - start) / 1000;
      if (left) powershell('stop_app.ps1', ['-Folder', o.app], 60000);
      return { closed: left === 0, left, seconds, asks };
    },
    strays: () => [...fs.readdirSync(home), ...fs.readdirSync(o.app).filter(f => f.endsWith('.log') && fs.statSync(path.join(o.app, f)).mtimeMs > opened)],
    async wps(files, method) {
      const list = path.join(o.out, `wps-${method}-danh-sach.json`), out = path.join(o.out, `wps-${method}.json`);
      fs.writeFileSync(list, JSON.stringify(files.map(f => path.resolve(f))));
      const r = powershell('wps_reopen.ps1', ['-List', list, '-Out', out], 180000);
      if (r.timedOut && fs.existsSync(`${out}.pid`)) for (const id of fs.readFileSync(`${out}.pid`, 'utf8').split('\n').filter(Boolean)) { try { process.kill(+id); } catch { /* đã tắt */ } }
      if (!fs.existsSync(out)) return { problem: r.timedOut ? 'WPS không trả lời trong 3 phút, đã tắt phiên thử' : `wps_reopen.ps1 lỗi: ${(r.err || r.out).trim().split('\n')[0]}` };
      const c = python('reopen_check.py', out);
      try { const v = JSON.parse(c.out.trim()); v.version = v.version || ''; return r.timedOut ? { ...v, problem: 'WPS treo giữa chừng, đã tắt phiên thử' } : v; } catch { return { problem: `reopen_check.py lỗi: ${(c.err || c.out).trim().split('\n').at(-1)}` }; }
    },
    async pdf(file, method) {
      const png = path.join(o.out, `${method}-windows.png`);
      const r = powershell('pdf_windows.ps1', ['-Path', file, '-Png', png], 90000);
      if (r.timedOut) return { status: 'BLOCKED', reason: 'bộ đọc PDF của Windows không trả lời' };
      if (r.status !== 0) return { status: 'FAIL', reason: r.out.trim() || r.err.trim().split('\n')[0] };
      const c = python('render_check.py', file, png);
      try { return JSON.parse(c.out.trim()); } catch { return { status: 'BLOCKED', reason: `render_check.py lỗi: ${(c.err || c.out).trim().split('\n').at(-1)}` }; }
    },
  };
}
