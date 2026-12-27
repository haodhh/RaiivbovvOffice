// SPDX-License-Identifier: AGPL-3.0-only
// Mở tệp không tin cậy: có tham chiếu ra ngoài, có macro tự chạy, bị hỏng hoặc phình to, có mật khẩu.
//   node tests/m0/untrusted.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--profile smoke|qualification] [--package <zip|exe>] [--hidden]
// Mọi địa chỉ trong tệp đều trỏ tới một máy chủ thử trên chính máy này; máy chủ thấy đường dẫn nào thì biết ngay chỗ nào đã gọi. Trong lúc đó một tài liệu
// khác luôn mở, và sau mỗi tệp phải còn gõ được vào nó.
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import path from 'node:path';
import { answer, known } from './app_suite.mjs';
import { closeFile, homePage, positions, realTools, run } from './app_tools.mjs';
import { Book } from './book.mjs';
import { Page, targets } from './cdp.mjs';
import { options } from './run_app.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms)), hash = f => crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex'), J = 'main/index', SECRET = 'Mật khẩu thử 1';
const STATE = `(() => { const e = window.Asc && Asc.editor || window.editor, m = document.querySelector('.asc-loadmask, .loadmask'), d = [...document.querySelectorAll('.asc-window')].filter(x => x.getClientRects().length && x.querySelector('.dlg-btn, button[result], input[type=password]'));
  return { loaded: !!e && !!(e.isDocumentLoadComplete ?? e.wbModel) && !(m && m.offsetParent), password: d.some(x => x.querySelector('input[type=password]')), said: d.map(x => x.innerText.replace(/\\s+/g, ' ').trim().slice(0, 220)) }; })()`;

