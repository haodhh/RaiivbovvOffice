// SPDX-License-Identifier: AGPL-3.0-only
// Khôi phục sau khi ứng dụng bị tắt ngang như mất điện: năm tài liệu đang mở cùng lúc, tài liệu chưa đặt tên, gõ liền không nghỉ, tài liệu có mật khẩu.
//   node tests/m0/recover.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--profile smoke|qualification] [--package <zip|exe>] [--hidden]
// Mỗi giây gõ một dấu riêng. Bộ gây sự cố báo lúc tắt thật, một mốc cho mọi tài liệu; recovered.mjs tính mất gì. Hồ sơ đang có được cất đi rồi trả lại
// (fresh_profile.ps1). Bỏ một bản nháp khỏi danh sách là đưa nó vào Thùng rác của Windows, nên mục đó chỉ chạy trên máy thử (biến CI).
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { answer, known } from './app_suite.mjs';
import { closeFile, homePage, positions, powershell, realTools } from './app_tools.mjs';
import { Book } from './book.mjs';
import { Page, targets } from './cdp.mjs';
import { Desk } from './desk.mjs';
import { ready } from './open_files.mjs';
import { measure, told } from './recovered.mjs';
import { options } from './run_app.mjs';

// Hai chữ bịa, không có trong từ điển hay giao diện nào: một chữ nằm sẵn trong tài liệu, một chữ gõ thêm
const KINDS = ['docx', 'xlsx', 'pptx', 'pdf'], SECRET = 'Mật khẩu thử 1', INSIDE = 'Sẵnmậtỷlệquằn', PLAIN = 'Gõthêmkínxoẹtử', DAY = 86400000;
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
    await faults.ask({ do: 'crash', ms: 0 }, 60000);
    const { killed, time: at } = await faults.ask({ do: 'wait' }, 60000);
    if (!killed) throw new Error('không tắt ngang được ứng dụng');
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
  // Từng dòng của danh sách khôi phục: tên, thư mục gốc, lúc đổi cuối
  const lines = async () => { const home = await homePage(); try { return await home.eval(`[...document.querySelectorAll('#box-recovery .file-list-body .row:not(.lost)')].map(e => ({ name: e.querySelector('.name').textContent.replace(/\\s+/g, ' ').trim().replace(/ (?=\\.\\w+$)/, ''), folder: e.querySelector('.col-location').textContent.trim(), date: e.querySelector('.col-date').textContent.trim() }))`); } finally { home.close(); } };
  const listed = async () => (await lines()).map(x => x.name);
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
    return measure(marks, r.missing, at, limit);
  }
  const judgeOne = (id, r) => book.add(id, r.why ? 'FAIL' : 'PASS', { text: `${plan[id].title.split(':')[0]}${told(r) && `: ${told(r)}`}`, expected: plan[id].most, actual: r.lost, outcome: r.typed === undefined ? undefined : { typed: r.typed, gone: r.gone, age: r.age }, reason: r.why || undefined });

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
    const together = at;                                     // năm tài liệu và mọi bản sao của bản nháp DOCX đều theo mốc này
    const changed = KINDS.filter(k => hash(files[k]) !== before[k]);
    // Giữ riêng bản nháp của tệp DOCX cho bài thử nhận nhầm ở dưới
    const spare = path.join(o.out, 'nhap'), draft = fs.readdirSync(bin).map(d => path.join(bin, d)).find(d => fs.existsSync(path.join(d, 'asc_name.info')) && fs.readFileSync(path.join(d, 'asc_name.info'), 'utf8').includes(t.catalog.samples.docx));
    if (draft) fs.cpSync(draft, spare, { recursive: true });

    await start();
    const names = await listed(), want = [...KINDS.map(k => t.catalog.samples[k]), name], flat = s => s.replace(/\s/g, '');
    const absent = want.filter(n => !names.some(x => flat(x) === flat(n)));
    const order = names.length === want.length && flat(names[0]) !== flat(name) ? `bản mới nhất là ${name} mà đứng đầu là ${names[0]}` : '';
    book.add('recover.list', absent.length || names.length !== want.length || order ? 'FAIL' : 'PASS', { actual: names.length, expected: want.length, reason: absent.length ? `thiếu ${absent.join(', ')}` : names.length !== want.length ? `có ${names.length} mục: ${names.join(', ')}` : order || undefined });
    // Mỗi dòng nói đúng thư mục của tài liệu, giờ đổi cuối gần lúc tắt, và trang nói bản nháp được giữ bao lâu
    const rows = await lines(), home = await homePage(), note = await home.eval(`document.querySelector('#recovery-note')?.textContent || ''`);
    await home.shot(path.join(o.out, 'danh-sach.png'));
    home.close();
    const minutes = text => { const m = text.match(/^(\d\d)\.(\d\d)\.(\d{4}) (\d\d):(\d\d)$/); return m ? (at - new Date(+m[3], m[2] - 1, +m[1], +m[4], +m[5])) / 60000 : NaN; };
    const vague = rows.filter(r => !(Math.abs(minutes(r.date)) < 5) || (flat(r.name) === flat(name) ? !/^(Chưa lưu lần nào|Never saved|Dosud neuloženo)$/.test(r.folder) : path.resolve(r.folder) !== path.resolve(open)));
    book.add('recover.told', vague.length || !/30/.test(note) ? 'FAIL' : 'PASS', { reason: vague.length ? `${vague[0].name}: thư mục "${vague[0].folder}", ngày "${vague[0].date}"` : !/30/.test(note) ? `lời ghi chú: "${note}"` : undefined });
    for (const kind of KINDS) judgeOne(`recover.${kind}`, await restore(t.catalog.samples[kind], path.join(back, t.catalog.samples[kind]), typed[kind], at).catch(e => ({ why: e.message })));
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

    // Bản nháp giả làm từ bản nháp thật ở trên: tên riêng, lần ghi cuối và lần đầu được hiện ra cách đây bao nhiêu ngày
    const inside = d => fs.readdirSync(d, { recursive: true }).filter(f => fs.statSync(path.join(d, f)).isFile() && path.basename(f) !== 'listed.info').sort(), print = d => fs.existsSync(d) ? inside(d).map(f => `${f} ${hash(path.join(d, f))}`).join() : 'mất';
    const plant = (name, code, written, seen) => {
      const to = path.join(bin, `DE_${code}`), info = path.join(to, 'asc_name.info'), day = n => new Date(Date.now() - n * DAY);
      fs.cpSync(spare, to, { recursive: true });
      fs.rmSync(path.join(to, 'listed.info'), { force: true });
      fs.renameSync(path.join(to, t.catalog.samples.docx), path.join(to, name));
      fs.writeFileSync(info, fs.readFileSync(info, 'utf8').replace(t.catalog.samples.docx, name));
      for (const f of inside(to)) fs.utimesSync(path.join(to, f), day(written), day(written));
      if (seen !== undefined) { fs.writeFileSync(path.join(to, 'listed.info'), ''); fs.utimesSync(path.join(to, 'listed.info'), day(seen), day(seen)); }
      return { name, to, was: print(to) };
    };
    const without = (names, ...drafts) => drafts.filter(d => !names.some(n => flat(n) === flat(d.name))).map(d => d.name);
    if (!draft) for (const id of ['recover.old', 'recover.keep', 'recover.remove']) book.add(id, 'BLOCKED', { reason: 'không có bản nháp nào để thử' });
    else {
      await t.close();
      running = false;
      const over = plant('đã hiện 31 ngày.docx', '0A01', 45, 31), unseen = plant('chưa hiện lần nào.docx', '0A02', 400), fresh = plant('đã hiện 29 ngày.docx', '0A03', 45, 29), again = plant('mới gõ thêm.docx', '0A04', 2, 40);
      await start();
      const now = await listed(), missing = without(now, unseen, fresh, again), changed = [unseen, fresh, again].filter(d => print(d.to) !== d.was).map(d => d.name);
      let why = fs.existsSync(over.to) || !without(now, over).length ? 'bản đã hiện 31 ngày vẫn còn' : missing.length ? `mất ${missing.join(', ')}` : changed.length ? `đã đổi ${changed.join(', ')}` : '';
      book.add('recover.old', why ? 'FAIL' : 'PASS', { reason: why || undefined });

      // Chọn "Cho tới khi tôi xóa" trong Thiết lập, rồi một bản cũ hơn một năm vẫn phải còn ở lần mở sau
      why = '';
      try {
        const page = await homePage(), at = sel => page.eval(`(() => { const e = ${sel}; if (!e) return null; e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return r.width ? [r.x + r.width / 2, r.y + r.height / 2] : null; })()`), press = async (what, sel) => { const spot = await at(sel); if (!spot) throw new Error(`không thấy ${what}`); await page.click(...spot); await sleep(700); };
        await press('mục Thiết lập', `document.querySelector('.tool-menu a[action="settings"]')`);
        await press('ô chọn số ngày giữ bản khôi phục', `document.querySelector('#opts-keep-drafts .dropdown-toggle')`);
        await page.shot(path.join(o.out, 'thiet-lap-ban-nhap.png'));
        await press('mục Cho tới khi tôi xóa', `[...document.querySelectorAll('#opts-keep-drafts .dropdown-menu li a')].at(-1)`);
        await press('nút Áp dụng', `[...document.querySelectorAll('.action-panel.settings button')].find(b => b.getClientRects().length && /áp dụng/i.test(b.textContent))`);
        page.close();
        await t.close();
        running = false;
        const old = plant('đã hiện hơn một năm.docx', '0A05', 420, 400);
        await start();
        const names = await listed();
        why = without(names, old).length || print(old.to) !== old.was ? 'bản cũ bị dọn dù đã chọn giữ' : without(names, unseen, fresh, again).length ? 'mất bản khác' : '';
        fs.rmSync(old.to, { recursive: true, force: true });
      } catch (e) { why = e.message; }
      book.add('recover.keep', why ? 'FAIL' : 'PASS', { reason: why || undefined });

      // Bỏ một bản bằng bảng chọn của nó. Rồi đang khôi phục một bản thì bỏ mọi bản còn lại: bản đang mở không được mất gì
      if (!process.env.CI) book.add('recover.remove', 'BLOCKED', { reason: 'mục này đưa bản nháp thử vào Thùng rác của Windows, chỉ chạy trên máy thử' });
      else {
        why = '';
        try {
          const page = await homePage(), where = (name, inner = '') => page.eval(`(() => { const e = [...document.querySelectorAll('#box-recovery .file-list-body .row')].find(e => e.querySelector('.name').textContent.replace(/\\s/g, '') === ${JSON.stringify(name.replace(/\s/g, ''))}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const r = (${JSON.stringify(inner)} ? e.querySelector(${JSON.stringify(inner)}) : e).getBoundingClientRect(); return ${JSON.stringify(inner)} ? [r.x + r.width / 2, r.y + r.height / 2] : [r.x + 120, r.y + r.height / 2]; })()`);
          await sleep(900);
          await page.click(...await where(again.name, '.col-more button'));
          await sleep(700);
          await page.shot(path.join(o.out, 'bo-ban-nhap.png'));
          const item = await page.eval(`(() => { const e = [...document.querySelectorAll('#pp-menu-files a')].find(a => a.getClientRects().length && /Thùng rác|Recycle|koše/.test(a.textContent)); if (!e) return null; const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
          if (!item) throw new Error('bảng chọn của bản nháp không nói tới Thùng rác');
          await page.click(...item);
          await sleep(1500);
          let names = await listed();
          why = fs.existsSync(again.to) || !without(names, again).length ? 'bản bị bỏ vẫn còn' : without(names, unseen, fresh).length || print(fresh.to) !== fresh.was ? 'bản khác bị mất theo' : '';
          const before = new Set((await targets()).map(x => x.id)), begin = Date.now();
          await page.click(...await where(unseen.name));
          const doc = await show(await ready(before, begin)), file = path.join(back, 'khôi phục khi đang bỏ bản khác.docx');
          await page.eval('window.sdk.LocalFileRemoveAllRecovers(); 1');
          await sleep(1500);
          names = await listed();
          page.close();
          why ||= names.length || fs.existsSync(fresh.to) ? `còn ${names.join(', ') || fresh.name}` : !fs.existsSync(unseen.to) ? 'bản đang mở bị mất thư mục làm việc' : '';
          await doc.key('s', 'KeyS', 83, 2);
          await t.pickFile(file, 'hộp Lưu');
          await closeFile(doc);
          doc.close();
          const rest = has(file, typed.docx.map(m => m[0]));
          why ||= !rest.readable ? `tệp lưu ra không đọc được: ${rest.reason}` : measure(typed.docx, rest.missing, together, most).why;
        } catch (e) { why = e.message; }
        book.add('recover.remove', why ? 'FAIL' : 'PASS', { reason: why || undefined });
      }
      for (const d of [over, unseen, fresh, again]) fs.rmSync(d.to, { recursive: true, force: true });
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
    const secret = path.join(open, 'mật.docx'), clear = path.join(o.out, 'chua-khoa.docx'), marked = t.python('protect.py', 'mark', path.join(o.samples, t.catalog.samples.docx), clear, INSIDE);
    const locked = marked.status ? marked : t.python('protect.py', 'lock', o.app, clear, secret, SECRET);
    // Công cụ tìm phải thấy mọi mẫu đối chứng do chính nó viết ra, thì "không thấy gì" ở dưới mới có nghĩa
    const search = places => { const ask = path.join(o.out, 'tim-chu.json'); fs.writeFileSync(ask, JSON.stringify({ words: { 'chữ có sẵn': INSIDE, 'chữ gõ thêm': PLAIN }, places })); return answer(t.python('traces.py', ask), 'traces.py'); };
    const example = path.join(o.out, 'doi-chung'), made = answer(t.python('traces.py', '--control', example, PLAIN), 'traces.py').value?.files || [], caught = new Set((search([{ name: 'đối chứng', folder: example }]).value?.found || []).map(f => f.file)), unseenByTool = made.filter(f => !caught.has(f));
    book.add('recover.traces', !made.length || unseenByTool.length ? 'FAIL' : 'PASS', { actual: caught.size, expected: made.length || undefined, reason: !made.length ? 'không viết được mẫu đối chứng' : unseenByTool.length ? `không thấy ${unseenByTool.join(', ')}` : undefined });
    fs.rmSync(example, { recursive: true, force: true });
    fs.rmSync(clear, { force: true });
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
      const since = Math.floor(Date.now() / 1000) - 2;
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
      // Dữ liệu của ứng dụng thì xem hết, kể cả bộ nhớ đệm và bản nháp cũ. Thư mục dùng chung thì chỉ xem tệp vừa đổi, trừ chỗ của chính bài thử
      const folders = [['dữ liệu ứng dụng', path.join(process.env.LOCALAPPDATA, 'RaiivbovvOffice')], ['dữ liệu ứng dụng (Roaming)', path.join(process.env.APPDATA, 'RaiivbovvOffice')], ['cạnh tài liệu', open], ['thư mục cài', o.app, since], ['thư mục tạm', os.tmpdir(), since]];
      const { value: seen, problem: broken } = search(folders.map(([name, folder, from]) => ({ name, folder, since: from, skip: path.resolve(folder).startsWith(path.resolve(o.out)) ? [] : [o.out] })));
      const shut = (seen?.unread || []).filter(u => u.place.startsWith('dữ liệu')), found = seen?.found || [];
      book.add('recover.secret', broken || shut.length ? 'BLOCKED' : found.length ? 'FAIL' : 'PASS', { actual: seen ? seen.looked : undefined, outcome: seen ? { looked: seen.looked, bytes: seen.bytes, found: found.slice(0, 20) } : undefined,
        reason: broken || (shut.length ? `không đọc được ${shut.slice(0, 3).map(u => u.file).join(', ')}` : found.length ? `đọc được ${found[0].word} trong ${found.slice(0, 3).map(f => `${f.place}: ${f.file} (${f.how})`).join('; ')}` : undefined) });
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
        why = opened.status !== 0 ? `tệp lưu ra: ${opened.out.trim()}` : has(plain, [PLAIN, INSIDE]).missing.length ? 'mất chữ đã gõ trước khi tắt ngang' : '';
        fs.rmSync(plain, { force: true });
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
