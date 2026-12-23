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
      if (d.id && page.waiting.has(d.id)) { page.waiting.get(d.id)(d); page.waiting.delete(d.id); }
    };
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
      this.waiting.set(id, v => { clearTimeout(timer); ok(v); });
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
    const [x, y] = arg.split(',').map(Number);
    await page.send('Emulation.setFocusEmulationEnabled', { enabled: true });
    for (let n = 1; n <= (+frame || 1); n++)
      for (const type of ['mousePressed', 'mouseReleased']) await page.send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons: type === 'mousePressed' ? 1 : 0, clickCount: n });
    console.log(`bấm ${x},${y}`);
  }
  else if (cmd === 'drag') {                              // drag <trang> x1,y1,x2,y2
    const [x1, y1, x2, y2] = arg.split(',').map(Number), at = (type, x, y, buttons) => page.send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons, clickCount: 1 });
    await page.send('Emulation.setFocusEmulationEnabled', { enabled: true });
    await at('mouseMoved', x1, y1, 0); await at('mousePressed', x1, y1, 1);
    for (let i = 1; i <= 8; i++) await at('mouseMoved', x1 + (x2 - x1) * i / 8, y1 + (y2 - y1) * i / 8, 1);
    await at('mouseReleased', x2, y2, 0);
    console.log(`kéo ${arg}`);
  }
  else if (cmd === 'save') {                              // save <trang>: Ctrl+S rồi chờ hết dấu * ở tên
    await page.send('Emulation.setFocusEmulationEnabled', { enabled: true });
    const key = { key: 's', code: 'KeyS', windowsVirtualKeyCode: 83, modifiers: 2 };
    await page.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', ...key }); await page.send('Input.dispatchKeyEvent', { type: 'keyUp', ...key });
    const t0 = Date.now(); let name;
    do { await new Promise(r => setTimeout(r, 150)); name = await page.eval('document.title', 'main/index'); } while (name.startsWith('*') && Date.now() - t0 < 20000);
    console.log(`${name.startsWith('*') ? 'CHƯA LƯU' : 'đã lưu'} sau ${Date.now() - t0} ms: ${name}`);
  }
  page.close();
}
