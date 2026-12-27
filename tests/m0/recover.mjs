// SPDX-License-Identifier: AGPL-3.0-only
// Khôi phục sau khi ứng dụng bị tắt ngang như mất điện: năm tài liệu đang mở cùng lúc, tài liệu chưa đặt tên, gõ liền không nghỉ, tài liệu có mật khẩu.
//   node tests/m0/recover.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--profile smoke|qualification] [--package <zip|exe>] [--hidden]
// Mỗi giây gõ một dấu riêng. Số giây mất là khoảng từ dấu cuối cùng còn lại tới lúc tắt. Hồ sơ đang có được cất đi rồi trả lại (fresh_profile.ps1).
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { answer, known } from './app_suite.mjs';
import { closeFile, homePage, positions, powershell, realTools } from './app_tools.mjs';
import { Book } from './book.mjs';
import { Page, targets } from './cdp.mjs';
import { Desk } from './desk.mjs';
import { ready } from './open_files.mjs';
import { options } from './run_app.mjs';

const KINDS = ['docx', 'xlsx', 'pptx', 'pdf'], SECRET = 'Mật khẩu thử 1', PLAIN = 'Chỉ người có mật khẩu mới đọc';
const sleep = ms => new Promise(r => setTimeout(r, ms)), hash = f => crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');

