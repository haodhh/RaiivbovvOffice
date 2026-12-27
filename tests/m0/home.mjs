// SPDX-License-Identifier: AGPL-3.0-only
// Trang chủ và thẻ: tệp gần đây, ghim, tệp đã bị dời, máy chủ không với tới, tắt lịch sử, kéo thả, mở lại tệp đang mở, đóng nhiều thẻ chưa lưu.
//   node tests/m0/home.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--hidden]
// Hồ sơ đang có được cất đi rồi trả lại (fresh_profile.ps1). Phím Ctrl+Tab, Ctrl+W chỉ thử được trên màn hình đang hiện, vì Windows không gửi phím
// thật vào màn hình ẩn.
import fs from 'node:fs';
import path from 'node:path';
import { homePage, positions, powershell, realTools } from './app_tools.mjs';
import { Page, targets } from './cdp.mjs';

const args = process.argv.slice(2), hidden = args.includes('--hidden'), [app, samples, out] = args.filter(a => a !== '--hidden').map(a => path.resolve(a)), sleep = ms => new Promise(r => setTimeout(r, ms));
if (!out) { console.log('node tests/m0/home.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--hidden]'); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
const t = realTools({ app, out, hidden, window: '1366x768' }), names = t.catalog.samples, kept = path.join(out, 'ho-so-cu'), docs = path.join(out, 'Hồ sơ & giấy tờ');
let bad = 0, running = false, saved = false, home = null;
const say = (why, what) => { bad += !!why; console.log(`${why ? 'SAI ' : 'ĐẠT '}  ${what}${why ? `: ${why}` : ''}`); };
const step = async (what, work) => {
  try {
    if (!running || !home) { if (running) await stop(); await start(); home = await homePage(); }              // bước trước hỏng nửa chừng
    say(await work() || '', what);
  } catch (e) {
    say(e.message.split('\n')[0].slice(0, 300), what);
    home = null;                                            // chưa biết ứng dụng đang ở trạng thái nào: bước sau mở lại từ đầu
  }
};
const until = async (test, ms = 8000) => { for (const end = Date.now() + ms; ; await sleep(150)) { const r = await test().catch(() => null); if (r) return r; if (Date.now() > end) return null; } };
const HOME_PAGE = 'https://github.com/haodhh/RaiivbovvOffice';         // nơi duy nhất mà mục Trợ giúp dẫn tới
const LIST = `[...document.querySelectorAll('#box-recent .file-list-body .row:not(.lost)')].map(e => ({ name: e.querySelector('.name').textContent.replace(/\\s+/g, ' ').trim().replace(/ (?=\\.\\w+$)/, ''), pinned: e.classList.contains('pinned'), gone: e.classList.contains('unavail') }))`;
const at = (home, selector) => home.eval(`(() => { const e = document.querySelector(${JSON.stringify(selector)}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
const row = (home, name) => home.eval(`(() => { const e = [...document.querySelectorAll('#box-recent .file-list-body .row:not(.lost)')].find(e => e.querySelector('.name').textContent.replace(/\\s/g, '') === ${JSON.stringify(name.replace(/\s/g, ''))}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return { id: e.id, at: [r.x + 140, r.y + r.height / 2] }; })()`);
const pick = async (home, text) => { const p = await until(() => home.eval(`(() => { const e = [...document.querySelectorAll('#pp-menu-files a, #pp-menu-files li')].find(e => e.getClientRects().length && e.textContent.trim() === ${JSON.stringify(text)}); if (!e) return null; const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`)); if (!p) throw new Error(`trong menu không có "${text}"`); await home.click(...p); await sleep(400); };
const dialogs = async () => (await t.desk().ask({ do: 'dialogs' })).dialogs, answer = text => t.desk().ask({ do: 'answer', text });
const tabs = async () => (await targets()).filter(x => x.type === 'page' && x.url.includes('doctype')).length;
const start = async () => { running = true; await t.start(); }, stop = async () => { const c = await t.close(); running = false; return c; };
const file = (name, kind) => { const f = path.join(docs, name); fs.copyFileSync(path.join(samples, names[kind]), f); return f; };
const open = async f => { const o = await t.open(f); if (!o.state?.loaded) throw new Error(`không mở được ${path.basename(f)}`); return o; };
const shut = async id => { const p = await Page.open(id, true); await t.closePage(p); p.close(); };

try {
  if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
  const put = powershell('fresh_profile.ps1', ['-Folder', kept, '-Save'], 60000);
  if (put.status !== 0) throw new Error(`không cất được hồ sơ cũ: ${put.out || put.err}`);
  saved = true;
  fs.mkdirSync(docs, { recursive: true });
  const three = { 'Báo cáo & kế hoạch.docx': 'docx', "Bảng giá 'mới' 100%.xlsx": 'xlsx', 'Trình bày (bản 2).pptx': 'pptx' }, last = Object.keys(three).at(-1), first = Object.keys(three)[0];
  await start();
  home = await homePage();
  await step('lần đầu mở: đủ bốn ô tạo mới, không mời đăng nhập, không quảng cáo', async () => {
    const s = await home.eval(`({ tiles: ['newDoc', 'newXlsx', 'newPptx', 'newForm'].filter(k => { const e = document.querySelector('[l10n="' + k + '"]'); return e && e.getClientRects().length; }).length, text: document.body.innerText, links: [...document.querySelectorAll('a[href^=http]')].filter(a => a.getClientRects().length).map(a => a.href) })`);
    await home.shot(path.join(out, 'trang-chu.png'));
    return s.tiles !== 4 ? `chỉ thấy ${s.tiles} ô` : /đăng nhập|đăng ký|nâng cấp|dùng thử|premium|sign in|log in|upgrade/i.test(s.text) ? 'có lời mời đăng nhập hoặc nâng cấp' : s.links.some(l => !l.startsWith(HOME_PAGE)) ? `có liên kết ra ngoài: ${s.links.join(', ')}` : '';
  });
  await step('mở ba tệp có tên khó: cả ba vào danh sách, tệp mở sau đứng trước, tên hiện đúng', async () => {
    for (const [name, kind] of Object.entries(three)) await shut((await open(file(name, kind))).id);
    const list = await until(async () => { const l = await home.eval(LIST); return l.length === 3 && l; });
    const got = (list || await home.eval(LIST)).map(r => r.name), want = Object.keys(three).reverse();
    return got.map(n => n.replace(/\s/g, '')).join('|') === want.map(n => n.replace(/\s/g, '')).join('|') ? '' : `thấy ${got.join(', ') || 'không có gì'}`;
  });
  await step('mở lại tệp đang mở: vẫn một thẻ', async () => {
    const o = await open(path.join(docs, first)), before = await tabs();
    await t.desk().run(path.join(app, 'editors.exe'), [path.join(docs, first)], docs);
    await sleep(3500);
    const after = await tabs();
    await shut(o.id);
    return before === 1 && after === 1 ? '' : `${before} thẻ thành ${after}`;
  });
  await step('ghim một tệp rồi xóa danh sách: tệp ghim ở lại, còn nguyên sau khi mở lại ứng dụng', async () => {
    const r = await row(home, first);
    if (!r) return 'không thấy tệp trong danh sách';
    await home.click(...await at(home, `[id="${r.id}-pin-btn"]`));
    await sleep(500);
    let list = await home.eval(LIST);
    if (!list[0].pinned || list[0].name.replace(/\s/g, '') !== first.replace(/\s/g, '')) return 'tệp vừa ghim không lên đầu';
    await home.click(...await at(home, `[id="${(await row(home, last)).id}-more-btn"]`));
    await pick(home, 'Xóa danh sách');
    list = await until(async () => { const l = await home.eval(LIST); return l.length < 3 && l; }) || await home.eval(LIST);
    await home.shot(path.join(out, 'sau-khi-xoa.png'));
    if (list.length !== 1 || !list[0].pinned) return `sau khi xóa còn ${list.map(x => x.name).join(', ') || 'không gì'}`;
    home.close();
    await stop();
    await start();
    home = await homePage();
    list = await until(async () => { const l = await home.eval(LIST); return l.length && l; }) || [];
    return list.length === 1 && list[0].pinned ? '' : `mở lại thấy ${list.map(x => x.name).join(', ') || 'không gì'}`;
  });
  await step('tệp đã bị dời đi: hiện mờ, bấm vào thì báo ngay, không treo', async () => {
    const name = 'Sắp bị dời.docx', f = file(name, 'docx');
    await shut((await open(f)).id);
    home.close();
    await stop();
    fs.renameSync(f, path.join(docs, 'Đã dời.docx'));
    await start();
    home = await homePage();
    const gone = await until(async () => (await home.eval(LIST)).find(r => r.name.replace(/\s/g, '') === name.replace(/\s/g, '') && r.gone));
    await home.shot(path.join(out, 'da-doi.png'));
    await home.click(...(await row(home, name)).at);
    const box = await until(async () => (await dialogs())[0], 5000);
    if (box) { await t.desk().ask({ do: 'shot', handle: box.handle, file: path.join(out, 'da-doi-bao.png') }).catch(() => {}); const no = box.texts.find(x => /^&?(Không|No|OK|Hủy|Cancel)$/.test(x)); if (no) await answer(no.replace('&', '')); }
    return !gone ? 'tệp không còn mà danh sách không cho biết' : !box ? 'bấm vào mà không có thông báo nào' : await tabs() ? 'mở ra một thẻ trống' : '';
  });
  await step('danh sách có tệp ở máy chủ không với tới: trang chủ vẫn dùng được ngay', async () => {
    home.close();
    await stop();
    const list = path.join(process.env.LOCALAPPDATA, 'RaiivbovvOffice/DesktopEditors/data/recents.xml');
    const xml = fs.readFileSync(list, 'utf8'), far = [1, 2, 3].map(n => `<file path="\\\\\\\\192.0.2.${n}\\\\chia se\\\\so lieu ${n}.xlsx" type="257" date="2026-12-27 08:00" url="" externalcloud="" parent="" crypted="0" pin="0"/>`.replace(/\\\\/g, '\\')).join('');
    if (!/<file /.test(xml)) return `không đọc được ${path.basename(list)}`;
    fs.writeFileSync(list, xml.replace('<file ', `${far}<file `));
    const begin = Date.now();
    await start();
    home = await homePage();
    const all = await until(async () => { const l = await home.eval(LIST); return l.length >= 4 && l; }, 15000), shown = (Date.now() - begin) / 1000;
    const before = new Set((await targets()).map(x => x.id));
    await home.click(...(await row(home, first)).at);
    const page = await until(async () => (await targets()).find(x => !before.has(x.id) && x.type === 'page'), 8000), opened = (Date.now() - begin) / 1000;
    await home.shot(path.join(out, 'may-chu-xa.png'));
    if (page) { await sleep(3500); await shut(page.id); }
    return !all ? 'danh sách không hiện sau 15 giây' : !page ? 'bấm tệp trên máy mà 8 giây không mở' : opened > 14 ? `${opened.toFixed(0)} giây mới mở được tệp trên máy` : (console.log(`      danh sách hiện sau ${shown.toFixed(1)} giây, tệp trên máy mở sau ${opened.toFixed(1)} giây kể từ lúc chạy ứng dụng`), '');
  });
  // Ứng dụng lấy tên tệp từ phép kéo thả của Windows, nên phải kéo bằng chuột thật từ một cửa sổ khác, như từ Explorer
  const list = path.join(out, 'keo.txt'), editors = async () => (await targets()).filter(q => q.type === 'page' && q.url.includes('doctype'));
  // Kéo rồi chờ. want: tên những tài liệu phải đang mở sau đó, mỗi cái đúng một thẻ. first: về trang chủ trước khi thả
  const drop = async (files, want, { first = false } = {}) => {
    const w = (await t.desk().ask({ do: 'windows' })).windows.find(w => !w.owned && w.w > 600);
    if (!w) throw new Error('không thấy cửa sổ chính');
    fs.writeFileSync(list, files.join('\n') + '\n');
    const r = powershell('drag_file.ps1', ['-List', list, '-X', String(w.x + Math.round(w.w * 0.6)), '-Y', String(w.y + Math.round(w.h * 0.55)), ...(first ? ['-FirstX', String(w.x + 40), '-FirstY', String(w.y + 14)] : [])], 60000), said = (r.out || r.err).trim();
    if (said !== 'Copy') throw new Error(`nơi nhận trả lời ${said}`);
    const names = async () => { const out = []; for (const q of await editors()) { const p = await Page.open(q.id, true); try { out.push(await p.eval(`!!(window.Asc && Asc.editor && Asc.editor.isDocumentLoadComplete) && Asc.editor.documentTitle`, 'main/index')); } finally { p.close(); } } return out.sort(); };
    const right = JSON.stringify([...want].sort());
    await until(async () => JSON.stringify(await names()) === right, 20000);
    await sleep(1500);                                      // mở thừa một thẻ nữa thì cũng phải thấy
    const now = await names().catch(e => [e.message]);
    if (JSON.stringify(now) !== right) throw new Error(`đang mở ${now.map(n => n || 'thẻ chưa nạp xong').join(', ') || 'không gì'}; phải là ${want.join(', ') || 'không gì'}`);
  };
  const shutAll = async () => { for (const q of await editors()) await shut(q.id); };
  const refusal = async name => {                           // lời báo phải nêu tên tệp không mở được
    const box = await until(async () => (await dialogs())[0], 6000);
    if (!box) return 'không có lời báo nào';
    const said = (await t.desk().ask({ do: 'read', handle: box.handle }).catch(e => ({ text: e.message }))).text;
    await t.desk().ask({ do: 'shot', handle: box.handle, file: path.join(out, 'keo-khong-nhan.png') }).catch(() => {});
    await answer('OK');
    await sleep(600);
    return said.includes(name) ? '' : `lời báo không nêu tên tệp: ${said.replace(/\s+/g, ' ').slice(0, 200)}`;
  };
  if (hidden) console.log('BỎ    kéo thả tệp vào trang chủ: cần chuột và màn hình đang hiện');
  else {
    const three = async work => { for (let n = 1; n <= 3; n++) { try { const why = await work(n); if (why) throw new Error(why); } catch (e) { await home.shot(path.join(out, `keo-tha-loi-${n}.png`)).catch(() => {}); await shutAll().catch(() => {}); throw new Error(`lần ${n}: ${e.message}`); } } return ''; };
    fs.mkdirSync(path.join(docs, 'Tháng 12 & ngày Tết'), { recursive: true });
    const one = file('Kéo thả.docx', 'docx'), deep = path.join(docs, 'Tháng 12 & ngày Tết', "Bảng kê số 5 'mới' 100%.xlsx"), odd = path.join(docs, 'Bản vẽ.xyz');
    fs.copyFileSync(path.join(samples, names.xlsx), deep);
    fs.writeFileSync(odd, 'không phải tài liệu');
    await step('kéo một tệp thả vào trang chủ thì tệp đó mở ra, đúng một lần (ba lần)', () => three(async () => { await drop([one], [path.basename(one)]); await shutAll(); }));
    await step('kéo tệp ở thư mục con có tên tiếng Việt, dấu nháy và dấu %', () => three(async () => { await drop([deep], [path.basename(deep)]); await shutAll(); }));
    await step('kéo hai tệp cùng lúc: cả hai mở, mỗi tệp một thẻ', () => three(async () => { await drop([one, deep], [path.basename(one), path.basename(deep)]); await shutAll(); }));
    await step('đang mở một tài liệu, về trang chủ kéo thêm tệp khác rồi kéo lại chính tệp đang mở: không có thẻ thừa', () => three(async () => {
      await drop([one], [path.basename(one)]);
      await drop([deep], [path.basename(one), path.basename(deep)], { first: true });
      await drop([one], [path.basename(one), path.basename(deep)], { first: true });
      await shutAll();
    }));
    await step('kéo tệp có đuôi không hỗ trợ: không mở, và nói rõ tệp nào', () => three(async () => { await drop([odd], []); return refusal(path.basename(odd)); }));
    await step('kéo lẫn tệp mở được và tệp không mở được: tệp kia vẫn mở, và nói rõ tệp nào không mở', () => three(async () => { await drop([one, odd], [path.basename(one)]); const why = await refusal(path.basename(odd)); await shutAll(); return why; }));
  }
  await step('tắt lịch sử trong Thiết lập: tệp mở sau đó không vào danh sách, kể cả sau khi mở lại', async () => {
    await home.click(...await at(home, '.tool-menu a[action="settings"]'));
    await sleep(900);
    const box = await at(home, '#sett-box-keep-recents label');
    if (!box) return 'phần Thiết lập không có mục này';
    await home.click(...box);
    await sleep(300);
    await home.shot(path.join(out, 'thiet-lap.png'));
    await home.click(...await home.eval(`(() => { const e = [...document.querySelectorAll('.action-panel.settings button')].find(b => b.getClientRects().length && /áp dụng/i.test(b.textContent)); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`));
    await sleep(700);
    const secret = 'Không ghi lại.docx', has = async () => (await home.eval(LIST)).some(r => r.name.replace(/\s/g, '') === secret.replace(/\s/g, ''));
    await shut((await open(file(secret, 'docx'))).id);
    await sleep(800);
    if (await has()) return 'vẫn vào danh sách';
    home.close();
    await stop();
    const raw = fs.readFileSync(path.join(process.env.LOCALAPPDATA, 'RaiivbovvOffice/DesktopEditors/data/recents.xml'), 'utf8');
    await start();
    home = await homePage();
    await sleep(1500);
    return await has() || raw.includes('Không ghi lại') ? 'mở lại thì thấy nó' : '';
  });
  await step('hai tài liệu chưa lưu, đóng cửa sổ: hỏi từng tài liệu, chọn Hủy thì không mất gì, chọn Không lưu thì đóng', async () => {
    const pages = [];
    for (const [name, kind] of [['Chưa lưu 1.docx', 'docx'], ['Chưa lưu 2.docx', 'docx']]) {
      const o = await open(file(name, kind)), p = await Page.open(o.id, true);
      await p.focus();
      await positions[kind](p, {});
      await p.send('Input.insertText', { text: ' chữ chưa lưu' });
      await sleep(600);
      pages.push(p);
    }
    await t.desk().ask({ do: 'close' });
    let box = await until(async () => (await dialogs())[0], 8000);
    if (!box) return 'đóng cửa sổ mà không hỏi gì';
    await t.desk().ask({ do: 'shot', handle: box.handle, file: path.join(out, 'hoi-truoc-khi-dong.png') }).catch(() => {});
    const button = (b, re) => b.texts.find(x => re.test(x))?.replace('&', ''), cancel = button(box, /^&?(Hủy|Cancel)$/);
    if (!cancel) return `hộp hỏi không có nút Hủy: ${box.texts.join(' | ').slice(0, 160)}`;
    await answer(cancel);
    await sleep(1200);
    if (await tabs() !== 2) return `chọn Hủy mà còn ${await tabs()} thẻ`;
    for (const p of pages) if (!(await p.eval(`Asc.editor.WordControl.m_oLogicDocument.GetAllParagraphs({ All: true }).some(q => q.GetText().includes('chữ chưa lưu'))`, 'main/index'))) return 'chọn Hủy mà mất chữ vừa gõ';
    pages.forEach(p => p.close());
    home.close();
    home = null;
    await t.desk().ask({ do: 'close' });
    let asked = 0;
    for (let i = 0; i < 40; i++) {
      box = (await dialogs())[0];
      if (box) { const no = button(box, /^&?(Không lưu|Không|Don't Save|Don.t save|No)$/); if (!no) return `không có nút bỏ thay đổi: ${box.texts.join(' | ').slice(0, 160)}`; await answer(no); asked++; await sleep(500); }
      if (!(await t.desk().ask({ do: 'count' })).count) break;
      await sleep(250);
    }
    const left = (await t.desk().ask({ do: 'count' })).count;
    if (!left) running = false;
    t.leave();
    return left ? `còn ${left} tiến trình` : asked !== 2 ? `hỏi ${asked} lần cho hai tài liệu` : '';
  });
} catch (e) { say(e.message, 'bài thử'); }
finally {
  if (running) await t.close().catch(() => {});
  powershell('stop_app.ps1', ['-Folder', app], 60000);        // còn sót thì tắt hẳn, nếu không hồ sơ cũ không trả lại được
  if (saved) { const r = powershell('fresh_profile.ps1', ['-Folder', kept, '-Restore'], 60000); if (r.status !== 0) say(`hồ sơ cũ đang ở ${kept}: ${r.out || r.err}`, 'trả lại hồ sơ cũ'); }
}
console.log(bad ? `${bad} mục SAI` : 'Tất cả đạt');
process.exit(bad ? 1 : 0);
