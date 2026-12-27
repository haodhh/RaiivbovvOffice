// SPDX-License-Identifier: AGPL-3.0-only
// Trình tự của phép thử ứng dụng, tách khỏi phần điều khiển cửa sổ để thử được mà không cần Office.
// o: { app, samples, out, profile, only, method, pack, minutes }; t: các công cụ thật (app_tools.mjs) hoặc giả.
// Trả về mã thoát của report.py: 0 đủ và đúng, 1 có mục sai, 2 không chạy được, 3 thiếu hoặc vướng.
import fs from 'node:fs';
import path from 'node:path';
import { Book } from './book.mjs';

const KINDS = ['xlsx', 'pptx', 'docx', 'pdf'];
const PLACE = { sentences: 'A40', cells: 'K2' };              // ô đầu tiên khi gõ vào Bảng tính

// Kết quả JSON của một trình kiểm, hoặc lý do vì sao không có
export function answer(r, who) {
  if (r.timedOut) return { problem: `${who} chạy quá giờ, đã dừng` };
  try { return { value: JSON.parse(r.out.trim().split(/\r?\n/).at(-1)) }; } catch { /* xem dưới */ }
  const last = `${r.out}\n${r.err}`.trim().split(/\r?\n/).at(-1);
  return { problem: `${who} lỗi (mã ${r.status}): ${last || 'không in gì'}`.slice(0, 300) };
}

// Ghi mục "đang thử đúng gói nào": commit, mã kiểm tra, khớp từng tệp. Hồ sơ smoke không nêu gói thì bỏ qua mục này
export function known(o, t, book, plan, suite) {
  const got = answer(t.python('manifest.py', o.out, '--app', o.app, '--samples', o.samples, ...(o.pack ? ['--package', o.pack] : []), '--command', JSON.stringify(o.command || [])), 'manifest.py'), key = `${suite}.source`;
  const found = got.value || { status: 'BLOCKED', reason: got.problem };
  if (found.status !== 'PASS' && plan[key].need !== 'must') found.status = 'SKIP';
  book.add(key, found.status, { reason: found.reason, actual: found.commit });
  return found;
}

