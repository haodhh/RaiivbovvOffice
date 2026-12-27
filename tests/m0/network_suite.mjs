// SPDX-License-Identifier: AGPL-3.0-only
// Trình tự đo mạng của cả ứng dụng, tách khỏi phần điều khiển để thử được mà không cần Office.
// Hai nguồn đo độc lập: sự kiện mạng của Windows theo từng tiến trình (net_trace.ps1) và nhật ký của Chromium. Nguồn nào
// không thấy yêu cầu đối chứng thì không được dùng để kết luận là yên.
import fs from 'node:fs';
import path from 'node:path';
import { answer } from './app_suite.mjs';
import { Book } from './book.mjs';

const KINDS = ['docx', 'xlsx', 'pptx', 'pdf'];
// Trang kiểm tra kết nối công khai của chính Windows. Chỉ gọi để chứng minh nguồn đo thấy được dữ liệu ra ngoài.
export const OUTSIDE = 'www.msftconnecttest.com';
const START = 90000;                                          // bộ cập nhật của Chromium gọi lần hai sau đúng một phút

export async function runNetwork(o, t) {
  const { value: plan, problem } = answer(t.python('report.py', 'plan', 'network', o.profile), 'report.py');
  if (!plan) { t.say(problem); return 2; }
  const book = new Book(o.out, { suite: 'network', profile: o.profile, plan, say: t.say }), judge = out => t.python('report.py', 'judge', out);
  const keys = t.python('typing_kit.py', 'keys', 'telex').out.split(/\r?\n/).filter(Boolean), cells = t.python('typing_kit.py', 'keys', 'telex', 'o').out.split(/\r?\n/).filter(Boolean);
  const phases = [], undone = {}, printed = {}, name = `doi-chung-${process.pid}.invalid`;
  const during = async (phase, work, allow = []) => { const from = t.now(); try { return await work(); } finally { phases.push({ name: phase, from, to: t.now(), allow }); } };
  const step = async (phase, what, work) => { try { await work(); return true; } catch (e) { (undone[phase] ??= []).push(`${what}: ${e.message}`); return false; } };
  let saved = false, tracing = false, blocked = false, open = false, error = null, closed = [], online = null;
  const close = async () => { const r = await t.close(); open = false; closed.push(r); return r; };
  const start = async log => { const r = await t.start(log); open = true; return r; };
  try {
    if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
    const known = answer(t.python('manifest.py', o.out, '--app', o.app, '--samples', o.samples, ...(o.pack ? ['--package', o.pack] : []), '--command', JSON.stringify(o.command)), 'manifest.py').value || { status: 'BLOCKED', reason: 'manifest.py lỗi' };
    book.add('network.source', known.status !== 'PASS' && plan['network.source'].need !== 'must' ? 'SKIP' : known.status, { reason: known.reason, actual: known.commit });
    t.profile('-Save');
    saved = true;
    const why = t.trace('-Start');
    tracing = !why;
    if (why) book.note(`      không ghi được sự kiện mạng của Windows: ${why}`);

    // 1. Hồ sơ mới: để yên lúc mới mở, đi qua trang chủ, làm việc, rồi để yên lâu
    await during('new.start', async () => { await start('netlog-moi.json'); await t.sleep(START); });
    const port = await during('control', async () => {
      const local = await t.control();
      await t.request(`http://${name}/`);
      online = await t.request(`http://${OUTSIDE}/connecttest.txt`);
      await t.sleep(3000);
      return local.split('/')[0];
    });
    phases.at(-1).allow = [port, name];
    await during('new.tour', () => step('new.tour', 'trang chủ', async () => { const seen = await t.tour(); if (!seen.length) throw new Error('không thấy mục nào'); book.note(`      đã xem các mục: ${seen.join(', ')}`); }));
    await during('new.work', async () => {
      for (const kind of KINDS) {
        const file = path.join(o.out, 'lam-viec', t.catalog.samples[kind]);
        fs.mkdirSync(path.dirname(file), { recursive: true });
        await step('new.work', kind, async () => {
          fs.copyFileSync(path.join(o.samples, t.catalog.samples[kind]), file);
          const { id: page, state } = await t.open(file);
          if (!state?.loaded) throw new Error('không mở được');
          await t.edit({ page, kind, method: 'telex', file, keys: { sentences: keys, cells }, place: { sentences: 'A40', cells: 'K2' }, picture: path.join(o.out, `lam-viec-${kind}.png`),
            after: async p => { const pdf = path.join(o.out, `in-${kind}.pdf`); try { printed[kind] = await t.print(p, pdf) ? answer(t.python('print_check.py', pdf), 'print_check.py') : { absent: true }; } catch (e) { printed[kind] = { problem: e.message }; } } });
        });
      }
    });
    await during('new.idle', () => step('new.idle', 'mở tài liệu', async () => {
      const file = path.join(o.out, 'lam-viec', t.catalog.samples.docx), { state } = await t.open(file);
      await t.sleep(o.idle * 60000);
      if (!state?.loaded) throw new Error('không mở được');
    }));
    await close();
    for (const kind of KINDS) {
      const r = printed[kind] || { problem: 'chưa in được vì bước trước hỏng' }, id = `network.print.${kind}`;
      if (r.absent) book.add(id, plan[id].need === 'must' ? 'BLOCKED' : 'SKIP', { reason: 'máy này không có máy in Microsoft Print to PDF' });
      else book.add(id, r.value?.status || 'FAIL', { reason: r.value ? r.value.reason : r.problem, actual: r.value?.note, artifacts: [`in-${kind}.pdf`] });
    }

    // 2. Hồ sơ cũ: chính hồ sơ vừa dùng
    let again = '';
    await during('old.start', async () => { await start('netlog-cu.json'); again = await t.control(); await t.sleep(START); });
    phases.at(-1).allow = [again.split('/')[0]];
    await close();
    const log = answer(t.python('read_netlog.py', '--json', '--control', again, path.join(o.out, 'netlog-cu.json')), 'read_netlog.py'), n = log.value || { status: 'BLOCKED', reason: log.problem };
    book.add('network.browser', n.status, { reason: n.reason, actual: n.events && { events: n.events, outside: n.outside?.length, names: Object.keys(n.names || {}).length, wpad: n.wpad } });

    // 3. Không có mạng: chặn mọi chương trình của ứng dụng ở tường lửa, rồi tạo, lưu, mở lại đủ bốn loại
    const refused = t.block('-On'), from = t.now();
    blocked = !refused;
    const opened = await start('netlog-chan.json').then(r => r, e => ({ problem: e.message }));
    book.add('network.offline.start', opened.problem ? 'FAIL' : refused ? 'BLOCKED' : 'PASS', { reason: opened.problem || refused || undefined, actual: opened.seconds && +opened.seconds.toFixed(1) });
    if (opened.problem) throw new Error('ứng dụng không mở khi không có mạng');
    const out = refused ? null : await t.request(`http://${OUTSIDE}/connecttest.txt`);
    book.add('network.block', refused ? 'BLOCKED' : out ? 'FAIL' : 'PASS', { reason: refused || (out ? 'yêu cầu thử vẫn ra được' : undefined) });
    for (const kind of KINDS) {
      const id = `network.offline.${kind}`, file = path.join(o.out, 'khong-mang', `Tài liệu mới.${kind}`);
      fs.mkdirSync(path.dirname(file), { recursive: true });
      if (refused || out) { book.add(id, 'BLOCKED', { reason: 'chưa chặn được mạng' }); continue; }
      try {
        await t.create({ kind, method: 'telex', file, keys: { sentences: keys }, picture: path.join(o.out, `khong-mang-${kind}.png`) });
        const got = answer(t.python('typing_kit.py', 'check', '--json', ...(kind === 'xlsx' ? ['--at', 'A1'] : []), file), 'typing_kit.py'), r = got.value?.[0];
        if (!r) { book.add(id, 'BLOCKED', { reason: got.problem }); continue; }
        const { id: page, state } = await t.open(file);
        const bad = [r.right !== r.total && `đọc lại ${r.right}/${r.total} câu`, ...r.problems, !state?.loaded && 'không mở lại được'].filter(Boolean).join('; ');
        if (state?.loaded) await t.closeById(page);
        book.add(id, bad ? 'FAIL' : 'PASS', { reason: bad || undefined, actual: `${r.right}/${r.total} câu` });
      } catch (e) { book.add(id, 'FAIL', { reason: e.message, artifacts: [`khong-mang-${kind}.png`] }); }
    }
    await close();
    // Chromium chỉ dò thiết bị trong mạng nội bộ khi tường lửa đã có quy tắc cho ứng dụng, nên phải xem riêng lúc này
    phases.push({ name: 'blocked', from, to: t.now(), allow: [] });
  } catch (e) { error = e; }
  finally {
    if (open) await close().catch(() => {});
    if (blocked) t.block('-Off');
    // 4. Đọc sự kiện của Windows, chấm từng giai đoạn
    try {
      let found = null, why = 'chưa ghi được sự kiện nào';
      if (tracing) {
        why = t.trace('-Stop');
        if (!why) {
          fs.writeFileSync(path.join(o.out, 'giai-doan.json'), JSON.stringify(phases));
          const r = answer(t.python('net_check.py', path.join(o.out, 'mang-windows.json'), path.join(o.out, 'giai-doan.json')), 'net_check.py');
          found = r.value; why = r.problem;
        }
      }
      const of = key => found?.phases.find(p => p.name === key), c = of('control');
      const heard = !!c && c.controls.some(x => x.startsWith('tcp')) && c.controls.some(x => x.startsWith('dns'));
      // Chromium hỏi tên máy qua dịch vụ của Windows, hoặc tự gửi gói tới máy chủ DNS (cổng 53). Cả hai đều phải thấy được
      const sent = c ? Object.entries(c.sent) : [], raw = sent.filter(([k]) => /:53$/.test(k)), data = sent.filter(([k]) => !/:53$/.test(k));
      const named = !!c && (Object.keys(c.names).includes(OUTSIDE) || raw.length > 0), seen = heard && data.length > 0 && named;
      const last = of('blocked'), lan = last ? Object.keys(last.sent).filter(k => / udp (224\.|239\.|ff\d\d:)/i.test(k)) : [];
      const add = (id, status, detail) => { if (!book.has(id)) book.add(id, status, detail); };
      add('network.trace', heard ? 'PASS' : 'BLOCKED', { reason: heard ? undefined : why || `chỉ thấy: ${c?.controls.join(', ') || 'không gì cả'}`, actual: found && { events: found.events, processes: found.processes } });
      add('network.outside', seen ? 'PASS' : 'BLOCKED', { reason: seen ? undefined : why || `${online === false ? 'máy thử không có mạng' : 'không thấy yêu cầu đã cố ý gửi ra ngoài'}. Dữ liệu: ${data.map(([k]) => k).join(', ') || 'không'}. Hỏi tên: ${named ? 'có' : 'không'}`, actual: sent.slice(0, 4).map(([k, v]) => `${k}: ${v} byte`) });
      add('network.lan', !heard || !last ? 'BLOCKED' : lan.length ? 'FAIL' : 'PASS', { reason: !heard || !last ? why || 'chưa đo được lúc đang chặn' : lan.length ? lan.join('; ') : undefined });
      for (const key of ['new.start', 'new.tour', 'new.work', 'new.idle', 'old.start']) {
        const p = of(key), id = `network.${key}`;
        if (!heard || !p) { add(id, 'BLOCKED', { reason: why || (heard ? 'giai đoạn này chưa chạy' : 'nguồn đo không thấy yêu cầu đối chứng') }); continue; }
        const leak = [...Object.entries(p.sent).map(([k, v]) => `gửi ${v} byte, ${k}`), ...Object.keys(p.connected).map(k => `nối ${k}`), ...Object.keys(p.names).map(k => `hỏi tên ${k}`)];
        const actual = { seconds: p.seconds, wpad: p.wpad, local: p.local };
        if (leak.length) add(id, 'FAIL', { reason: leak.slice(0, 4).join('; '), actual });
        else if (undone[key]) add(id, 'BLOCKED', { reason: `chưa làm đủ việc: ${undone[key].join('; ')}`, actual });
        else add(id, 'PASS', { text: `${plan[id].title} (${p.seconds} giây, dò proxy của Windows ${p.wpad} lần)`, actual });
      }
      const bad = closed.find(r => !r.closed);
      if (closed.length) add('network.close', bad ? 'FAIL' : 'PASS', { reason: bad ? `còn ${bad.left} tiến trình` : undefined });
    } catch (e) { error ??= e; }
    if (saved) { const back = t.profile('-Restore', true); if (back) error ??= new Error(back); }
  }
  return book.finish(judge, error);
}
