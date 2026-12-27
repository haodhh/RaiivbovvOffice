// SPDX-License-Identifier: AGPL-3.0-only
// Mở tài liệu từ dòng lệnh và từ Explorer, ở thư mục thường, đường dẫn tiếng Việt và thư mục chỉ đọc: tài liệu phải mở
// được, và cạnh nó không được có thêm tệp nào (nhật ký, bản tạm).
//   node tests/m0/start_places.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--profile smoke|qualification] [--package <zip|exe>] [--hidden]
import fs from 'node:fs';
import path from 'node:path';
import { answer } from './app_suite.mjs';
import { realTools, run } from './app_tools.mjs';
import { Book } from './book.mjs';
import { Page, targets } from './cdp.mjs';
import { Desk } from './desk.mjs';
import { ready } from './open_files.mjs';
import { options } from './run_app.mjs';

const PLACES = { plain: 'thuong', unicode: 'Hồ sơ năm 2026 (bản nháp)', readonly: 'chi-doc' };
const CLASS = 'RaiivbovvOffice.Document.12';                  // loại tệp .docx mà bộ cài đăng ký
const sleep = ms => new Promise(r => setTimeout(r, ms));
const icacls = (...args) => run('icacls', args, { ms: 30000 });

async function suite(o, t) {
  const { value: plan, problem } = answer(t.python('report.py', 'plan', 'start', o.profile), 'report.py');
  if (!plan) { t.say(problem); return 2; }
  const book = new Book(o.out, { suite: 'start', profile: o.profile, plan, say: t.say }), judge = out => t.python('report.py', 'judge', out);
  const exe = path.join(o.app, 'editors.exe'), sample = path.join(o.samples, t.catalog.samples.docx), port = process.env.CDP_PORT || '9333';
  const user = run('whoami', [], { ms: 30000 }).out.trim(), locked = [];
  let desk, error = null, worst = { closed: true, left: 0 };
  const close = async () => {
    await desk.ask({ do: 'close' }).catch(() => {});
    let left = 1;
    for (const start = Date.now(); left && Date.now() - start < 20000; await sleep(250)) left = (await desk.ask({ do: 'count' })).count;
    if (left) { worst = { closed: false, left }; run('powershell', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(import.meta.dirname, 'stop_app.ps1'), '-Folder', o.app], { ms: 60000 }); }
  };
  try {
    if (!fs.existsSync(sample)) throw new Error(`thiếu tệp mẫu ${path.basename(sample)}`);
    if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
    const known = answer(t.python('manifest.py', o.out, '--app', o.app, '--samples', o.samples, ...(o.pack ? ['--package', o.pack] : []), '--command', JSON.stringify(o.command)), 'manifest.py').value || { status: 'BLOCKED', reason: 'manifest.py lỗi' };
    book.add('start.source', known.status !== 'PASS' && plan['start.source'].need !== 'must' ? 'SKIP' : known.status, { reason: known.reason, actual: known.commit });
    const registered = run('reg', ['query', `HKCR\\${CLASS}\\shell\\open\\command`, '/ve'], { ms: 30000 }), forThis = registered.status === 0 && registered.out.toLowerCase().includes(o.app.toLowerCase());
    const program = () => fs.readdirSync(o.app).filter(f => /\.(log|txt|dmp)$/i.test(f)), before = program();
    desk = await Desk.open(o.app, o.hidden ? 'RaiivbovvOfficeThu' : '');
    for (const [id, p] of Object.entries(plan)) {
      if (!p.way) continue;
      if (p.way === 'explorer' && !forThis) { book.add(id, plan[id].need === 'must' ? 'BLOCKED' : 'SKIP', { reason: 'bản này chưa đăng ký với Windows' }); continue; }
      const dir = path.join(o.out, p.way, PLACES[p.place]), file = path.join(dir, 'Giấy đề nghị.docx');
      fs.mkdirSync(dir, { recursive: true });
      fs.copyFileSync(sample, file);
      const hash = fs.readFileSync(file);
      if (p.place === 'readonly') { fs.chmodSync(file, 0o444); icacls(dir, '/deny', `${user}:(OI)(CI)(WD,AD,DC,DE)`); locked.push(dir); }
      const start = Date.now();
      let opened;
      if (p.way === 'cli') {
        // Đứng ngay trong thư mục của tài liệu, như khi gõ lệnh ở đó
        await desk.run(exe, [`--remote-debugging-port=${port}`, '--remote-allow-origins=*', path.basename(file)], dir);
        opened = await ready(new Set(), start, true);
      } else {
        // Explorer không cho thêm tham số, nên mở ứng dụng trước rồi mới mở tệp như bấm đúp
        await desk.run(exe, [`--remote-debugging-port=${port}`, '--remote-allow-origins=*'], o.out);
        while (!await targets().then(x => x.length, () => 0)) { if (Date.now() - start > 60000) throw new Error('ứng dụng không mở'); await sleep(100); }
        await sleep(2000);
        const old = new Set((await targets()).map(x => x.id));
        await desk.shell(file, CLASS);
        opened = await ready(old, Date.now());
      }
      const loaded = !!opened.state?.loaded;
      if (loaded) { const page = await Page.open(opened.id, true); await sleep(1500); await page.shot(path.join(o.out, `${p.way}-${p.place}.png`)); page.close(); }
      await close();
      const left = fs.readdirSync(dir).filter(f => f !== path.basename(file)), same = hash.equals(fs.readFileSync(file));
      const why = [!loaded && 'không mở được tài liệu', left.length && `để lại ${left.join(', ')}`, !same && 'tài liệu bị đổi dù chỉ mở xem'].filter(Boolean).join('; ');
      book.add(id, why ? 'FAIL' : 'PASS', { reason: why || undefined, actual: { seconds: +opened.seconds.toFixed(1), files: left } });
    }
    const added = program().filter(f => !before.includes(f));
    book.add('start.program', added.length ? 'FAIL' : 'PASS', { reason: added.length ? added.join(', ') : undefined });
    book.add('start.close', worst.closed ? 'PASS' : 'FAIL', { reason: worst.closed ? undefined : `còn ${worst.left} tiến trình` });
  } catch (e) { error = e; if (desk) await close().catch(() => {}); }
  finally { for (const d of locked) icacls(d, '/remove:d', user); desk?.end(); }
  return book.finish(judge, error);
}

let o;
try { o = options(process.argv.slice(2)); o.command[0] = 'start_places.mjs'; if (!['smoke', 'qualification'].includes(o.profile)) throw new Error('bộ thử này luôn chạy đủ, không nhận --only hay --unikey'); }
catch (e) { console.log(e.message); process.exit(2); }
process.exitCode = await suite(o, realTools(o));
