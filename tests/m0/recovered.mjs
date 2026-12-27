// SPDX-License-Identifier: AGPL-3.0-only
// Chấm một tài liệu khôi phục sau khi ứng dụng bị tắt ngang. Hàm thuần, không đụng tới ứng dụng: tests/recovered.test.mjs.
//
// marks: [[dấu, lúc gõ tính bằng mili giây], ...] theo đúng thứ tự gõ. missing: những dấu không còn trong tệp. at: lúc ứng dụng thật sự bị tắt,
// một mốc duy nhất cho mọi tài liệu đang mở. limit: thay đổi đã gõ trước lúc tắt quá ngần ấy giây thì phải còn.
//
// Hai con số khác nhau, không được lẫn:
//   lost  tuổi của thay đổi CŨ NHẤT bị mất, bằng giây. Không mất dấu nào thì là 0, dù tài liệu để yên cả giờ.
//   age   tuổi của thay đổi MỚI NHẤT còn lại. Chỉ để đọc, không dùng để chấm.
const seconds = ms => Math.round(ms / 100) / 10;

export function measure(marks, missing, at, limit) {
  if (!marks?.length) return { why: 'chưa gõ dấu nào vào tài liệu này' };
  if (!Number.isFinite(at)) return { why: 'không biết ứng dụng bị tắt lúc nào' };
  if (marks.some((m, i) => !Number.isFinite(m[1]) || m[1] > at || (i && m[1] < marks[i - 1][1]))) return { why: 'giờ gõ không khớp với lúc tắt' };
  const gone = new Set(missing), lost = marks.filter(m => gone.has(m[0])), last = marks.findLastIndex(m => !gone.has(m[0]));
  const strange = [...gone].filter(m => !marks.some(x => x[0] === m));
  if (strange.length) return { why: `bộ đọc nhắc tới dấu chưa từng gõ: ${strange[0]}` };
  const holes = marks.slice(0, Math.max(last, 0)).filter(m => gone.has(m[0]));
  const r = { typed: marks.length, gone: lost.length, lost: lost.length ? seconds(at - lost[0][1]) : 0, age: last < 0 ? null : seconds(at - marks[last][1]) };
  r.why = last < 0 ? 'không còn dấu nào đã gõ'
    : holes.length ? `mất ${holes.length} dấu ở giữa: ${holes.slice(0, 3).map(m => m[0]).join(', ')}`
      : r.lost > limit ? `mất thay đổi gõ từ ${r.lost} giây trước lúc tắt, quá ${limit} giây` : '';
  return r;
}

// Một câu cho người đọc báo cáo: mất gì, và bản khôi phục mới tới đâu
export const told = r => r.typed === undefined ? '' : `mất ${r.gone}/${r.typed} dấu${r.gone ? `, cũ nhất gõ ${r.lost} giây trước lúc tắt` : ''}${r.age === null ? '' : `; dấu cuối còn lại gõ ${r.age} giây trước lúc tắt`}`;
