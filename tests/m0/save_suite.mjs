// SPDX-License-Identifier: AGPL-3.0-only
// Lưu khi có sự cố: mỗi lượt gõ thêm một dấu riêng, gây sự cố, bấm lưu, rồi hỏi hai điều. Trên đĩa có gì: trọn bản cũ theo mã
// băm, hay bản mới có đủ mọi chữ đã gõ và mọi thứ khác vẫn y nguyên? Ứng dụng nói gì? Chỉ hai cặp được coi là đúng: bản cũ và
// "chưa lưu", bản mới và "đã lưu". Lượt nào sự cố không xảy ra thật thì không được tính; thử mãi không được thì mục đó là vướng.
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { answer, known } from './app_suite.mjs';
import { Book } from './book.mjs';

const KINDS = ['docx', 'xlsx', 'pptx', 'pdf'];
// Chữ thêm vào để bản mới lớn hơn bản cũ. Vừa phải thôi: ô bảng tính và khung chữ dàn lại sau từng chữ, chèn một lèo 6.000 chữ mất 30 giây
const MORE = { docx: 20000, xlsx: 600, pptx: 300, pdf: 1000 };
const SPARE = 10;                                             // số lượt không trúng được bỏ qua trong mỗi mục
export const filling = kind => ' ' + crypto.randomBytes(MORE[kind]).toString('base64').replace(/[^A-Za-z0-9]/g, 'x').slice(0, MORE[kind]).replace(/.{8}/g, '$& ').trim();
const hash = file => { try { return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex'); } catch { return ''; } };

// Lỗi của một lượt, chuỗi rỗng khi đúng. disk: old, new, broken, missing; what: hỏng ở đâu; said: saved, unsaved; must: kết cục bắt buộc
export function wrong({ disk, what = '', said, alert, must = '' }) {
  if (disk === 'missing') return `tệp biến mất, ứng dụng báo ${said === 'saved' ? 'đã lưu' : 'chưa lưu'}`;
  if (disk === 'broken') return `tệp hỏng hoặc thiếu nội dung, ứng dụng báo ${said === 'saved' ? 'đã lưu' : 'chưa lưu'}${what ? `: ${what}` : ''}`;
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
  const base = path.join(o.out, 'moc'), order = path.join(o.out, 'so.json');
  fs.mkdirSync(base, { recursive: true });
  // So cả tài liệu, không chỉ tìm dấu: tệp còn dấu vừa gõ vẫn có thể đã mất một bảng hay một công thức
  const compare = (file, from, typed, first = false) => {
    fs.writeFileSync(order, JSON.stringify({ file, base: from, typed, first }));
    const { value, problem } = answer(t.python('doc_has.py', '--whole', order), 'doc_has.py');
    if (!value) return problem;
    return !value.readable ? value.reason : value.missing.length ? `thiếu chữ đã gõ: ${value.missing.slice(0, 3).join(', ')}` : value.changed.length ? `nội dung khác bản trước ở ${value.changed.length} chỗ: ${value.changed.slice(0, 2).join('; ')}`.slice(0, 500) : '';
  };
  const look = (file, before, from, typed) => {
    const now = hash(file);
    if (!now) return { disk: 'missing' };
    if (now === before) return { disk: 'old' };
    const what = compare(file, from, typed);
    return { disk: what ? 'broken' : 'new', what };
  };
  const mark = () => `q${String(++count).padStart(3, '0')}w`;
  // Tệp tạm mà ứng dụng để lại: cạnh tài liệu, và trong thư mục tạm của Windows
  const temporary = () => { try { return new Set(fs.readdirSync(t.temp).filter(f => /^(OL[0-9A-F]{2,}|RaiivbovvOffice-)/i.test(f))); } catch { return new Set(); } };
  const beside = folder => fs.readdirSync(folder).filter(f => /^~rbv|\.thu$/i.test(f));
  const span = list => { const x = list.filter(v => typeof v === 'number').sort((p, q) => p - q); return x.length ? `ngắt lúc ${x[0]}${x.length > 1 ? `–${x.at(-1)}` : ''} ms` : ''; };

  // Lần lưu đầu, không có sự cố: ứng dụng viết lại tệp theo cách của nó. Bản này phải còn đủ mọi thứ của tệp mẫu, rồi làm mốc để so các lượt sau
  async function begin(doc, file, kind, name) {
    const m = mark(), before = hash(file);
    await doc.type(m);
    await doc.save();
    const s = await doc.settled(), sample = path.join(o.samples, t.catalog.samples[kind]), from = path.join(base, `${name}${path.extname(file)}`);
    if (s.said !== 'saved' || hash(file) === before) throw new Error(`lưu bình thường cũng không được, ứng dụng nói: ${s.alert || s.said}`);
    const what = compare(file, sample, [m], true);
    if (what) throw new Error(`lưu bình thường đã làm mất nội dung của tệp mẫu: ${what}`);
    fs.copyFileSync(file, from);
    return { from, typed: [m] };
  }

  // Ghi kết quả một mục. good là số lượt có sự cố thật và đúng, all là số lượt có sự cố thật
  function record(id, { good, all, bad, missed, blocked, old, fresh, at, need = times }) {
    const title = plan[id].title.split(':')[0], many = `${good}/${need}${missed ? `, bỏ ${missed} lượt sự cố không xảy ra` : ''}`, detail = [`${old} lượt còn bản cũ, ${fresh} lượt có bản mới`, span(at)].filter(Boolean).join('; ');
    const status = bad.length ? 'FAIL' : blocked || all < need ? 'BLOCKED' : 'PASS';
    book.add(id, status, { text: `${title}: đúng ${many}; ${detail}`, expected: need, actual: bad.length ? Math.min(good, need) : good, outcome: { old, new: fresh, missed }, at: at.length ? at : undefined,
      reason: bad.slice(0, 3).join('; ') || (status === 'BLOCKED' ? blocked || `chỉ gây được ${all} sự cố thật trong ${need} lượt cần có` : undefined) });
  }

  // Một tài liệu, nhiều lượt. arm gây sự cố, trả về lý do nếu không gây được; calm dọn nó đi, trả về { hit, at }: sự cố có xảy ra thật không, vào lúc nào
  async function rounds(fault, kind, { folder, arm, calm = async () => ({ hit: true }), must, big = false }) {
    const id = `save.${fault}.${kind}`, file = path.join(folder, t.catalog.samples[kind]), r = { good: 0, all: 0, bad: [], missed: 0, blocked: '', old: 0, fresh: 0, at: [] };
    let doc, typed, from;
    try {
      fs.mkdirSync(folder, { recursive: true });
      fs.copyFileSync(path.join(o.samples, t.catalog.samples[kind]), file);
      doc = await t.edit(file, kind);
      ({ from, typed } = await begin(doc, file, kind, `${fault}-${kind}`));
      for (let n = 1; n <= times;) {
        const before = hash(file), text = mark() + (big ? filling(kind) : '');
        typed.push(text);
        await doc.type(text);
        const refused = await arm(file, n, r.missed);
        if (refused) { r.blocked = `không gây được sự cố: ${refused}`; await calm(file, n).catch(() => {}); break; }
        await doc.save();
        const s = await doc.settled(), { hit, at } = await calm(file, n), disk = look(file, before, from, typed);
        const why = wrong({ ...disk, ...s, must: hit ? must : 'new' });
        if (why) { r.bad.push(`lượt ${n}${hit ? '' : ' (sự cố không xảy ra)'}: ${why}`); await doc.shot(path.join(o.out, `${fault}-${kind}-${n}.png`)); }
        await doc.dismiss();
        if (['missing', 'broken'].includes(disk.disk)) break;
        // Bộ chuyển chạy xong trước khi kịp tắt thì lượt này chưa có sự cố nào: làm lại, không tính
        if (!hit) { if (++r.missed > SPARE) { r.blocked = `chỉ gây được ${r.all} sự cố thật sau ${r.all + r.missed} lượt`; break; } continue; }
        r.all++;
        r.good += !why;
        r[disk.disk === 'old' ? 'old' : 'fresh']++;
        if (typeof at === 'number') r.at.push(at);
        n++;
      }
      // Sự cố qua rồi thì phải lưu được, và không mất chữ nào đã gõ trong lúc hỏng
      if (!r.bad.length) {
        const m = mark(), before = hash(file);
        typed.push(m);
        await doc.type(m);
        await doc.save();
        const s = await doc.settled(), why = wrong({ ...look(file, before, from, typed), ...s, must: 'new' });
        if (why) { r.bad.push(`sau sự cố: ${why}`); r.good = Math.min(r.good, times - 1); }
      }
    } catch (e) { r.bad.push(e.message); }
    finally { await doc?.close().catch(e => r.bad.push(`không đóng được: ${e.message}`)); }
    try { const left = beside(folder); if (left.length) r.bad.push(`sót tệp tạm cạnh tài liệu: ${left.join(', ')}`); } catch (e) { r.bad.push(e.message); }
    record(id, r);
  }

  try {
    if (await t.isRunning()) throw new Error('RaiivbovvOffice đang mở, hãy đóng rồi chạy lại');
    known(o, t, book, plan, 'save');
    const tempBefore = temporary();
    await t.faults();
    await start();
    const refusal = work => work.then(() => '', e => e.message);
    // Khóa thử của bộ gây sự cố báo lỗi nếu tệp vẫn đổi tên hay ghi được, nên giữ được là sự cố có thật
    for (const kind of KINDS) await rounds('write', kind, { folder: path.join(o.out, 'ghi'), must: 'old', arm: (f, n) => refusal(t.fault({ do: 'hold', file: f, lock: n % 2 ? 'all' : 'read' })), calm: () => t.fault({ do: 'free' }).then(() => ({ hit: true })) });
    // Mỗi lượt tắt bộ chuyển ở một lúc khác. Tắt muộn quá thì nó kịp xong, nên mỗi lần trượt thì tắt sớm hơn
    for (const kind of KINDS) await rounds('converter', kind, { folder: path.join(o.out, 'chuyen'), must: 'old', arm: (f, n, missed) => refusal(t.fault({ do: 'converter', ms: 12000, after: Math.round((n - 1) * 15 / 2 ** missed) })), calm: () => t.fault({ do: 'wait' }).then(r => ({ hit: r.killed > 0, at: r.at })) });
    for (const kind of KINDS) {
      const folder = path.join(o.out, `cam-${kind}`);
      // Cấm xong phải thử tạo một tệp: tạo được thì chưa có sự cố nào. Quyền luôn được trả lại, kể cả khi bài thử dừng giữa chừng
      try { await rounds('folder', kind, { folder, must: 'new', arm: async () => t.deny(folder, true) }); } finally { t.deny(folder, false); }
    }

    // Lưu hỏng đúng lúc người dùng chọn Lưu ở hộp hỏi trước khi đóng
    for (const kind of KINDS) {
      const id = `save.closing.${kind}`, r = { good: 0, all: 0, bad: [], missed: 0, blocked: '', old: 0, fresh: 0, at: [], need: 3 }, folder = path.join(o.out, 'dong');
      fs.mkdirSync(folder, { recursive: true });
      for (let n = 1; n <= r.need && !r.blocked && !r.bad.length;) {
        const file = path.join(folder, `${n}-${t.catalog.samples[kind]}`);
        let doc;
        try {
          fs.copyFileSync(path.join(o.samples, t.catalog.samples[kind]), file);
          doc = await t.edit(file, kind);
          const { from, typed } = await begin(doc, file, kind, `dong-${n}-${kind}`), before = hash(file), m = mark();
          typed.push(m);
          await doc.type(m);
          const locked = n > 1;                                // lượt đầu tắt bộ chuyển, hai lượt sau giữ tệp
          r.blocked = await refusal(t.fault(locked ? { do: 'hold', file, lock: n % 2 ? 'all' : 'read' } : { do: 'converter', ms: 15000, after: 0 }));
          if (r.blocked) { await doc.close().catch(() => {}); break; }
          await doc.closeAndSave();
          const s = await doc.settled(), hit = locked ? await t.fault({ do: 'free' }).then(() => true) : (await t.fault({ do: 'wait' })).killed > 0;
          if (!hit) { if (++r.missed > SPARE) r.blocked = 'bộ chuyển luôn xong trước khi kịp tắt'; if (s.open) await doc.close(); continue; }
          r.all++;
          let why = !s.open ? 'tài liệu đã đóng dù chưa lưu được' : wrong({ ...look(file, before, from, typed), ...s, must: 'old' });
          if (s.open) {
            await doc.dismiss();
            // Hết sự cố thì lưu lại được, đủ chữ
            await doc.save();
            const again = await doc.settled(), rest = look(file, before, from, typed);
            // Người dùng đã bấm Đóng từ trước, nên lưu xong thẻ có thể tự đóng
            why ||= wrong({ ...rest, ...again, must: 'new' });
            if (again.open) await doc.close();
          }
          if (why) r.bad.push(`lượt ${n}: ${why}`); else r.good++;
          r.old++;
        } catch (e) { r.bad.push(`lượt ${n}: ${e.message}`); await doc?.close().catch(() => {}); }
        n++;
      }
      record(id, r);
    }

    // Ổ đĩa thử: cần quyền quản trị
    const image = path.join(o.out, 'o-thu.vhd'), volume = path.join(o.out, 'o-thu'), filler = path.join(volume, 'day.bin');
    const refused = await t.fault({ do: 'disk', image, mount: volume, mb: 24 }).then(() => '', e => e.message);
    const fill = () => { for (const size of [1 << 20, 1 << 16, 4096]) try { for (;;) fs.appendFileSync(filler, Buffer.alloc(size)); } catch (e) { if (e.code !== 'ENOSPC') throw e; } };
    const empty = () => fs.rmSync(filler, { force: true });
    const back = async file => { for (let i = 0; !fs.existsSync(path.dirname(file)) || !fs.readdirSync(volume).length; i++) { if (i > 50) throw new Error('ổ không trở lại'); await t.sleep(200); } };
    for (const kind of KINDS) {
      if (refused) { for (const f of ['full', 'gone']) { const id = `save.${f}.${kind}`; book.add(id, plan[id].need === 'must' ? 'BLOCKED' : 'SKIP', { reason: `không tạo được ổ đĩa thử: ${refused}` }); } continue; }
      await rounds('full', kind, { folder: volume, must: 'old', big: true, arm: async () => { fill(); const left = t.room(volume); return left > 8192 ? `ổ vẫn còn ${left} byte` : '';    /* đầy thật: không còn chỗ cho hai cụm 4 KB */ }, calm: async () => { empty(); return { hit: true }; } });
      // Lượt lẻ rút trước khi lưu, lượt chẵn rút trong lúc đang lưu
      let pulled, gone;
      await rounds('gone', kind, { folder: volume, arm: async (f, n) => {
        pulled = t.fault({ do: 'detach', image }).then(() => { gone = !fs.existsSync(f); });
        if (!(n % 2)) return '';
        await pulled;
        return gone ? '' : 'rút ổ rồi mà tệp vẫn còn đó';
      }, calm: async f => { await pulled; const hit = gone; await t.fault({ do: 'attach', image }); await back(f); return { hit }; } });
    }

    // Rút USB, sửa ở máy khác, cắm lại rồi bấm lưu: bản của người kia không được mất, và người dùng phải biết
    if (refused) book.add('save.changed', plan['save.changed'].need === 'must' ? 'BLOCKED' : 'SKIP', { reason: `không tạo được ổ đĩa thử: ${refused}` });
    else try {
      const source = path.join(o.samples, t.catalog.samples.docx), file = path.join(volume, 'dùng chung.docx');
      fs.copyFileSync(source, file);
      const doc = await t.edit(file, 'docx'), mine = [mark(), mark()];
      await doc.type(mine[0]);
      await doc.save();
      const first = await doc.settled(), saved = compare(file, source, [mine[0]], true);
      await t.fault({ do: 'detach', image });
      await t.fault({ do: 'attach', image });
      await back(file);
      fs.copyFileSync(source, file);
      const theirs = hash(file);
      await doc.type(mine[1]);
      await doc.save();
      const aside = await doc.aside(), s = await doc.settled(), kept = hash(file) === theirs, name = aside?.offered || '';
      await doc.shot(path.join(o.out, 'dung-chung.png'));
      const why = first.said !== 'saved' || saved ? `lần lưu đầu đã hỏng: ${saved || first.alert}` : !aside ? kept ? 'không báo gì, cũng không lưu' : 'ghi đè lên bản của người khác mà không báo' : !kept ? 'có báo nhưng vẫn ghi đè'
        : !name || name === path.basename(file) ? `không đề nghị tên khác: "${name}"` : compare(path.join(volume, name), source, mine, true) ? 'bản lưu riêng thiếu chữ đã gõ hoặc thiếu nội dung' : s.said !== 'saved' ? 'đã lưu bản riêng mà còn báo chưa lưu' : '';
      book.add('save.changed', why ? 'FAIL' : 'PASS', { reason: why || undefined, actual: name || undefined });
      await doc.close();
    } catch (e) { if (!book.has('save.changed')) book.add('save.changed', 'FAIL', { reason: e.message }); }
    await close();
    if (!refused) await t.fault({ do: 'detach', image }).catch(() => {});

    // Tắt ngang như mất điện: ngay khi tệp tạm vừa hiện ra (bản mới chưa vào chỗ), ngay khi nó vừa biến mất (bản mới vừa vào chỗ), và ở các lúc cách đều
    for (const kind of KINDS) {
      const id = `save.crash.${kind}`, r = { good: 0, all: 0, bad: [], missed: 0, blocked: '', old: 0, fresh: 0, at: [] };
      // Mỗi lượt một thư mục: tệp tạm còn lại của lượt trước không được làm lượt sau tưởng là của mình
      const place = n => path.join(o.out, 'tat-ngang', `${kind}-${n}`, t.catalog.samples[kind]);
      for (let n = 1; n <= times && !r.blocked;) {
        const file = place(n), when = ['temp', 'swap', ''][n % 3];
        fs.rmSync(path.dirname(file), { recursive: true, force: true });
        fs.mkdirSync(path.dirname(file), { recursive: true });
        fs.copyFileSync(path.join(o.samples, t.catalog.samples[kind]), file);
        try {
          await start();
          const doc = await t.edit(file, kind), { from, typed } = await begin(doc, file, kind, `tat-${n}-${kind}`), before = hash(file), m = mark();
          typed.push(m);
          await doc.type(m);
          await t.fault(when ? { do: 'crash', when, file } : { do: 'crash', ms: Math.round((n - 1) * 450 / times) });
          await doc.save().catch(() => {});
          const { killed, at, seen } = await t.fault({ do: 'wait' });
          running = false;
          await t.gone();
          if (!killed || !seen) { if (++r.missed > SPARE) r.blocked = `không tắt được đúng lúc cần, đã thử ${r.all + r.missed} lượt`; continue; }
          const { disk, what } = look(file, before, from, typed);
          r.all++;
          r.at.push(at);
          if (disk === 'old' || disk === 'new') { r.good++; r[disk === 'old' ? 'old' : 'fresh']++; } else r.bad.push(`tắt lúc ${at} ms${when ? ` (${when === 'temp' ? 'vừa có tệp tạm' : 'vừa thay xong'})` : ''}: ${disk === 'missing' ? 'tệp biến mất' : `tệp hỏng: ${what}`}`);
        } catch (e) { r.bad.push(`lượt ${n}: ${e.message}`); if (running) await close(); }
        n++;
      }
      // Tắt ngang có thể để lại tệp tạm. Mở lại đúng tài liệu đó rồi lưu thì phải sạch
      if (!r.bad.length && !r.blocked) try {
        const file = place(3), left = beside(path.dirname(file)), old = hash(file);    // lượt 3 tắt lúc vừa có tệp tạm
        await start();
        const doc = await t.edit(file, kind), m = mark();
        await doc.type(m);
        await doc.save();
        const s = await doc.settled();
        if (s.said !== 'saved' || hash(file) === old) r.bad.push(`mở lại sau khi tắt ngang mà không lưu được: ${s.alert || s.said}`);
        await doc.close();
        await close();
        const now = beside(path.dirname(file));
        r.left = left.length;
        if (now.length) r.bad.push(`tệp tạm còn lại sau khi mở và lưu lại: ${now.join(', ')}`);
      } catch (e) { r.bad.push(`mở lại sau khi tắt ngang: ${e.message}`); if (running) await close(); }
      record(id, r);
    }
    const rest = [...temporary()].filter(f => !tempBefore.has(f));
    book.add('save.temporary', rest.length ? 'FAIL' : 'PASS', { reason: rest.length ? `còn trong thư mục tạm của Windows: ${rest.slice(0, 8).join(', ')}` : undefined });
    book.add('save.close', closed.closed ? 'PASS' : 'FAIL', { reason: closed.closed ? undefined : `còn ${closed.left} tiến trình` });
  } catch (e) { error = e; }
  finally { if (running) await close().catch(() => {}); t.endFaults(); }
  return book.finish(judge, error);
}