async function suite(o, t) {
  const { value: plan, problem } = answer(t.python('report.py', 'plan', 'recover', o.profile), 'report.py');
  if (!plan) { t.say(problem); return 2; }
  const book = new Book(o.out, { suite: 'recover', profile: o.profile, plan, say: t.say }), judge = out => t.python('report.py', 'judge', out);
  const most = t.catalog.recover_seconds, kept = path.join(o.out, 'ho-so-cu'), bin = path.join(process.env.LOCALAPPDATA, 'RaiivbovvOffice', 'DesktopEditors', 'data', 'recover');
  const has = (file, marks) => answer(t.python('doc_has.py', file, ...marks), 'doc_has.py').value || { readable: false, missing: marks };
  let running = false, saved = false, error = null, faults, count = 0;
  const start = async () => { await t.start(); running = true; };
  const mark = () => `k${String(++count).padStart(3, '0')}z`;
  const crash = async () => {
    const at = Date.now();
    await faults.ask({ do: 'crash', ms: 0 }, 60000);
    await faults.ask({ do: 'wait' }, 60000);
    running = false;
    for (let i = 0; await targets().then(() => true, () => false); i++) { if (i > 50) throw new Error('ứng dụng còn chạy sau khi tắt ngang'); await sleep(100); }
    await sleep(300);
    t.leave();
    return at;
  };
  const show = async (opened, kind) => { if (!opened.state?.loaded) throw new Error('không mở được tài liệu'); const page = await Page.open(opened.id, true); await page.focus(); await sleep(500); if (kind) await positions[kind](page, { sentences: 'A40' }); return page; };
  // Gõ mỗi giây một dấu. Ô bảng tính phải Enter thì chữ mới vào ô
  async function type(page, kind, seconds, marks = []) {
    for (const end = Date.now() + seconds * 1000; Date.now() < end;) {
      const m = mark();
      await page.send('Input.insertText', { text: ` ${m}` });
      if (kind === 'xlsx') await page.key('Enter', 'Enter', 13);
      marks.push([m, Date.now()]);
      await sleep(1000);
    }
    return marks;
  }
  async function create() {
    const home = await homePage(), before = new Set((await targets()).map(x => x.id)), begin = Date.now();
    await home.click(...await home.eval(`(() => { const r = document.querySelector('[l10n="newDoc"]').getBoundingClientRect(); return [r.x + r.width / 2, r.y - 40]; })()`));
    home.close();
    return ready(before, begin);
  }
  const listed = async () => { const home = await homePage(); try { return await home.eval(`[...document.querySelectorAll('#box-recovery .file-list-body .row:not(.lost)')].map(e => e.querySelector('.name').textContent.replace(/\\s+/g, ' ').trim().replace(/ (?=\\.\\w+$)/, ''))`); } finally { home.close(); } };
  // Bấm vào mục trong danh sách khôi phục, lưu thành tệp khác rồi đọc lại từ đĩa
  async function restore(name, file, marks, at, limit = most) {
    const home = await homePage(), before = new Set((await targets()).map(x => x.id)), begin = Date.now();
    const where = await home.eval(`(() => { const e = [...document.querySelectorAll('#box-recovery .file-list-body .row')].find(e => e.querySelector('.name').textContent.replace(/\\s/g, '') === ${JSON.stringify(name.replace(/\s/g, ''))}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return [r.x + 120, r.y + r.height / 2]; })()`);
    if (!where) { home.close(); return { why: 'không có trong danh sách khôi phục' }; }
    await sleep(900);
    await home.click(...where);
    home.close();
    const page = await show(await ready(before, begin));
    try {
      await page.shot(file.replace(/\.\w+$/, '.png'));
      await page.key('s', 'KeyS', 83, 2);
      await t.pickFile(file, 'hộp Lưu');
      await closeFile(page);
    } finally { page.close(); }
    const r = has(file, marks.map(m => m[0]));
    if (!r.readable) return { why: `tệp lưu ra không đọc được: ${r.reason}` };
    const last = marks.filter(m => !r.missing.includes(m[0])).at(-1), holes = marks.filter(m => last && r.missing.includes(m[0]) && m[1] < last[1]);
    const lost = (at - (last ? last[1] : marks[0][1])) / 1000;
    return { lost: Math.round(lost * 10) / 10, why: !last ? 'không còn dấu nào đã gõ' : holes.length ? `mất ${holes.length} dấu ở giữa` : lost > limit ? `mất ${lost.toFixed(0)} giây` : '' };
  }
  const judgeOne = (id, r) => book.add(id, r.why ? 'FAIL' : 'PASS', { text: `${plan[id].title.split(':')[0]}${r.lost === undefined ? '' : `: mất ${r.lost} giây cuối`}`, expected: plan[id].most, actual: r.lost, reason: r.why || undefined });

  try {
    if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
    known(o, t, book, plan, 'recover');
    const put = powershell('fresh_profile.ps1', ['-Folder', kept, '-Save'], 60000);
    if (put.status !== 0) throw new Error(`không cất được hồ sơ cũ: ${put.out || put.err}`);
    saved = true;
    faults = await Desk.script('faults.ps1', ['-Folder', o.app]);
    const open = path.join(o.out, 'dang-mo'), back = path.join(o.out, 'khoi-phuc'), files = {}, before = {}, typed = {};
    for (const d of [open, back]) fs.mkdirSync(d, { recursive: true });

    // Năm tài liệu cùng mở, gõ ở từng tài liệu rồi tắt ngang
    await start();
    for (const kind of KINDS) {
      files[kind] = path.join(open, t.catalog.samples[kind]);
      fs.copyFileSync(path.join(o.samples, t.catalog.samples[kind]), files[kind]);
      before[kind] = hash(files[kind]);
      const page = await show(await t.open(files[kind]), kind);
      typed[kind] = await type(page, kind, 6);
      page.close();
    }
    const fresh = await show(await create());
    typed.new = await type(fresh, 'docx', 6);
    const name = (await fresh.eval('document.title', 'main/index')).replace(/^\*\s*/, '').split(' - ')[0];
    fresh.close();
    let at = await crash();
    const changed = KINDS.filter(k => hash(files[k]) !== before[k]);
    // Giữ riêng bản nháp của tệp DOCX cho bài thử nhận nhầm ở dưới
    const spare = path.join(o.out, 'nhap'), draft = fs.readdirSync(bin).map(d => path.join(bin, d)).find(d => fs.existsSync(path.join(d, 'asc_name.info')) && fs.readFileSync(path.join(d, 'asc_name.info'), 'utf8').includes(t.catalog.samples.docx));
    if (draft) fs.cpSync(draft, spare, { recursive: true });

    await start();
    const names = await listed(), want = [...KINDS.map(k => t.catalog.samples[k]), name], flat = s => s.replace(/\s/g, '');
    const absent = want.filter(n => !names.some(x => flat(x) === flat(n)));
    book.add('recover.list', absent.length || names.length !== want.length ? 'FAIL' : 'PASS', { actual: names.length, expected: want.length, reason: absent.length ? `thiếu ${absent.join(', ')}` : names.length !== want.length ? `có ${names.length} mục: ${names.join(', ')}` : undefined });
    for (const kind of KINDS) judgeOne(`recover.${kind}`, await restore(t.catalog.samples[kind], path.join(back, t.catalog.samples[kind]), typed[kind], typed[kind].at(-1)[1] + 1000).catch(e => ({ why: e.message })));
    judgeOne('recover.new', await restore(name, path.join(back, 'chưa đặt tên.docx'), typed.new, at).catch(e => ({ why: e.message })));
    changed.push(...KINDS.filter(k => !changed.includes(k) && hash(files[k]) !== before[k]));
    book.add('recover.original', changed.length ? 'FAIL' : 'PASS', { reason: changed.length ? `${changed.join(', ')} đã bị đổi` : undefined });
    await sleep(500);
    const still = await listed();
    book.add('recover.done', still.length ? 'FAIL' : 'PASS', { reason: still.length ? `còn ${still.join(', ')}` : undefined });

    // Windows có 65.536 tên cho tệp tạm. Chiếm hết, chỉ chừa đúng tên của một bản nháp còn sót lại, rồi mở một tài liệu khác
    if (!draft) book.add('recover.own', 'BLOCKED', { reason: 'không có bản nháp nào để thử' });
    else {
      const left = path.join(bin, 'DE_7A7A'), taken = [], file = path.join(open, 'của riêng.docx');
      fs.copyFileSync(path.join(o.samples, t.catalog.samples.docx), file);
      fs.cpSync(spare, left, { recursive: true });
      for (let n = 1; n < 65536; n++) if (n !== 0x7A7A) { taken.push(path.join(bin, `DE_${n.toString(16)}.tmp`)); fs.writeFileSync(taken.at(-1), ''); }
      const state = () => ['Editor.bin', 'changes/changes0.json'].map(f => fs.existsSync(path.join(left, f)) ? hash(path.join(left, f)) : 'mất').join();
      const was = state();
      let why = '';
      try {
        const page = await show(await t.open(file));
        const text = await page.eval(`Asc.editor.WordControl.m_oLogicDocument.GetAllParagraphs({ All: true }).map(p => p.GetText()).join(' ')`, 'main/index');
        await page.shot(path.join(o.out, 'cua-rieng.png'));
        if (typed.docx.some(m => text.includes(m[0]))) why = 'tài liệu mở ra bằng bản nháp của tài liệu khác';
        await closeFile(page);
        page.close();
      } catch (e) { why = e.message; }
      if (!why && state() !== was) why = 'bản nháp cũ đã bị đổi hoặc bị xóa';
      for (const f of taken) fs.rmSync(f, { force: true });
      fs.rmSync(left, { recursive: true, force: true });
      book.add('recover.own', why ? 'FAIL' : 'PASS', { reason: why || undefined });
    }

    // Gõ liền tay, không lúc nào nghỉ quá một phần tư giây: chương trình chờ lúc rảnh mới ghi thì sẽ không bao giờ ghi
    const long = path.join(open, 'gõ liền.docx');
    fs.copyFileSync(path.join(o.samples, t.catalog.samples.docx), long);
    async function steady(file, kind, seconds) {
      const page = await show(await t.open(file), kind), marks = [];
      for (const end = Date.now() + seconds * 1000; Date.now() < end;) {
        const m = mark();
        await page.send('Input.insertText', { text: ` ${m}` });
        marks.push([m, Date.now()]);
        for (const c of 'chữ') { await sleep(190); await page.send('Input.insertText', { text: c }); }
        if (kind === 'xlsx') await page.key('Enter', 'Enter', 13);
        await sleep(190);
      }
      page.close();
      return marks;
    }
    const marks = await steady(long, 'docx', most + 15);
    at = await crash();
    await start();
    judgeOne('recover.long', await restore('gõ liền.docx', path.join(back, 'gõ liền.docx'), marks, at).catch(e => ({ why: e.message })));
    for (const kind of KINDS.slice(1)) {
      const name = `gõ liền.${kind}`, file = path.join(open, name), { typing, lost } = t.catalog.recover_steady;
      fs.copyFileSync(path.join(o.samples, t.catalog.samples[kind]), file);
      const m = await steady(file, kind, typing);
      at = await crash();
      await start();
      judgeOne(`recover.steady.${kind}`, await restore(name, path.join(back, name), m, at, lost).catch(e => ({ why: e.message })));
    }

    // Tài liệu có mật khẩu: mở, gõ, tắt ngang, rồi tìm chữ của nó trong mọi tệp mà ứng dụng để lại
    const secret = path.join(open, 'mật.docx'), locked = t.python('protect.py', 'lock', o.app, path.join(o.samples, t.catalog.samples.docx), secret, SECRET);
    if (locked.status !== 0) for (const id of ['recover.secret', 'recover.unlock']) book.add(id, 'BLOCKED', { reason: `không tạo được tệp có mật khẩu: ${locked.out.trim()}` });
    else {
      // Chờ thẻ mới và ô nhập mật khẩu của nó. Trả về null khi tài liệu mở ra mà không hỏi gì
      const locker = async (known, begin = Date.now()) => {
        let target, p;
        while (!(target = (await targets()).find(x => !known.has(x.id) && x.type === 'page'))) { if (Date.now() - begin > 45000) throw new Error('không mở được thẻ mới'); await sleep(100); }
        for (;;) {
          try { p ??= await Page.open(target.id, true); const box = await p.center('.asc-window input[type=password]', 1000); await p.click(...box); return p; }
          catch (e) { if (await p?.eval(`!!(window.Asc && Asc.editor && Asc.editor.isDocumentLoadComplete)`, 'main/index').catch(() => false)) { p.close(); return null; } if (Date.now() - begin > 30000) throw new Error(`không thấy ô nhập mật khẩu: ${e.message}`); await sleep(200); }
        }
      };
      const enter = async (p, text) => { await p.key('a', 'KeyA', 65, 2); await p.send('Input.insertText', { text }); await p.key('Enter', 'Enter', 13); await sleep(1500); };
      let known = new Set((await targets()).map(x => x.id));
      const others = new Set(fs.existsSync(bin) ? fs.readdirSync(bin) : []);              // bản nháp của những tài liệu khác, nếu bài trước để lại
      await t.desk().run(path.join(o.app, 'editors.exe'), [secret], open);
      let p = await locker(known);
      if (!p) throw new Error('tệp có mật khẩu mà ứng dụng không hỏi');
      await enter(p, SECRET);
      p.close();
      const doc = await show(await ready(known, Date.now()), 'docx');
      await doc.send('Input.insertText', { text: ` ${PLAIN}` });
      await sleep(4000);
      await doc.shot(path.join(o.out, 'mat.png'));
      doc.close();
      await crash();
      const found = [], needles = [PLAIN, 'thanh toán'].flatMap(x => [Buffer.from(x, 'utf8'), Buffer.from(x, 'utf16le')]);
      const look = d => { for (const e of fs.readdirSync(d, { withFileTypes: true })) { const f = path.join(d, e.name); if (e.isDirectory()) look(f); else { const b = fs.readFileSync(f); if (needles.some(n => b.includes(n))) found.push(path.relative(bin, f)); } } };
      for (const d of fs.existsSync(bin) ? fs.readdirSync(bin) : []) if (!others.has(d)) look(path.join(bin, d));
      book.add('recover.secret', found.length ? 'FAIL' : 'PASS', { reason: found.length ? `đọc được chữ trong ${found.slice(0, 3).join(', ')}` : undefined, actual: found.length });
      await start();
      let why = '';
      try {
        const home = await homePage();
        known = new Set((await targets()).map(x => x.id));
        const where = await home.eval(`(() => { const e = [...document.querySelectorAll('#box-recovery .file-list-body .row')].find(e => e.querySelector('.name').textContent.replace(/\\s/g, '') === 'mật.docx'); if (!e) return null; e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return [r.x + 120, r.y + r.height / 2]; })()`);
        if (!where) throw new Error('không có trong danh sách khôi phục');
        await sleep(900);
        await home.click(...where);
        home.close();
        p = await locker(known);
        if (!p) throw new Error('mở ra ngay mà không hỏi mật khẩu');
        await enter(p, `${SECRET} sai`);
        p.close();
        p = await locker(known);
        if (!p) throw new Error('sai mật khẩu mà vẫn mở');
        await p.shot(path.join(o.out, 'mat-hoi-lai.png'));
        await enter(p, SECRET);
        p.close();
        const page = await show(await ready(known, Date.now())), file = path.join(back, 'mật.docx'), plain = path.join(back, 'mật-mở.docx');
        await page.key('s', 'KeyS', 83, 2);
        await t.pickFile(file, 'hộp Lưu');
        await closeFile(page);
        page.close();
        const opened = t.python('protect.py', 'open', o.app, file, plain, SECRET);
        why = opened.status !== 0 ? `tệp lưu ra: ${opened.out.trim()}` : has(plain, [PLAIN]).missing.length ? 'mất chữ đã gõ trước khi tắt ngang' : '';
      } catch (e) { why = e.message; }
      book.add('recover.unlock', why ? 'FAIL' : 'PASS', { reason: why || undefined });
    }
    const closed = await t.close();
    running = false;
    book.add('recover.close', closed.closed ? 'PASS' : 'FAIL', { reason: closed.closed ? undefined : `còn ${closed.left} tiến trình` });
  } catch (e) { error = e; }
  finally {
    if (running) await t.close().catch(() => {});
    faults?.end();
    if (saved) { const r = powershell('fresh_profile.ps1', ['-Folder', kept, '-Restore'], 60000); if (r.status !== 0) error ??= new Error(`CHƯA TRẢ LẠI hồ sơ cũ, nó đang ở ${kept}: ${r.out || r.err}`); }
  }
  return book.finish(judge, error);
}

let o;
try { o = options(process.argv.slice(2)); o.command[0] = 'recover.mjs'; if (!['smoke', 'qualification'].includes(o.profile)) throw new Error('bộ thử này luôn chạy đủ, không nhận --only hay --unikey'); }
catch (e) { console.log(e.message); process.exit(2); }
process.exitCode = await suite(o, realTools(o));