async function suite(o, t) {
  const { value: plan, problem } = answer(t.python('report.py', 'plan', 'untrusted', o.profile), 'report.py');
  if (!plan) { t.say(problem); return 2; }
  const book = new Book(o.out, { suite: 'untrusted', profile: o.profile, plan, say: t.say }), judge = out => t.python('report.py', 'judge', out), limits = t.catalog.untrusted;
  const hits = [], server = http.createServer((q, r) => { hits.push(q.url); r.writeHead(200, { 'Content-Type': 'text/plain', 'Access-Control-Allow-Origin': '*' }); r.end('ok'); });
  const pipes = [], some = (process.env.RBV_ONLY || '').split(',').filter(Boolean), pick = list => some.length ? list.filter(n => some.includes(n)) : list;   // lúc sửa lỗi thì chạy vài tệp, các mục khác thành thiếu
  let running = false, error = null;
  try {
    if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
    known(o, t, book, plan, 'untrusted');
    await new Promise(ok => server.listen(0, '127.0.0.1', ok));
    const pipe = `rbv-${process.pid}`, url = `http://127.0.0.1:${server.address().port}`, folder = path.resolve(o.out, 'tep'), made = answer(t.python('untrusted_files.py', folder, url, pipe), 'untrusted_files.py').value;
    if (!made) throw new Error('không tạo được tệp thử');
    // Mỗi tệp trên "thư mục mạng" là một ống của Windows: ai mở \\\\127.0.0.1\\pipe\\... thì ống ấy có khách
    for (const name of [...made.pipes, 'doi-chung']) {
      const s = net.createServer(c => { hits.push(`thư mục mạng, ${name}`); c.on('error', () => {}); c.end(); });
      await new Promise((ok, bad) => { s.once('error', bad); s.listen(`\\\\.\\pipe\\${pipe}\\${name}`, ok); });
      pipes.push(s);
    }
    await fs.promises.stat(`\\\\127.0.0.1\\pipe\\${pipe}\\doi-chung`).catch(() => {});
    await sleep(300);
    const share = hits.some(h => h.endsWith('doi-chung'));
    book.add('untrusted.control.share', share ? 'PASS' : 'BLOCKED', { reason: share ? undefined : 'mở ống qua địa chỉ mạng mà không thấy khách nào' });
    await t.start();
    running = true;
    const home = await homePage();
    await home.eval(`await fetch('${url}/doi-chung', { mode: 'no-cors' }).then(() => 1, () => 0)`);
    home.close();
    book.add('untrusted.control', hits.includes('/doi-chung') ? 'PASS' : 'BLOCKED', { reason: hits.includes('/doi-chung') ? undefined : 'máy chủ thử không thấy yêu cầu nào' });

    const open = async file => {
      const before = new Set((await targets()).map(x => x.id)), start = Date.now();
      await t.desk().run(path.join(o.app, 'editors.exe'), [file], folder);
      let target;
      while (!(target = (await targets()).find(x => !before.has(x.id) && x.type === 'page'))) { if (Date.now() - start > 15000 || (await t.desk().ask({ do: 'dialogs' })).dialogs.length) break; await sleep(80); }
      return { target, start };
    };
    const other = path.join(folder, 'tài liệu khác.docx');
    fs.copyFileSync(path.join(o.samples, t.catalog.samples.docx), other);
    const { target: second } = await open(other), safe = await Page.open(second.id, true);
    for (let i = 0; !(await safe.eval(STATE, J).catch(() => ({}))).loaded; i++) { if (i > 200) throw new Error('tài liệu đối chứng không mở'); await sleep(100); }
    let count = 0;
    const alive = async () => { const text = `s${++count}s`; await safe.eval(`Asc.editor.WordControl.m_oLogicDocument.MoveCursorToEndPos(); 1`, J); await safe.send('Input.insertText', { text }); await sleep(150); return safe.eval(`Asc.editor.WordControl.m_oLogicDocument.GetAllParagraphs({ All: true }).some(p => p.GetText().includes('${text}'))`, J); };

    // Bộ nhớ lớn nhất của bộ chuyển trong lúc mở, đo bằng một PowerShell chạy cạnh
    const peak = path.join(o.out, 'dinh.txt'), stop = path.join(o.out, 'dung.txt');
    async function look(name, wait) {
      const file = path.join(folder, name), from = hits.length;
      fs.rmSync(peak, { force: true }); fs.rmSync(stop, { force: true });
      if (wait) await t.desk().run(path.join(process.env.SystemRoot, 'System32/WindowsPowerShell/v1.0/powershell.exe'), ['-NoProfile', '-Command', `$m = 0; while (-not (Test-Path -LiteralPath '${stop}')) { foreach ($p in @(Get-Process x2t -ErrorAction SilentlyContinue)) { if ($p.PeakPagedMemorySize64 -gt $m) { $m = $p.PeakPagedMemorySize64; [IO.File]::WriteAllText('${peak}', "$m") } }; Start-Sleep -Milliseconds 60 }`], o.out);
      const { target, start } = await open(file), said = [];
      let page, state = {}, native = [];
      for (const limit = limits.seconds * 1000; ; await sleep(100)) {
        native = (await t.desk().ask({ do: 'dialogs' })).dialogs;
        if (native.length) break;
        if (target) try { page ??= await Page.open(target.id, true); state = await page.eval(STATE, J); } catch { page?.close(); page = undefined; if (!(await targets()).some(x => x.id === target.id)) { state = { closed: true }; break; } }
        if (state.loaded || state.said?.length) break;
        if (Date.now() - start > limit) break;
      }
      const seconds = (Date.now() - start) / 1000;
      fs.writeFileSync(stop, '');
      if (state.loaded) await sleep(wait ? 500 : 3500);
      state = page && !state.closed ? await page.eval(STATE, J).catch(() => state) : state;
      said.push(...(state.said || []), ...native.map(d => [d.title, ...d.texts].join(' ').trim().slice(0, 220)));
      await page?.shot(path.join(o.out, `${name}.png`)).catch(() => {});
      return { page, target, state, seconds, said, native, hits: hits.slice(from), peak: fs.existsSync(peak) ? Math.round(+fs.readFileSync(peak, 'utf8') / 1048576) : 0 };
    }
    async function leave(r) {
      for (const d of r.native) { const ok = d.texts.find(x => /^&?(OK|Đóng|Close|Có|Yes)$/.test(x)); if (ok) await t.desk().ask({ do: 'answer', text: ok.replace('&', '') }); }
      if (!r.page) return;
      for (let i = 0; i < 4; i++) {
        const at = await r.page.eval(`(() => { const b = [...document.querySelectorAll('.asc-window')].filter(e => e.getClientRects().length).flatMap(e => [...e.querySelectorAll('.dlg-btn:not(.primary), .dlg-btn')]).at(-1); if (!b) return null; const q = b.getBoundingClientRect(); return [q.x + q.width / 2, q.y + q.height / 2]; })()`, J).catch(() => null);
        if (!at) break;
        await r.page.click(...at).catch(() => {});
        await sleep(400);
      }
      if ((await targets()).some(x => x.id === r.target.id)) await closeFile(r.page).catch(async () => { await r.page.send('Page.close').catch(() => {}); await sleep(500); });
      r.page.close();
    }

    for (const name of pick([...limits.remote, ...limits.share])) {
      const r = await look(name, false), run = (await t.desk().ask({ do: 'windows' })).windows.filter(w => /notepad/i.test(w.class)).length;
      const got = [...new Set(r.hits)];
      book.add(`untrusted.${name}`, got.length || run ? 'FAIL' : !r.state.loaded && !r.said.length ? 'BLOCKED' : 'PASS', { reason: got.length ? `đã gọi ${got.join(', ')}` : run ? 'đã mở chương trình khác' : !r.state.loaded && !r.said.length ? 'tệp không mở được nên chưa kết luận' : undefined, actual: { opened: !!r.state.loaded, said: r.said, hits: got } });
      await leave(r);
    }
    for (const name of pick(limits.macro)) {
      const r = await look(name, false), text = r.page && r.state.loaded ? await r.page.eval(`(() => { const a = Asc.editor; if (a.wbModel) return a.wbModel.getActiveWs().getRange2('A1').getValue(); const d = a.WordControl.m_oLogicDocument; return d.Slides ? 'trang ' + d.Slides.length : d.GetAllParagraphs({ All: true }).map(p => p.GetText()).join(' '); })()`, J).catch(e => e.message) : '';
      const ran = text.includes(made.ran) || text === 'trang 2', asks = r.said.some(s => /macro/i.test(s));
      book.add(`untrusted.${name}`, r.hits.length || ran ? 'FAIL' : !asks ? 'BLOCKED' : 'PASS', { reason: r.hits.length ? `macro đã gọi ${r.hits.join(', ')}` : ran ? 'macro đã sửa tài liệu' : !asks ? 'không thấy ứng dụng hỏi về macro, có thể nó không nhận ra macro' : undefined, actual: { said: r.said, text: String(text).slice(0, 80) } });
      await leave(r);
    }
    for (const name of pick(limits.broken)) {
      const r = await look(name, true), late = r.seconds > limits.seconds - 1 && !r.state.loaded && !r.said.length;
      await leave(r);
      const other = await alive().catch(() => false);
      const why = late ? `không mở, không báo gì sau ${limits.seconds} giây` : r.peak > limits.memory_mb ? `bộ chuyển dùng tới ${r.peak} MB` : !other ? 'tài liệu khác không gõ được nữa' : r.state.closed && !r.said.length ? 'thẻ biến mất mà không báo gì' : '';
      book.add(`untrusted.${name}`, why ? 'FAIL' : 'PASS', { text: `${name}: ${r.state.loaded ? 'mở được' : 'báo lỗi'} sau ${r.seconds.toFixed(1)} giây${r.peak ? `, bộ chuyển ${r.peak} MB` : ''}`, reason: why || undefined, actual: { said: r.said, seconds: +r.seconds.toFixed(1), peak_mb: r.peak } });
      for (let i = 0; i < 100 && run('powershell', ['-NoProfile', '-Command', '@(Get-Process x2t -ErrorAction SilentlyContinue).Count'], { ms: 30000 }).out.trim() !== '0'; i++) await sleep(500);   // đừng để bộ chuyển của tệp này lẫn vào tệp sau
    }

    // Mật khẩu
    if (!some.length) {
    const locked = path.join(folder, 'khóa.docx'), lock = t.python('protect.py', 'lock', o.app, path.join(o.samples, t.catalog.samples.docx), locked, SECRET);
    if (lock.status !== 0) for (const id of ['untrusted.wrong', 'untrusted.keep']) book.add(id, 'BLOCKED', { reason: lock.out.trim() });
    else {
      const before = hash(locked);
      let r = await look('khóa.docx', false), why = '';
      const enter = async text => { await r.page.click(...await r.page.center('.asc-window input[type=password]')); await r.page.key('a', 'KeyA', 65, 2); await r.page.send('Input.insertText', { text }); await r.page.key('Enter', 'Enter', 13); await sleep(1800); return r.page.eval(STATE, J); };
      if (!r.state.password) why = 'không hỏi mật khẩu';
      for (let i = 1; !why && i <= 3; i++) { const s = await enter(`sai ${i}`); if (s.loaded || !s.password) why = `lần sai thứ ${i} mà ứng dụng ${s.loaded ? 'vẫn mở' : 'không hỏi lại'}`; }
      await leave(r);
      if (!why && hash(locked) !== before) why = 'tệp nguồn bị đổi';
      book.add('untrusted.wrong', why ? 'FAIL' : 'PASS', { reason: why || undefined });
      r = await look('khóa.docx', false);
      why = '';
      try {
        await enter(SECRET);
        for (let i = 0; !(await r.page.eval(STATE, J)).loaded; i++) { if (i > 150) throw new Error('đúng mật khẩu mà không mở'); await sleep(100); }
        await r.page.focus();
        await positions.docx(r.page, {});
        await r.page.send('Input.insertText', { text: ' chữ thêm sau khi mở khóa' });
        const s = await r.page.save(locked), plain = path.join(folder, 'mở khóa.docx'), opened = t.python('protect.py', 'open', o.app, locked, plain, SECRET), bad = t.python('protect.py', 'open', o.app, locked, path.join(folder, 'sai.docx'), 'sai');
        const has = opened.status === 0 && answer(t.python('doc_has.py', plain, 'chữ thêm sau khi mở khóa'), 'doc_has.py').value;
        why = !s.saved ? 'lưu không xong' : opened.status !== 0 ? `sau khi lưu: ${opened.out.trim()}` : bad.status === 0 ? 'mật khẩu sai vẫn mở được tệp đã lưu' : has?.missing?.length ? 'mất chữ vừa thêm' : '';
      } catch (e) { why = e.message; }
      await leave(r);
      book.add('untrusted.keep', why ? 'FAIL' : 'PASS', { reason: why || undefined });
    }
    }
    safe.close();
    const closed = await t.close();
    running = false;
    book.add('untrusted.close', closed.closed || closed.asks ? 'PASS' : 'FAIL', { reason: closed.closed || closed.asks ? undefined : `còn ${closed.left} tiến trình` });
  } catch (e) { error = e; }
  finally { if (running) await t.close().catch(() => {}); server.close(); server.closeAllConnections?.(); for (const s of pipes) s.close(); }
  return book.finish(judge, error);
}

let o;
try { o = options(process.argv.slice(2)); o.command[0] = 'untrusted.mjs'; if (!['smoke', 'qualification'].includes(o.profile)) throw new Error('bộ thử này luôn chạy đủ, không nhận --only hay --unikey'); }
catch (e) { console.log(e.message); process.exit(2); }
process.exitCode = await suite(o, realTools(o));
