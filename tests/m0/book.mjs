// SPDX-License-Identifier: AGPL-3.0-only
// Sổ kết quả của run_app.mjs và pdf_matrix.mjs. Danh mục và cách chấm nằm ở report.py, ở đây chỉ ghi từng mục ra đĩa ngay khi có.
import fs from 'node:fs';
import path from 'node:path';

export const LABEL = { PASS: 'ĐẠT', FAIL: 'SAI', SKIP: 'BỎ', BLOCKED: 'VƯỚNG', 'N/A': 'KHÔNG ÁP DỤNG' };

export class Book {
  constructor(out, { suite = 'app', profile, only = [], method, plan, say }) {
    this.out = out;
    this.file = path.join(out, 'results.json');
    this.plan = plan;
    this.say = say;
    this.lines = [];
    this.data = { schema: 1, suite, profile, only, method: method || null, manifest: 'manifest.json', started: new Date().toISOString(), finished: null, cases: [] };
    fs.mkdirSync(out, { recursive: true });
    this.save();
  }
  save() { fs.writeFileSync(this.file, JSON.stringify(this.data, null, 1) + '\n'); }
  note(text) { this.say(text); this.lines.push(text); }
  wants(id) { return this.plan[id] && this.plan[id].need !== 'skip'; }
  has(id) { return this.data.cases.some(c => c.id === id); }
  add(id, status, { text = '', ...detail } = {}) {
    if (!this.wants(id) || this.has(id)) throw new Error(`mã ${id} lạ, không thuộc lượt này, hoặc đã ghi rồi`);
    this.data.cases.push({ id, status, ...Object.fromEntries(Object.entries(detail).filter(([, v]) => v !== undefined && v !== null)) });
    this.save();
    this.note(`${LABEL[status].padEnd(5)} ${text || this.plan[id].title}${detail.reason ? `: ${detail.reason}` : ''}`);
  }
  // judge: gọi report.py judge, trả về { status, out }. Không chấm được thì không bao giờ là đạt.
  finish(judge, error) {
    if (error) this.data.error = String(error?.message || error);
    else this.data.finished = new Date().toISOString();
    this.save();
    if (error) this.note(`Trình thử dừng: ${this.data.error}`);
    const r = judge(this.out);
    this.note(r.out.trim() || `không chấm được sổ: ${r.err || r.problem || 'không rõ'}`);
    fs.writeFileSync(path.join(this.out, 'ket-qua.txt'), this.lines.join('\n') + '\n');
    return [0, 1, 2, 3].includes(r.status) ? r.status : 2;
  }
}
