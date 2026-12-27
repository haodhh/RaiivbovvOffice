// SPDX-License-Identifier: AGPL-3.0-only
// Lưu khi có sự cố: mỗi lượt gõ thêm một dấu riêng, gây sự cố, bấm lưu, rồi hỏi hai điều. Trên đĩa có gì: trọn bản cũ, hay
// bản mới có đủ mọi dấu đã gõ? Ứng dụng nói gì? Chỉ hai cặp được coi là đúng: bản cũ và "chưa lưu", bản mới và "đã lưu".
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { answer } from './app_suite.mjs';
import { Book } from './book.mjs';

const KINDS = ['docx', 'xlsx', 'pptx', 'pdf'];
// Chữ thêm vào để bản mới lớn hơn bản cũ. Vừa phải thôi: ô bảng tính và khung chữ dàn lại sau từng chữ, chèn một lèo 6.000 chữ mất 30 giây
const MORE = { docx: 20000, xlsx: 600, pptx: 300, pdf: 1000 };
export const filling = kind => ' ' + crypto.randomBytes(MORE[kind]).toString('base64').replace(/[^A-Za-z0-9]/g, 'x').slice(0, MORE[kind]).replace(/.{8}/g, '$& ').trim();
const hash = file => { try { return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex'); } catch { return ''; } };

// Lỗi của một lượt, chuỗi rỗng khi đúng. disk: old, new, broken, missing; said: saved, unsaved; must: kết cục bắt buộc
export function wrong({ disk, said, alert, must = '' }) {
  if (disk === 'missing') return `tệp biến mất, ứng dụng báo ${said === 'saved' ? 'đã lưu' : 'chưa lưu'}`;
  if (disk === 'broken') return `tệp hỏng hoặc thiếu chữ đã gõ, ứng dụng báo ${said === 'saved' ? 'đã lưu' : 'chưa lưu'}`;
  if (disk === 'old' && said === 'saved') return 'ứng dụng báo đã lưu nhưng tệp vẫn là bản cũ';
  if (disk === 'new' && said === 'unsaved') return 'đã ghi bản mới nhưng ứng dụng báo chưa lưu';
  if (disk === 'old' && !alert) return 'lưu hỏng mà không có thông báo nào';
  if (must && disk !== must) return `phải còn ${must === 'new' ? 'lưu được' : 'bản cũ'}`;
  return '';
}

export async function runSave(o, t) {
  const { value: plan, problem } = answer(t.python('report.py', 'plan', 'save', o.profile), 'report.py');
  if (!plan) { t.say(problem); return 2; }
  const book = new Book(o.out, { suite: 'save', profile: o.profile, plan, say: t.say }), judge = out => t.python('report.py', 'judge', out);
  const times = t.catalog.save_rounds;
  let running = false, error = null, closed = { closed: true, left: 0 }, count = 0;
  const start = async () => { await t.start(); running = true; };
  const close = async () => { closed = await t.close(); running = false; };
  const has = (file, marks) => answer(t.python('doc_has.py', file, ...marks), 'doc_has.py').value || { readable: false, missing: marks };
  const look = (file, before, marks) => {
    const now = hash(file);
    if (!now) return 'missing';
    if (now === before) return 'old';
    const r = has(file, marks);
    return r.readable && !r.missing.length ? 'new' : 'broken';
  };
  const mark = () => `q${String(++count).padStart(3, '0')}w`;

  // Một tài liệu, nhiều lượt. arm gây sự cố, calm dọn nó đi; ready chuẩn bị trước mỗi lượt
  async function rounds(fault, kind, { folder, arm, calm = async () => {}, ready = async () => {}, must, big = false }) {
    const id = `save.${fault}.${kind}`, file = path.join(folder, t.catalog.samples[kind]), marks = [], bad = [];
    let good = 0, idle = 0, doc;
    try {
      fs.mkdirSync(folder, { recursive: true });
      fs.copyFileSync(path.join(o.samples, t.catalog.samples[kind]), file);
      doc = await t.edit(file, kind);
      for (let n = 1; n <= times; n++) {
        await ready(file, n);
        const m = mark(), before = hash(file);
        marks.push(m);
        await doc.type(m + (big ? filling(kind) : ''));
        await arm(file, n);
        await doc.save();
        const s = await doc.settled();
        const hit = await calm(file, n);
        const disk = look(file, before, marks);
        // Bộ chuyển chạy xong trước khi kịp tắt thì lượt này chưa có sự cố nào, làm lại
        if (hit === 0 && disk === 'new' && s.said === 'saved' && idle++ < 10) { n--; continue; }
        const why = wrong({ disk, ...s, must });
        if (why) { bad.push(`lượt ${n}: ${why}`); await doc.shot(path.join(o.out, `${fault}-${kind}-${n}.png`)); } else good++;
        await doc.dismiss();
        if (['missing', 'broken'].includes(disk)) break;
      }
      // Sự cố qua rồi thì phải lưu được, và không mất chữ nào đã gõ trong lúc hỏng
      if (!bad.length) {
        const m = mark(), before = hash(file);
        marks.push(m);
        await doc.type(m);
        await doc.save();
        const s = await doc.settled(), why = wrong({ disk: look(file, before, marks), ...s, must: 'new' });
        if (why) { bad.push(`sau sự cố: ${why}`); good = Math.min(good, times - 1); }
      }
    } catch (e) { bad.push(e.message); }
    finally { await doc?.close().catch(e => bad.push(`không đóng được: ${e.message}`)); }
    book.add(id, bad.length ? 'FAIL' : 'PASS', { text: `${plan[id].title.split(':')[0]}: đúng ${good}/${times}`, expected: times, actual: bad.length ? Math.min(good, times) : good, reason: bad.slice(0, 3).join('; ') || undefined });
  }

  try {
    if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
    const known = answer(t.python('manifest.py', o.out, '--app', o.app, '--samples', o.samples, ...(o.pack ? ['--package', o.pack] : []), '--command', JSON.stringify(o.command)), 'manifest.py').value || { status: 'BLOCKED', reason: 'manifest.py lỗi' };
    book.add('save.source', known.status !== 'PASS' && plan['save.source'].need !== 'must' ? 'SKIP' : known.status, { reason: known.reason, actual: known.commit });
    await t.faults();
    await start();
    for (const kind of KINDS) await rounds('write', kind, { folder: path.join(o.out, 'ghi'), must: 'old', arm: (f, n) => t.fault({ do: 'hold', file: f, lock: n % 2 ? 'all' : 'read' }), calm: () => t.fault({ do: 'free' }).then(() => 1) });
    for (const kind of KINDS) await rounds('converter', kind, { folder: path.join(o.out, 'chuyen'), arm: () => t.fault({ do: 'converter', ms: 8000 }), calm: () => t.fault({ do: 'wait' }).then(r => r.killed) });
    for (const kind of KINDS) {
      const folder = path.join(o.out, `cam-${kind}`);
      await rounds('folder', kind, { folder, must: 'new', arm: async (f, n) => { if (n === 1) t.deny(folder, true); } });
      t.deny(folder, false);
    }

    // Lưu hỏng đúng lúc người dùng chọn Lưu ở hộp hỏi trước khi đóng
    try {
      const file = path.join(o.out, 'dong.docx');
      fs.copyFileSync(path.join(o.samples, t.catalog.samples.docx), file);
      const doc = await t.edit(file, 'docx'), before = hash(file), m = mark();
      await doc.type(m);
      await t.fault({ do: 'converter', ms: 15000 });
      await doc.closeAndSave();
      const { killed } = await t.fault({ do: 'wait' }), s = await doc.settled();
      const why = !killed ? 'không gây được sự cố' : !s.open ? 'tài liệu đã đóng dù chưa lưu được' : wrong({ disk: look(file, before, [m]), ...s, must: 'old' });
      book.add('save.closing', why ? 'FAIL' : 'PASS', { reason: why || undefined });
      if (s.open) { await doc.dismiss(); await doc.save(); await doc.settled(); await doc.close(); }
    } catch (e) { if (!book.has('save.closing')) book.add('save.closing', 'FAIL', { reason: e.message }); }

    // Ổ đĩa thử: cần quyền quản trị
    const image = path.join(o.out, 'o-thu.vhd'), volume = path.join(o.out, 'o-thu'), filler = path.join(volume, 'day.bin');
    const refused = await t.fault({ do: 'disk', image, mount: volume, mb: 24 }).then(() => '', e => e.message);
    const fill = () => { for (const size of [1 << 20, 1 << 16, 4096]) try { for (;;) fs.appendFileSync(filler, Buffer.alloc(size)); } catch (e) { if (e.code !== 'ENOSPC') throw e; } };
    const empty = () => fs.rmSync(filler, { force: true });
    const back = async file => { for (let i = 0; !fs.existsSync(path.dirname(file)) || !fs.readdirSync(volume).length; i++) { if (i > 50) throw new Error('ổ không trở lại'); await t.sleep(200); } };
    for (const kind of KINDS) {
      if (refused) { for (const f of ['full', 'gone']) { const id = `save.${f}.${kind}`; book.add(id, plan[id].need === 'must' ? 'BLOCKED' : 'SKIP', { reason: `không tạo được ổ đĩa thử: ${refused}` }); } continue; }
      await rounds('full', kind, { folder: volume, must: 'old', big: true, arm: async () => fill(), calm: async () => { empty(); return 1; } });
      // Lượt lẻ rút trước khi lưu, lượt chẵn rút trong lúc đang lưu
      let pulled;
      await rounds('gone', kind, { folder: volume, arm: async (f, n) => { pulled = t.fault({ do: 'detach', image }); if (n % 2) await pulled; }, calm: async f => { await pulled; await t.fault({ do: 'attach', image }); await back(f); } });
    }

    // Rút USB, sửa ở máy khác, cắm lại rồi bấm lưu: bản của người kia không được mất, và người dùng phải biết
    if (refused) book.add('save.changed', plan['save.changed'].need === 'must' ? 'BLOCKED' : 'SKIP', { reason: `không tạo được ổ đĩa thử: ${refused}` });
    else try {
      const source = path.join(o.samples, t.catalog.samples.docx), file = path.join(volume, 'dùng chung.docx');
      fs.copyFileSync(source, file);
      const doc = await t.edit(file, 'docx'), mine = [mark(), mark()];
      await doc.type(mine[0]);
      await doc.save();
      const first = await doc.settled(), saved = look(file, '', [mine[0]]);
      await t.fault({ do: 'detach', image });
      await t.fault({ do: 'attach', image });
      await back(file);
      fs.copyFileSync(source, file);
      const theirs = hash(file);
      await doc.type(mine[1]);
      await doc.save();
      const aside = await doc.aside(), s = await doc.settled(), kept = hash(file) === theirs, name = aside?.offered || '';
      await doc.shot(path.join(o.out, 'dung-chung.png'));
      const why = first.said !== 'saved' || saved !== 'new' ? 'lần lưu đầu đã hỏng' : !aside ? kept ? 'không báo gì, cũng không lưu' : 'ghi đè lên bản của người khác mà không báo' : !kept ? 'có báo nhưng vẫn ghi đè'
        : !name || name === path.basename(file) ? `không đề nghị tên khác: "${name}"` : look(path.join(volume, name), '', mine) !== 'new' ? 'bản lưu riêng thiếu chữ đã gõ' : s.said !== 'saved' ? 'đã lưu bản riêng mà còn báo chưa lưu' : '';
      book.add('save.changed', why ? 'FAIL' : 'PASS', { reason: why || undefined, actual: name || undefined });
      await doc.close();
    } catch (e) { if (!book.has('save.changed')) book.add('save.changed', 'FAIL', { reason: e.message }); }
    await close();
    if (!refused) await t.fault({ do: 'detach', image }).catch(() => {});

    // Tắt ngang như mất điện, mỗi lượt ở một thời điểm khác
    for (const kind of KINDS) {
      const id = `save.crash.${kind}`, bad = [], when = [], folder = path.join(o.out, 'tat-ngang');
      let good = 0, fresh = 0;
      fs.mkdirSync(folder, { recursive: true });
      for (let n = 1; n <= times; n++) {
        const file = path.join(folder, `${n}-${t.catalog.samples[kind]}`), m = mark(), ms = Math.round((n - 1) * 450 / times);
        fs.copyFileSync(path.join(o.samples, t.catalog.samples[kind]), file);
        try {
          await start();
          const doc = await t.edit(file, kind), before = hash(file);
          await doc.type(m);
          await t.fault({ do: 'crash', ms });
          await doc.save().catch(() => {});
          await t.fault({ do: 'wait' });
          running = false;
          await t.gone();
          const disk = look(file, before, [m]);
          if (disk === 'old' || disk === 'new') { good++; fresh += disk === 'new'; } else bad.push(`tắt sau ${ms} ms: ${disk === 'missing' ? 'tệp biến mất' : 'tệp hỏng'}`);
        } catch (e) { bad.push(`lượt ${n}: ${e.message}`); if (running) await close(); }
      }
      when.push(`${fresh} lượt kịp có bản mới`);
      book.add(id, bad.length ? 'FAIL' : 'PASS', { text: `${plan[id].title.split(':')[0]}: ${good}/${times}, ${when[0]}`, expected: times, actual: bad.length ? Math.min(good, times) : good, reason: bad.slice(0, 3).join('; ') || undefined });
    }
    book.add('save.close', closed.closed ? 'PASS' : 'FAIL', { reason: closed.closed ? undefined : `còn ${closed.left} tiến trình` });
  } catch (e) { error = e; }
  finally { if (running) await close().catch(() => {}); t.endFaults(); }
  return book.finish(judge, error);
}