export async function runSuite(o, t) {
  const planned = t.python('report.py', 'plan', 'app', o.profile, ...(o.only.length ? ['--only', o.only.join(',')] : []), ...(o.method ? ['--method', o.method] : []));
  const { value: plan, problem } = answer(planned, 'report.py');
  if (!plan) { t.say(problem); return 2; }
  const book = new Book(o.out, { profile: o.profile, only: o.only, method: o.method, plan, say: t.say });
  const judge = out => t.python('report.py', 'judge', out);
  const methods = [...new Set(Object.values(plan).filter(p => p.need !== 'skip' && p.method).map(p => p.method))];
  const names = t.catalog.samples, deadline = t.now() + o.minutes * 60000;
  const inTime = () => { if (t.now() > deadline) throw new Error(`cả lượt chạy quá ${o.minutes} phút`); };
  const block = (kind, why, except = []) => {
    for (const [id, p] of Object.entries(plan)) if (p.kind === kind && book.wants(id) && !book.has(id) && !except.includes(id)) book.add(id, 'BLOCKED', { reason: why });
  };
  let started = false, unsaved = false, error = null;
  try {
    // 1. Đủ tệp mẫu chưa: thiếu thì những mục cần nó bị vướng, không được lặng lẽ bỏ qua
    const here = fs.existsSync(o.samples) ? fs.readdirSync(o.samples) : [];
    const kinds = KINDS.filter(k => book.wants(`app.type.${methods[0]}.${k}`));
    const ready = kinds.filter(k => here.includes(names[k]));
    for (const k of kinds.filter(k => !ready.includes(k))) block(k, `thiếu tệp mẫu ${names[k]}`);
    const strange = here.filter(f => !Object.values(names).includes(f));
    if (strange.length) book.note(`      tệp không có trong danh mục, không thử: ${strange.slice(0, 5).join(', ')}`);
    if (!ready.length) return book.finish(judge, new Error('không có tệp mẫu nào'));
    if (await t.isRunning()) return book.finish(judge, new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại'));

    // 2. Đang thử đúng gói nào
    const now = known(o, t, book, plan, 'app');
    book.note(`RaiivbovvOffice ${now.version || '?'}, commit ${now.commit?.slice(0, 7) || 'không rõ'}, hồ sơ ${o.profile}${o.method ? `, gõ bằng phím thật kiểu ${o.method}` : ''}`);

    // 3. Phím phải gõ, lấy trước khi mở ứng dụng để lỗi của bộ thử không bị tính cho ứng dụng
    const keys = {};
    for (const m of methods) {
      const read = (...set) => { const r = t.python('typing_kit.py', 'keys', m, ...set); return r.status === 0 ? r.out.split(/\r?\n/).filter(Boolean) : []; };
      keys[m] = { sentences: read(), cells: read('o') };
      if (keys[m].sentences.length !== t.catalog.sentences || keys[m].cells.length !== t.catalog.cells) throw new Error(`typing_kit.py cho ${keys[m].sentences.length} câu và ${keys[m].cells.length} ô, cần ${t.catalog.sentences} và ${t.catalog.cells}`);
    }

    // 4. Mở ứng dụng
    started = true;
    let opened;
    try { opened = await t.start(); } catch (e) { book.add('app.start', 'FAIL', { reason: e.message }); throw e; }
    book.add('app.start', 'PASS', { text: `cửa sổ mở sau ${opened.seconds.toFixed(1)} giây`, actual: +opened.seconds.toFixed(2) });
    const control = book.wants('app.network') ? await t.control() : '';

    // 5. Gõ, lưu, đọc lại từ đĩa
    for (const m of methods) {
      fs.mkdirSync(path.join(o.out, m), { recursive: true });
      for (const kind of ready) {
        inTime();
        const file = path.join(o.out, m, names[kind]), id = `app.type.${m}.${kind}`;
        fs.copyFileSync(path.join(o.samples, names[kind]), file);
        const before = fs.readFileSync(file);
        const { id: page, state, seconds } = await t.open(file);
        if (!state?.loaded) { book.add(id, 'FAIL', { reason: `không mở được sau ${seconds.toFixed(0)} giây` }); block(kind, `tệp ${m} không mở được`, Object.keys(plan).filter(k => plan[k].method !== m)); continue; }
        let saved;
        try { saved = await t.edit({ page, kind, method: m, file, keys: keys[m], place: PLACE, picture: path.join(o.out, `${m}-${kind}.png`) }); }
        catch (e) {
          unsaved = true;
          book.add(id, 'FAIL', { reason: `không gõ hoặc không lưu được: ${e.message}`, artifacts: [`${m}-${kind}.png`] });
          block(kind, `chưa gõ được ${m}`, Object.keys(plan).filter(k => plan[k].method !== m));
          continue;
        }
        const time = `mở ${seconds.toFixed(1)} giây, lưu ${saved.ms} ms`, timing = { open_s: +seconds.toFixed(2), save_ms: saved.ms };
        const look = (at, ...set) => answer(t.python('typing_kit.py', 'check', '--json', ...set, ...(kind === 'xlsx' ? ['--at', at] : []), file), 'typing_kit.py');
        const record = (key, name, got) => {
          const r = got.value?.[0], total = plan[key].total;
          if (!r) return book.add(key, 'BLOCKED', { reason: got.problem });
          const same = before.equals(fs.readFileSync(file)), ok = saved.saved && !same && r.right === total && r.total === total && !r.problems.length;
          const why = [!saved.saved && 'ứng dụng không ghi tệp', same && 'tệp trên đĩa không đổi', ...r.problems,
            r.wrong.length && `sai ${r.wrong.length}, đầu tiên cần "${r.wrong[0].want}", thấy "${r.wrong[0].got}"`].filter(Boolean).join('; ');
          book.add(key, ok ? 'PASS' : 'FAIL', { text: `${m} ${names[kind]}: ${name} ${r.right}/${total} | ${time}`, expected: total, actual: ok ? r.right : Math.min(r.right, total), reason: why || undefined, ...timing, wrong: r.wrong.length ? r.wrong : undefined });
          return r;
        };
        const r = record(id, 'đúng câu', look(PLACE.sentences));
        if (r) book.add(`app.dash.${m}.${kind}`, r.dash.length ? 'FAIL' : 'PASS', { text: `${m} ${names[kind]}: dấu gạch`, reason: r.dash.length ? `"${r.dash[0].want}" thành "${r.dash[0].got}"` : undefined });
        else book.add(`app.dash.${m}.${kind}`, 'BLOCKED', { reason: 'chưa đọc được tệp đã lưu' });
        if (kind === 'xlsx') record(`app.cells.${m}.xlsx`, 'ô liền nhau', look(PLACE.cells, '--o'));
      }
    }

    // 6. Để yên cho đủ thời gian đo mạng rồi đóng như người dùng
    if (control) await t.settle();
    const end = await t.close();
    started = false;
    const gone = end.closed && !end.left;
    // Tài liệu gõ dở ở bước hỏng còn chưa lưu, ứng dụng hỏi lại là đúng, nên không kết luận được gì về việc đóng
    book.add('app.close', gone ? 'PASS' : unsaved ? 'BLOCKED' : 'FAIL', { text: `đóng bằng nút X trong ${end.seconds.toFixed(1)} giây`, reason: gone ? undefined : `còn ${end.left} tiến trình sau ${end.seconds.toFixed(0)} giây${unsaved ? ', vì còn tài liệu chưa lưu do bước trước hỏng' : ''}${end.asks ? `, có hộp thông báo đang chờ (${end.asks})` : ''}`, artifacts: end.asks ? [end.asks] : undefined });
    const stray = t.strays();
    book.add('app.stray', stray.length ? 'FAIL' : 'PASS', { reason: stray.length ? stray.join(', ') : undefined });
    if (control) {
      const net = answer(t.python('read_netlog.py', '--json', '--control', control, t.netlog), 'read_netlog.py');
      const n = net.value || { status: 'BLOCKED', reason: net.problem };
      book.add('app.network', n.status, { text: `mạng: ${(n.outside || []).reduce((s, r) => s + r.count, 0)} yêu cầu ra ngoài, ${Object.keys(n.names || {}).length} tên máy ngoài được hỏi`, reason: n.reason, actual: n.events && { outside: n.outside, names: n.names, sent: n.sent, opened: n.opened, wpad: n.wpad, local: n.local?.length } });
    }

    // 7. Nhờ WPS và Windows mở lại
    for (const m of methods) {
      inTime();
      const office = ready.filter(k => k !== 'pdf' && book.wants(`app.reopen.${m}.${k}`) && !book.has(`app.reopen.${m}.${k}`));
      if (office.length) {
        const got = await t.wps(office.map(k => path.join(o.out, m, names[k])), m);
        for (const k of office) {
          const key = `app.reopen.${m}.${k}`, f = got.files?.[names[k]];
          if (got.absent) book.add(key, plan[key].need === 'must' ? 'BLOCKED' : 'SKIP', { reason: 'máy này không có WPS' });
          else if (!f) book.add(key, 'BLOCKED', { reason: got.problem || 'WPS không trả kết quả cho tệp này' });
          else book.add(key, f.status, { text: `WPS ${got.version || ''} mở lại ${m} ${names[k]}${f.note ? `: ${f.note}` : ''}`, reason: f.reason });
        }
      }
      if (ready.includes('pdf') && book.wants(`app.reopen.${m}.pdf`) && !book.has(`app.reopen.${m}.pdf`)) {
        const f = await t.pdf(path.join(o.out, m, names.pdf), m);
        book.add(`app.reopen.${m}.pdf`, f.status, { text: `Windows mở lại PDF ${m}${f.note ? `: ${f.note}` : ''}`, reason: f.reason });
      }
    }
  } catch (e) { error = e; }
  finally { if (started) await t.close().catch(() => {}); }
  return book.finish(judge, error);
}
