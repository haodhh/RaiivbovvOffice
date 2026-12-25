// SPDX-License-Identifier: AGPL-3.0-only
// Giả lập UniKey: với mỗi phím Telex hoặc VNI, gửi đúng chuỗi sự kiện mà cửa sổ nhận được. Phím không
// làm đổi chữ nào thì đi thẳng vào cửa sổ, phím ghép dấu biến thành vài phím xóa lùi rồi chữ có dấu.
// Ký hiệu ⌫ trong tệp phím là phím xóa lùi do người dùng bấm. Chạy được khi cửa sổ nằm dưới cửa sổ khác.
//   node tests/m0/typing_sim.mjs <phần địa chỉ của trang> <telex|vni> <tệp phím> [mili giây giữa hai phím] [--enter]
// --enter: xuống dòng trước câu đầu, dùng khi gõ tiếp vào đoạn đã có chữ.
// Đây không thay cho gõ thật bằng UniKey, mà để bắt lỗi mất hoặc lặp chữ một cách tự động.
import fs from 'node:fs';
import { Page } from './cdp.mjs';

const VOWELS = { a: 'aàáảãạ', ă: 'ăằắẳẵặ', â: 'âầấẩẫậ', e: 'eèéẻẽẹ', ê: 'êềếểễệ', i: 'iìíỉĩị', o: 'oòóỏõọ', ô: 'ôồốổỗộ', ơ: 'ơờớởỡợ', u: 'uùúủũụ', ư: 'ưừứửữự', y: 'yỳýỷỹỵ' };
const TONE = { telex: { f: 1, s: 2, r: 3, x: 4, j: 5 }, vni: { 2: 1, 1: 2, 3: 3, 4: 4, 5: 5 } };
const same = (like, ch) => like === like.toUpperCase() && like !== like.toLowerCase() ? ch.toUpperCase() : ch;

// Vị trí đặt dấu thanh kiểu cũ (hòa, thủy), như UniKey khi ModernStyle = 0
function tonePlace(w) {
  const low = w.toLowerCase(), v = [];
  for (let i = 0; i < low.length; i++) if (VOWELS[low[i]]) v.push(i);
  if (!v.length) return -1;
  if (v.length > 1 && ((low[0] === 'q' && low[1] === 'u') || (low[0] === 'g' && low[1] === 'i'))) v.shift();
  const marked = v.filter(i => 'ăâêôơư'.includes(low[i]));
  if (marked.length) return marked.at(-1);
  if (v.length === 1) return v[0];
  return low.length - 1 > v.at(-1) ? v.at(-1) : v.length === 3 ? v[1] : v[0];
}

// Chữ hiện trên màn hình sau khi đã gõ một dãy phím của một từ
export function compose(raw, method) {
  let w = '', tone = 0;
  for (const k of raw) {
    const c = k.toLowerCase(), last = w.at(-1)?.toLowerCase();
    if (TONE[method][c] && [...w.toLowerCase()].some(x => VOWELS[x])) { tone = TONE[method][c]; continue; }
    if (method === 'telex') {
      if (c === 'd' && last === 'd') { w = w.slice(0, -1) + same(w.at(-1), 'đ'); continue; }
      const roof = { a: 'â', e: 'ê', o: 'ô' }[c];
      if (roof && last === c) { w = w.slice(0, -1) + same(w.at(-1), roof); continue; }
      const horn = { a: 'ă', o: 'ơ', u: 'ư' }[last];
      if (c === 'w' && horn) { w = w.slice(0, -1) + same(w.at(-1), horn); continue; }
    } else {
      const to = c === '9' ? { d: 'đ' }[last] : c === '6' ? { a: 'â', e: 'ê', o: 'ô' }[last] : c === '7' ? { o: 'ơ', u: 'ư' }[last] : c === '8' ? { a: 'ă' }[last] : null;
      if (to) { w = w.slice(0, -1) + same(w.at(-1), to); continue; }
    }
    w += k;
  }
  const at = tone ? tonePlace(w) : -1;
  return at < 0 ? w : w.slice(0, at) + same(w[at], VOWELS[w[at].toLowerCase()][tone]) + w.slice(at + 1);
}

