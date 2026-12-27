// SPDX-License-Identifier: AGPL-3.0-only
// Đo tốc độ và bộ nhớ của ứng dụng thật: mở ứng dụng, mở từng tệp tới khi gõ được, lưu tới khi tệp đứng yên trên đĩa, RAM của cả cây tiến trình, CPU lúc rảnh.
//   node tests/perf/measure.mjs <thư mục cài> <thư mục do big_files.py tạo> <kết quả> [--times 5] [--cycles 0] [--idle 30] [--only docx,xlsx] [--hidden]
// Kết quả: toc-do.json, toc-do.md. Mỗi số có trung vị và p95 (vị trí ceil(0,95 n) khi xếp tăng). Lượt đầu của mỗi tệp được ghi riêng, vì khi đó bộ nhớ đệm của
// Windows chưa có nó. Tệp nào treo hay hỏng thì nằm nguyên trong báo cáo.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { closeFile, positions, realTools, run } from '../m0/app_tools.mjs';
import { Page, targets } from '../m0/cdp.mjs';

const [app, samples, out, ...rest] = process.argv.slice(2), take = (name, or) => { const i = rest.indexOf(name); return i < 0 ? or : rest[i + 1]; };
if (!out) { console.log('cần thư mục cài, thư mục tệp mẫu và thư mục kết quả'); process.exit(2); }
const times = +take('--times', 5), cycles = +take('--cycles', 0), idle = +take('--idle', 30), only = take('--only', 'docx,xlsx,pptx,pdf').split(','), sleep = ms => new Promise(r => setTimeout(r, ms));
fs.mkdirSync(out, { recursive: true });
const t = realTools({ app: path.resolve(app), out: path.resolve(out), hidden: rest.includes('--hidden'), window: take('--window', '1366x768') });
const mid = l => { const s = [...l].sort((a, b) => a - b); return s.length ? s.length % 2 ? s[s.length >> 1] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2 : null; }, p95 = l => [...l].sort((a, b) => a - b)[Math.ceil(0.95 * l.length) - 1] ?? null;
const STATE = `(() => { const e = window.Asc && Asc.editor || window.editor, m = document.querySelector('.asc-loadmask, .loadmask'); return !!e && !!(e.isDocumentLoadComplete ?? e.wbModel) && !(m && m.offsetParent) && !(e.isLongAction && e.isLongAction()); })()`;
// Bộ nhớ riêng và thời gian CPU của mọi tiến trình chạy từ thư mục cài
const processes = () => JSON.parse(run('powershell', ['-NoProfile', '-Command', `$r = $env:RBV_APP; $p = @(Get-Process editors, editors_helper, x2t -ErrorAction SilentlyContinue | Where-Object { "$($_.Path)".Replace('/', '\\').StartsWith($r, 'OrdinalIgnoreCase') }); @{ count = $p.Count; memory = [long]($p | Measure-Object PrivateMemorySize64 -Sum).Sum; working = [long]($p | Measure-Object WorkingSet64 -Sum).Sum; cpu = [double]($p | ForEach-Object { $_.TotalProcessorTime.TotalSeconds } | Measure-Object -Sum).Sum } | ConvertTo-Json -Compress`], { ms: 60000, env: { RBV_APP: path.resolve(app) } }).out);
const mb = v => Math.round(v / 1048576);

async function open(file) {
  const before = new Set((await targets()).map(x => x.id)), start = performance.now();
  await t.desk().run(path.join(app, 'editors.exe'), [file], out);
  let target, page;
  while (!(target = (await targets()).find(x => !before.has(x.id) && x.type === 'page'))) { if (performance.now() - start > 60000) throw new Error('không mở được thẻ mới'); await sleep(15); }
  for (;;) {
    if (performance.now() - start > 300000) throw new Error('không nạp xong trong 5 phút');
    try { page ??= await Page.open(target.id, true); if (await page.eval(STATE, 'main/index')) break; } catch { page?.close(); page = undefined; }
    await sleep(15);
  }
  return { page, seconds: (performance.now() - start) / 1000 };
}

const data = { app: path.resolve(app), version: run('powershell', ['-NoProfile', '-Command', `(Get-Item -LiteralPath '${path.join(app, 'editors.exe')}').VersionInfo.FileVersion`]).out.trim(), machine: { cpu: os.cpus()[0].model.trim(), cores: os.cpus().length, ram_gb: Math.round(os.totalmem() / 2 ** 30), windows: os.release() }, times, started: new Date().toISOString(), start: [], files: [] };
const save = () => fs.writeFileSync(path.join(out, 'toc-do.json'), JSON.stringify(data, null, 1) + '\n');

// Mở và đóng ứng dụng, chưa có tài liệu nào
for (let n = 0; n < times; n++) { const s = await t.start(); data.start.push(+s.seconds.toFixed(3)); if (n === times - 1) data.empty = processes(); await t.close(); }
save();
console.log(`mở ứng dụng: trung vị ${mid(data.start).toFixed(2)} giây, lần đầu ${data.start[0].toFixed(2)}; RAM khi chưa mở tệp ${mb(data.empty.memory)} MB, ${data.empty.count} tiến trình`);

