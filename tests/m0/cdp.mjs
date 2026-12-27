// SPDX-License-Identifier: AGPL-3.0-only
// Nối vào RaiivbovvOffice đang chạy với --remote-debugging-port để đọc và điều khiển giao diện.
//
//   node tests/m0/cdp.mjs list
//   node tests/m0/cdp.mjs eval <phần địa chỉ> <biểu thức JS>       chạy trong trang có địa chỉ chứa chuỗi đó
//   node tests/m0/cdp.mjs shot <phần địa chỉ> <tệp.png>
// Cổng lấy từ biến môi trường CDP_PORT (mặc định 9333).
import fs from 'node:fs';

const PORT = process.env.CDP_PORT || '9333';

export async function targets() {
  const r = await fetch(`http://127.0.0.1:${PORT}/json/list`);
  return r.json();
}

export class Page {
  static async open(match, byId = false) {
    const all = (await targets()).filter(t => t.webSocketDebuggerUrl && (byId ? t.id === match : t.url.includes(match)));
    if (!all.length) throw new Error(`không có trang nào chứa "${match}"`);
    const page = new Page();
    page.target = all[0];
    page.ws = new WebSocket(all[0].webSocketDebuggerUrl);
    page.id = 0;
    page.waiting = new Map();
    page.contexts = new Map();
    page.ws.onmessage = m => {
      const d = JSON.parse(m.data);
      if (d.method === 'Runtime.executionContextCreated') page.contexts.set(d.params.context.id, d.params.context);
      if (d.method === 'Runtime.executionContextDestroyed') page.contexts.delete(d.params.executionContextId);
      if (d.id && page.waiting.has(d.id)) { page.waiting.get(d.id).ok(d); page.waiting.delete(d.id); }
    };
    // Bấm nút Đóng thì trang có thể biến mất trước khi kịp trả lời: báo ngay, đừng chờ hết 30 giây
    page.ws.onclose = () => { for (const w of page.waiting.values()) w.no(); page.waiting.clear(); };
    await new Promise((ok, no) => { page.ws.onopen = ok; page.ws.onerror = () => no(new Error('không nối được')); });
    await page.send('Runtime.enable');
    await page.send('Page.enable');
    return page;
  }
  async send(method, params = {}) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params }));
    const d = await new Promise((ok, no) => {
      const timer = setTimeout(() => no(new Error(`${method}: quá 30 giây`)), 30000);
      this.waiting.set(id, { ok: v => { clearTimeout(timer); ok(v); }, no: () => { clearTimeout(timer); no(new Error(`${method}: trang đã đóng`)); } });
    });
    if (d.error) throw new Error(`${method}: ${d.error.message}`);
    return d.result;
  }
  // frame: phần địa chỉ của khung con (trình soạn thảo nằm trong một iframe)
  async eval(expression, frame = '') {
    const p = { expression, awaitPromise: true, returnByValue: true, userGesture: true, replMode: true };
    if (frame) {
      const { frameTree } = await this.send('Page.getFrameTree');
      const flat = t => [t.frame, ...(t.childFrames || []).flatMap(flat)];
      const f = flat(frameTree).find(x => x.url.includes(frame));
      if (!f) throw new Error(`không có khung chứa "${frame}"`);
      const c = [...this.contexts.values()].find(x => x.auxData?.frameId === f.id && x.auxData?.isDefault);
      if (!c) throw new Error('khung chưa sẵn sàng');
      p.contextId = c.id;
    }
    const r = await this.send('Runtime.evaluate', p);
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  }
  async shot(file) {
    const { data } = await this.send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(file, Buffer.from(data, 'base64'));
  }
  close() { this.ws.close(); }
  // Gửi phím và chuột như thể cửa sổ đang được chọn, kể cả khi nó nằm dưới cửa sổ khác
  focus() { return this.send('Emulation.setFocusEmulationEnabled', { enabled: true }); }
  mouse(type, x, y, buttons, clickCount = 1) { return this.send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons, clickCount }); }
  async click(x, y, times = 1) {
    await this.focus();
    for (let n = 1; n <= times; n++) { await this.mouse('mousePressed', x, y, 1, n); await this.mouse('mouseReleased', x, y, 0, n); }
  }
  async drag(x1, y1, x2, y2) {
    await this.focus();
    await this.mouse('mouseMoved', x1, y1, 0); await this.mouse('mousePressed', x1, y1, 1);
    for (let i = 1; i <= 8; i++) await this.mouse('mouseMoved', x1 + (x2 - x1) * i / 8, y1 + (y2 - y1) * i / 8, 1);
    await this.mouse('mouseReleased', x2, y2, 0);
  }
  async key(key, code, vk, modifiers = 0) {
    for (const type of ['rawKeyDown', 'keyUp']) await this.send('Input.dispatchKeyEvent', { type, key, code, windowsVirtualKeyCode: vk, modifiers });
  }
  // Ctrl+S rồi chờ tệp trên đĩa được ghi xong. Dấu * ở tên tài liệu mất đi trước lúc đó, nên không dùng làm mốc.
  async save(file) {
    const stat = () => { try { const s = fs.statSync(file); return `${s.mtimeMs} ${s.size}`; } catch { return ''; } };
    const wait = ms => new Promise(r => setTimeout(r, ms)), before = stat();
    await this.focus();
    const start = Date.now();
    await this.key('s', 'KeyS', 83, 2);
    let last = before, changed = 0;
    while (Date.now() - start < 30000) {
      await wait(20);
      const now = stat();
      if (now !== last) { last = now; changed = Date.now(); }
      else if (changed && now && Date.now() - changed > 400) return { saved: true, ms: changed - start };
    }
    return { saved: false, ms: Date.now() - start };
  }
  // Tâm của phần tử đầu tiên đang hiện và bấm được, chờ tối đa vài giây. Khung soạn thảo phủ kín trang nên tọa độ dùng thẳng được.
  async center(selector, ms = 15000) {
    const start = Date.now();
    for (;;) {
      const at = await this.eval(`(() => { const e = [...document.querySelectorAll(${JSON.stringify(selector)})].find(x => x.offsetParent && !x.disabled && !x.classList.contains('disabled') && x.getBoundingClientRect().width);
        if (!e) return null; const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`, 'main/index');
      if (at) return at;
      if (Date.now() - start > ms) throw new Error(`không thấy ${selector}`);
      await new Promise(r => setTimeout(r, 100));
    }
  }
}