const sleep = ms => new Promise(r => setTimeout(r, ms));

export async function press(page, key, code, vk, modifiers = 0) {
  await page.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key, code, windowsVirtualKeyCode: vk, modifiers });
  await page.send('Input.dispatchKeyEvent', { type: 'keyUp', key, code, windowsVirtualKeyCode: vk, modifiers });
}

// Phím bộ gõ không giữ lại
const PUNCTUATION = { ' ': ['Space', 32], ',': ['Comma', 188], '.': ['Period', 190], '-': ['Minus', 189], ':': ['Semicolon', 186, true] };
export async function tap(page, ch) {
  const [code, vk, shift = ch !== ch.toLowerCase()] = /[a-z]/i.test(ch) ? ['Key' + ch.toUpperCase(), ch.toUpperCase().charCodeAt(0)] : /\d/.test(ch) ? ['Digit' + ch, ch.charCodeAt(0)] : PUNCTUATION[ch] || [];
  if (!code) return put(page, ch);
  const key = { key: ch, code, windowsVirtualKeyCode: vk, modifiers: shift ? 8 : 0 };
  await page.send('Input.dispatchKeyEvent', { type: 'keyDown', text: ch, unmodifiedText: ch, ...key });
  await page.send('Input.dispatchKeyEvent', { type: 'keyUp', ...key });
}

export async function put(page, ch) {
  // UniKey gửi chữ bằng KEYEVENTF_UNICODE: Chromium nhận phím VK_PACKET (231) kèm một ký tự
  await page.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: ch, windowsVirtualKeyCode: 231 });
  await page.send('Input.dispatchKeyEvent', { type: 'char', text: ch, unmodifiedText: ch, key: ch, windowsVirtualKeyCode: 231 });
  await page.send('Input.dispatchKeyEvent', { type: 'keyUp', key: ch, windowsVirtualKeyCode: 231 });
}

export async function typeLine(page, line, method, delay = 0) {
  let keys = 0;
  for (const part of line.split(/([^\p{L}\d]+)/u)) {
    const word = /[\p{L}]/u.test(part);
    let shown = '';
    for (let i = 1; i <= part.length; i++) {
      const raw = part[i - 1], next = word ? compose(part.slice(0, i), method) : part.slice(0, i);
      if (raw === '⌫') await press(page, 'Backspace', 'Backspace', 8);
      else if (next === shown + raw) await tap(page, raw);
      else {
        let same = 0;
        while (same < shown.length && shown[same] === next[same]) same++;
        for (let b = shown.length; b > same; b--) await press(page, 'Backspace', 'Backspace', 8);
        for (const ch of next.slice(same)) await put(page, ch);
      }
      shown = next;
      keys++;
      if (delay) await sleep(delay);
    }
  }
  return keys;
}

// Gõ cả tệp phím, mỗi câu một dòng; enter: xuống dòng trước câu đầu
export async function typeAll(page, lines, method, { delay = 0, enter = false } = {}) {
  await page.focus();
  const newLine = async () => {
    await press(page, 'Enter', 'Enter', 13);
    await page.send('Input.dispatchKeyEvent', { type: 'char', text: '\r', key: 'Enter', windowsVirtualKeyCode: 13 }).catch(() => {});
  };
  if (enter) await newLine();
  let keys = 0;
  for (const line of lines) {
    keys += await typeLine(page, line, method, delay);
    await newLine();
  }
  return keys;
}

if (process.argv[1]?.endsWith('typing_sim.mjs')) {
  const args = process.argv.slice(2), enter = args.includes('--enter');
  const [match, method, file, delay = '0'] = args.filter(a => a !== '--enter');
  const page = await Page.open(match, /^[0-9A-F]{32}$/.test(match));
  const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/).filter(Boolean), start = Date.now();
  const keys = await typeAll(page, lines, method, { delay: +delay, enter });
  console.log(`${lines.length} câu, ${keys} phím, ${Math.round(keys / ((Date.now() - start) / 1000))} phím mỗi giây`);
  page.close();
}
