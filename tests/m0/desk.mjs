// SPDX-License-Identifier: AGPL-3.0-only
// Mở và đóng bản đang thử qua desk.ps1. Có tên thì chạy trên màn hình ẩn mang tên đó. faults.ps1 nói cùng kiểu câu lệnh.
import { spawn } from 'node:child_process';
import path from 'node:path';
import readline from 'node:readline';
import { fileURLToPath } from 'node:url';

export class Desk {
  static open(folder, name = '') { return Desk.script('desk.ps1', ['-Folder', folder, ...(name ? ['-Name', name] : [])]); }
  static async script(file, args) {
    const desk = new Desk();
    desk.process = spawn('powershell', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(path.dirname(fileURLToPath(import.meta.url)), file), ...args], { stdio: ['pipe', 'pipe', 'ignore'], windowsHide: true });
    desk.waiting = [];
    readline.createInterface({ input: desk.process.stdout }).on('line', line => desk.waiting.shift()?.ok(line));
    desk.process.on('exit', code => { desk.gone = `${file} đã dừng, mã ${code}`; for (const w of desk.waiting.splice(0)) w.no(new Error(desk.gone)); });
    await desk.read(30000);
    return desk;
  }
  read(ms) {
    if (this.gone) return Promise.reject(new Error(this.gone));
    return new Promise((ok, no) => {
      const w = { ok: line => { clearTimeout(timer); try { const a = JSON.parse(line); a.error ? no(new Error(a.error)) : ok(a); } catch (e) { no(e); } }, no: e => { clearTimeout(timer); no(e); } };
      const timer = setTimeout(() => { this.waiting.splice(this.waiting.indexOf(w), 1); no(new Error(`script không trả lời trong ${ms / 1000} giây`)); }, ms);
      this.waiting.push(w);
    });
  }
  ask(command, ms = 20000) {
    if (this.gone) return Promise.reject(new Error(this.gone));
    const answer = this.read(ms);
    this.process.stdin.write(JSON.stringify(command) + '\n');
    return answer;
  }
  run(exe, args = [], cwd = '') { return this.ask({ do: 'run', exe, args, cwd }).then(a => a.pid); }
  shell(file, name = '') { return this.ask({ do: 'shell', file, class: name }); }
  size(w, h) { return this.ask({ do: 'size', w, h }); }
  end() { this.process.stdin.end(); }
}