const [cmd, match = '', arg = '', frame = ''] = process.argv[1]?.endsWith('cdp.mjs') ? process.argv.slice(2) : [];
if (cmd === 'list') {
  for (const t of await targets()) console.log(`${t.type}  ${t.title}  ${t.url.slice(0, 160)}`);
} else if (cmd === 'docs') {
  // Mỗi tài liệu đang mở: mã trang, loại, tên
  for (const t of (await targets()).filter(t => t.url.includes('/documents/index.html'))) {
    const page = await Page.open(t.id, true);
    const name = await page.eval('document.title', '/main/index').catch(() => '?');
    console.log(`${t.id}  ${t.url.match(/doctype=(\w+)/)?.[1]}  ${name.replace(/ - RaiivbovvOffice$/, '')}`);
    page.close();
  }
} else if (cmd) {
  const page = await Page.open(match, /^[0-9A-F]{32}$/.test(match));
  if (cmd === 'eval') { const v = await page.eval(arg, frame); console.log(typeof v === 'string' ? v : JSON.stringify(v, null, 1)); }
  else if (cmd === 'shot') { await page.shot(arg); console.log(arg); }
  else if (cmd === 'click') {                             // click <trang> x,y [số lần]
    await page.click(...arg.split(',').map(Number), +frame || 1);
    console.log(`bấm ${arg}`);
  }
  else if (cmd === 'drag') {                              // drag <trang> x1,y1,x2,y2
    await page.drag(...arg.split(',').map(Number));
    console.log(`kéo ${arg}`);
  }
  else if (cmd === 'save') {                              // save <trang> <tệp>: Ctrl+S rồi chờ tệp ghi xong
    const r = await page.save(arg);
    console.log(`${r.saved ? 'đã lưu' : 'CHƯA LƯU'} sau ${r.ms} ms: ${arg}`);
  }
  page.close();
}
