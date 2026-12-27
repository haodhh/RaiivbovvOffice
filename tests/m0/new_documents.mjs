// SPDX-License-Identifier: AGPL-3.0-only
// Tài liệu mới có đúng ngôn ngữ, khổ giấy, phông và đơn vị không, từ lần mở đầu tiên và cả sau khi khởi động lại.
//   node tests/m0/new_documents.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--profile smoke|qualification] [--package <zip|exe>] [--hidden]
// Hồ sơ RaiivbovvOffice đang có được cất đi trong lúc thử rồi trả lại nguyên vẹn (fresh_profile.ps1).
import fs from 'node:fs';
import path from 'node:path';
import { answer } from './app_suite.mjs';
import { powershell, realTools, run } from './app_tools.mjs';
import { Book } from './book.mjs';
import { Page, targets } from './cdp.mjs';
import { ready } from './open_files.mjs';
import { options } from './run_app.mjs';

const TILE = { docx: 'newDoc', xlsx: 'newXlsx', pptx: 'newPptx' };
// Điều phải đúng cho từng ngôn ngữ giao diện
const EXPECT = {
  'vi-VN': { lcid: 0x042a, docx: { w: 210, h: 297, left: 30, right: 15, top: 20, bottom: 20, font: 'Times New Roman', size: 13, unit: 0 }, xlsx: { list: ';', decimal: ',', unit: 0 }, pptx: { unit: 0 } },
  'cs-CZ': { lcid: 0x0405, docx: { w: 210, h: 297, left: 25, right: 25, top: 25, bottom: 25, unit: 0 }, xlsx: { decimal: ',', unit: 0 }, pptx: { unit: 0 } },
  'en-US': { lcid: 0x0409, docx: { w: 210, h: 297 }, xlsx: { decimal: '.' }, pptx: {} },
};
// Đọc thẳng từ mô hình tài liệu đang mở
const READ = {
  docx: `(() => { const d = Asc.editor.WordControl.m_oLogicDocument, s = d.SectPr || d.GetSectionsInfo().Elements[0].SectPr, c = d.GetCalculatedTextPr();
    return { lcid: Asc.editor.asc_getDefaultLanguage(), w: Math.round(s.PageSize.W), h: Math.round(s.PageSize.H), left: Math.round(s.PageMargins.Left), right: Math.round(s.PageMargins.Right), top: Math.round(s.PageMargins.Top), bottom: Math.round(s.PageMargins.Bottom), font: c.RFonts?.Ascii?.Name, size: c.FontSize, unit: Common.Utils.Metric.getCurrentMetric() }; })()`,
  xlsx: `(() => { const a = Asc.editor; return { lcid: a.asc_getLocale(), decimal: a.asc_getDecimalSeparator(), list: a.asc_getFunctionArgumentSeparator ? a.asc_getFunctionArgumentSeparator() : undefined, unit: Common.Utils.Metric.getCurrentMetric() }; })()`,
  pptx: `(() => ({ lcid: Asc.editor.asc_getDefaultLanguage(), unit: Common.Utils.Metric.getCurrentMetric() }))()`,
};
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function suite(o, t) {
  const { value: plan, problem } = answer(t.python('report.py', 'plan', 'new', o.profile), 'report.py');
  if (!plan) { t.say(problem); return 2; }
  const book = new Book(o.out, { suite: 'new', profile: o.profile, plan, say: t.say }), judge = out => t.python('report.py', 'judge', out);
  const kept = path.join(o.out, 'ho-so-cu'), settings = path.join(process.env.LOCALAPPDATA, 'RaiivbovvOffice', 'DesktopEditors', 'data', 'settings.xml');
  let started = false, saved = false, error = null, closed = { closed: true };
  try {
    if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
    const known = answer(t.python('manifest.py', o.out, '--app', o.app, ...(o.pack ? ['--package', o.pack] : []), '--command', JSON.stringify(o.command)), 'manifest.py').value || { status: 'BLOCKED', reason: 'manifest.py lỗi' };
    book.add('new.source', known.status !== 'PASS' && plan['new.source'].need !== 'must' ? 'SKIP' : known.status, { reason: known.reason, actual: known.commit });
    const put = powershell('fresh_profile.ps1', ['-Folder', kept, '-Save'], 60000);
    if (put.status !== 0) throw new Error(`không cất được hồ sơ cũ: ${put.out || put.err}`);
    saved = true;
    const windows = run('powershell', ['-NoProfile', '-Command', '(Get-WinUserLanguageList)[0].LanguageTag; (Get-UICulture).Name'], { ms: 60000 }).out.trim().split(/\s+/).at(-1);
    for (const turn of [1, 2, 'cs']) {
      // Lần cuối đổi giao diện sang tiếng Séc, như khi chọn ngôn ngữ ở phần Thiết lập
      if (turn === 'cs') run('reg', ['add', 'HKCU\\Software\\RaiivbovvOffice\\DesktopEditors', '/v', 'locale', '/t', 'REG_SZ', '/d', 'cs-CZ', '/f'], { ms: 30000 });
      started = true;
      await t.start();
      const home = await Page.open((await targets()).find(x => x.url.includes('index.html?')).id, true);
      const language = await home.eval(`new URLSearchParams(location.search).get('lang')`);
      await home.shot(path.join(o.out, `trang-chu-${turn}.png`));
      if (turn === 1) {
        const want = /^en/i.test(windows) ? 'vi-VN' : windows;
        book.add('new.language', language.slice(0, 2) === want.slice(0, 2) ? 'PASS' : 'FAIL', { text: `giao diện lần đầu: ${language}, Windows: ${windows}`, expected: want, actual: language, reason: language.slice(0, 2) === want.slice(0, 2) ? undefined : `cần ${want}` });
      }
      if (turn === 'cs') book.add('new.cs.language', language === 'cs-CZ' ? 'PASS' : 'FAIL', { expected: 'cs-CZ', actual: language, reason: language === 'cs-CZ' ? undefined : `giao diện là ${language}` });
      const rules = turn === 'cs' && language !== 'cs-CZ' ? null : EXPECT[language];
      for (const kind of Object.keys(TILE)) {
        const key = `new.${turn}.${kind}`;
        if (!rules) { book.add(key, 'BLOCKED', { reason: `chưa có đáp án cho giao diện ${language}` }); continue; }
        const before = new Set((await targets()).map(x => x.id)), start = Date.now();
        const [x, y] = await home.eval(`(() => { const r = document.querySelector('[l10n="${TILE[kind]}"]').getBoundingClientRect(); return [r.x + r.width / 2, r.y - 40]; })()`);
        await home.click(x, y);
        const opened = await ready(before, start);
        if (!opened.state?.loaded) { book.add(key, 'FAIL', { reason: 'không tạo được tài liệu mới' }); continue; }
        const page = await Page.open(opened.id, true);
        await sleep(400);
        const got = await page.eval(READ[kind], 'main/index'), want = { lcid: rules.lcid, ...rules[kind] };
        await page.shot(path.join(o.out, `moi-${turn}-${kind}.png`));
        const wrong = Object.keys(want).filter(k => got[k] !== want[k]);
        book.add(key, wrong.length ? 'FAIL' : 'PASS', { text: `${plan[key].title.split(':')[0]} | ${JSON.stringify(got)}`, expected: want, actual: got, reason: wrong.length ? wrong.map(k => `${k}: cần ${JSON.stringify(want[k])}, thấy ${JSON.stringify(got[k])}`).join('; ') : undefined });
        await t.closePage(page);
        page.close();
      }
      home.close();
      closed = await t.close();
      started = false;
      if (!closed.closed) break;
    }
    book.add('new.close', closed.closed ? 'PASS' : 'FAIL', { reason: closed.closed ? undefined : `còn ${closed.left} tiến trình` });
    const stored = fs.existsSync(settings) ? fs.readFileSync(settings, 'utf8') : '', left = ['remote-debugging-port', 'remote-allow-origins', 'log-net-log'].filter(n => stored.includes(n));
    book.add('new.options', !stored ? 'BLOCKED' : left.length ? 'FAIL' : 'PASS', { reason: !stored ? 'không thấy settings.xml của lượt thử' : left.length ? `settings.xml còn giữ ${left.join(', ')}` : undefined });
  } catch (e) { error = e; }
  finally {
    if (started) await t.close().catch(() => {});
    if (saved) { const back = powershell('fresh_profile.ps1', ['-Folder', kept, '-Restore'], 60000); if (back.status !== 0) { error ??= new Error(`CHƯA TRẢ LẠI hồ sơ cũ, nó đang ở ${kept}: ${back.out || back.err}`); } }
  }
  return book.finish(judge, error);
}

let o;
try { o = options(process.argv.slice(2)); o.command[0] = 'new_documents.mjs'; if (!['smoke', 'qualification'].includes(o.profile)) throw new Error('bộ thử này luôn chạy đủ, không nhận --only hay --unikey'); }
catch (e) { console.log(e.message); process.exit(2); }
process.exitCode = await suite(o, realTools(o));