await t.start();
const files = fs.readdirSync(samples).filter(f => only.includes(path.extname(f).slice(1))).sort((a, b) => fs.statSync(path.join(samples, a)).size - fs.statSync(path.join(samples, b)).size);
for (const name of files) {
  const kind = path.extname(name).slice(1), row = { file: name, mb: +(fs.statSync(path.join(samples, name)).size / 1e6).toFixed(2), open: [], type: [], save: [], memory: [], failed: [] };
  const before = processes().memory;
  for (let n = 0; n < times; n++) {
    const file = path.resolve(out, `${n}-${name}`);
    fs.copyFileSync(path.join(samples, name), file);
    let page;
    try {
      const o = await open(file);
      page = o.page;
      row.open.push(+o.seconds.toFixed(3));
      await page.focus();
      await positions[kind](page, { sentences: kind === 'xlsx' ? 'H3' : '' });
      const typed = performance.now();
      await page.send('Input.insertText', { text: 'Đã rà soát' });
      if (kind === 'xlsx') await page.key('Enter', 'Enter', 13);
      await page.eval('1', 'main/index');
      row.type.push(Math.round(performance.now() - typed));
      if (n === 0) row.memory.push(processes().memory - before);
      const s = await page.save(file);
      if (s.saved) row.save.push(s.ms); else row.failed.push(`lượt ${n + 1}: lưu không xong`);
      await closeFile(page);
    } catch (e) { row.failed.push(`lượt ${n + 1}: ${e.message.slice(0, 200)}`); await page?.shot(path.join(out, `${name}-${n}.png`)).catch(() => {}); if (page) await closeFile(page).catch(() => {}); }
    page?.close();
    fs.rmSync(file, { force: true });
  }
  data.files.push(row);
  save();
  console.log(`${name} (${row.mb} MB): mở ${mid(row.open)?.toFixed(2)} giây, p95 ${p95(row.open)?.toFixed(2)}, lần đầu ${row.open[0]?.toFixed(2)}; gõ ${mid(row.type)} ms; lưu ${mid(row.save)} ms, p95 ${p95(row.save)}; thêm ${mb(row.memory[0] || 0)} MB${row.failed.length ? `; HỎNG ${row.failed.join(' | ')}` : ''}`);
}

// Mười thẻ hỗn hợp cùng mở, rồi để yên xem CPU
if (idle) {
  const pages = [], ten = files.filter(f => !f.startsWith('lon')).concat(files.filter(f => !f.startsWith('lon'))).slice(0, 10);
  for (const [i, name] of ten.entries()) { const file = path.resolve(out, `the-${i}-${name}`); fs.copyFileSync(path.join(samples, name), file); pages.push((await open(file)).page); }
  await sleep(20000);                                      // chính tả, ảnh thu nhỏ và chữ trong PDF làm xong trong mười lăm giây đầu
  const a = processes();
  await sleep(idle * 1000);
  const b = processes();
  data.ten = { tabs: ten, memory: b.memory, working: b.working, processes: b.count, cpu_percent: +((b.cpu - a.cpu) / idle * 100).toFixed(2) };
  save();
  console.log(`mười thẻ: ${mb(b.memory)} MB, ${b.count} tiến trình; để yên ${idle} giây dùng ${data.ten.cpu_percent}% của một nhân`);
  for (const p of pages) { await closeFile(p).catch(() => {}); p.close(); }
}
// Mở rồi đóng nhiều lượt: bộ nhớ và số tiến trình không được dâng mãi
if (cycles) {
  data.cycles = [];
  for (let n = 1; n <= cycles; n++) {
    const file = path.resolve(out, `vong-${files[n % 4]}`);
    fs.copyFileSync(path.join(samples, files[n % 4]), file);
    const { page } = await open(file);
    await closeFile(page);
    page.close();
    if (n % 10 === 0 || n === 1) { await sleep(1500); const p = processes(); data.cycles.push([n, p.memory, p.count]); save(); console.log(`sau ${n} lượt mở và đóng: ${mb(p.memory)} MB, ${p.count} tiến trình`); }
  }
}
data.closed = await t.close();
data.finished = new Date().toISOString();
save();
const n2 = v => v === null || v === undefined ? '' : v.toFixed(2).replace('.', ',');
fs.writeFileSync(path.join(out, 'toc-do.md'), `# Tốc độ của RaiivbovvOffice ${data.version}\n\n${data.machine.cpu}, ${data.machine.cores} luồng, ${data.machine.ram_gb} GB RAM. ${times} lượt mỗi tệp.\n\n| Tệp | MB | Mở tới khi gõ được, trung vị (giây) | p95 | Lần đầu | Lưu, trung vị (ms) | p95 | RAM thêm (MB) | Hỏng |\n|---|---|---|---|---|---|---|---|---|\n`
  + data.files.map(r => `| ${r.file} | ${n2(r.mb)} | ${n2(mid(r.open))} | ${n2(p95(r.open))} | ${n2(r.open[0])} | ${mid(r.save) ?? ''} | ${p95(r.save) ?? ''} | ${mb(r.memory[0] || 0)} | ${r.failed.length} |`).join('\n')
  + `\n\nMở ứng dụng: ${n2(mid(data.start))} giây, RAM ${mb(data.empty.memory)} MB.${data.ten ? ` Mười thẻ: ${mb(data.ten.memory)} MB, để yên dùng ${String(data.ten.cpu_percent).replace('.', ',')}% của một nhân.` : ''}\n`);
process.exit(data.files.some(r => r.failed.length) || !data.closed.closed ? 1 : 0);
