// SPDX-License-Identifier: AGPL-3.0-only
// Chèn chữ vào PDF ở nhiều cỡ cửa sổ, lặp lại nhiều lần: nút lệnh có thể nằm trong menu "Thêm" khi cửa sổ hẹp, hoặc
// sau một thẻ đang thu gọn. Mỗi lần: mở bản sao mới, chèn khung chữ, gõ 20 câu, lưu, đóng thẻ, đọc lại từ đĩa.
//   node tests/m0/pdf_matrix.mjs <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả> [--profile smoke|qualification] [--package <zip|exe>] [--hidden]
// Danh sách cỡ cửa sổ và số lần nằm ở catalog.json. Mã thoát như report.py.
import fs from 'node:fs';
import path from 'node:path';
import { answer } from './app_suite.mjs';
import { realTools } from './app_tools.mjs';
import { Book } from './book.mjs';
import { options } from './run_app.mjs';

async function matrix(o, t) {
  const { value: plan, problem } = answer(t.python('report.py', 'plan', 'pdf', o.profile), 'report.py');
  if (!plan) { t.say(problem); return 2; }
  const book = new Book(o.out, { suite: 'pdf', profile: o.profile, plan, say: t.say }), judge = out => t.python('report.py', 'judge', out);
  const sample = path.join(o.samples, t.catalog.samples.pdf);
  let started = false, error = null, size = '';
  try {
    if (!fs.existsSync(sample)) throw new Error(`thiếu tệp mẫu ${path.basename(sample)}`);
    if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
    const known = answer(t.python('manifest.py', o.out, '--app', o.app, '--samples', o.samples, ...(o.pack ? ['--package', o.pack] : []), '--command', JSON.stringify(o.command)), 'manifest.py').value || { status: 'BLOCKED', reason: 'manifest.py lỗi' };
    book.add('pdf.source', known.status !== 'PASS' && plan['pdf.source'].need !== 'must' ? 'SKIP' : known.status, { reason: known.reason, actual: known.commit });
    const read = file => answer(t.python('typing_kit.py', 'check', '--json', file), 'typing_kit.py');
    const plainFile = read(sample).value?.[0];
    book.add('pdf.control', plainFile && plainFile.right === 0 ? 'PASS' : 'FAIL', { reason: plainFile?.right === 0 ? undefined : 'trình kiểm cho tệp chưa chèn gì là đúng' });
    started = true;
    const { seconds } = await t.start();
    book.add('pdf.start', 'PASS', { actual: seconds });
    for (const [id, p] of Object.entries(plan)) {
      if (!p.window) continue;
      if (size !== p.window) { size = p.window; await t.size(...size.split('x').map(Number)); }
      const name = id.replace(/^pdf\./, '').replaceAll('.', '-'), file = path.join(o.out, `${name}.pdf`);
      const keys = { sentences: t.python('typing_kit.py', 'keys', p.method).out.split(/\r?\n/).filter(Boolean) };
      if (keys.sentences.length !== p.total) throw new Error('không lấy được phím gõ');
      fs.copyFileSync(sample, file);
      const before = fs.readFileSync(file), opened = await t.open(file);
      if (!opened.state?.loaded) { book.add(id, 'FAIL', { reason: 'không mở được' }); continue; }
      try {
        const saved = await t.edit({ page: opened.id, kind: 'pdf', method: p.method, file, keys, picture: path.join(o.out, `${name}.png`), folded: p.folded });
        const got = read(file), r = got.value?.[0], same = before.equals(fs.readFileSync(file));
        if (!r) { book.add(id, 'BLOCKED', { reason: got.problem }); continue; }
        const ok = saved.saved && !same && r.right === p.total && !r.problems.length && !r.dash.length;
        book.add(id, ok ? 'PASS' : 'FAIL', { text: `${p.title}: ${r.right}/${p.total}, lưu ${saved.ms} ms`, expected: p.total, actual: r.right, reason: ok ? undefined : [same && 'tệp trên đĩa không đổi', ...r.problems, r.wrong[0] && `cần "${r.wrong[0].want}", thấy "${r.wrong[0].got}"`, r.dash[0] && 'đổi dấu gạch'].filter(Boolean).join('; ') });
      } catch (e) { book.add(id, 'FAIL', { reason: e.message, artifacts: [`${name}.png`] }); }
    }
    const end = await t.close();
    started = false;
    book.add('pdf.close', end.closed ? 'PASS' : 'FAIL', { reason: end.closed ? undefined : `còn ${end.left} tiến trình` });
  } catch (e) { error = e; }
  finally { if (started) await t.close().catch(() => {}); }
  return book.finish(judge, error);
}

let o;
try { o = options(process.argv.slice(2)); o.command[0] = 'pdf_matrix.mjs'; if (!['smoke', 'qualification'].includes(o.profile)) throw new Error('bộ thử này luôn chạy đủ, không nhận --only hay --unikey'); }
catch (e) { console.log(e.message); process.exit(2); }
process.exitCode = await matrix(o, realTools(o));
