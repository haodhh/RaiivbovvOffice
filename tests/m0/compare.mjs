// SPDX-License-Identifier: AGPL-3.0-only
// So một ô của bảng tính với đáp án, dùng chung cho mọi bộ thử có số. Không có ngưỡng theo tỷ lệ: ở số tiền hàng nghìn tỷ, một
// phần triệu đã là hàng triệu đồng. Số đúng là đúng tới vài đơn vị cuối cùng mà số thực của máy phân biệt được.

/** Khoảng cách giữa hai số thực liền nhau ở độ lớn này. */
export const step = x => x === 0 ? Number.MIN_VALUE : 2 ** (Math.floor(Math.log2(Math.abs(x))) - 52);

// Số nguyên (đồng, số lượng, số ngày) không được lệch tới một phần nghìn. Số lẻ (koruna có haléř, tỷ lệ, giờ) không được lệch
// quá một phần tỷ. Số lớn thì máy chỉ ghi được chính xác tới vài khoảng cách trên, và số lẻ còn cộng dồn sai số của từng phép
// tính. Cùng quy tắc với near() trong near.py
const slack = want => Number.isInteger(want) ? Math.max(1e-3, 4 * step(want)) : Math.max(1e-9, 64 * step(want));

const NUMBER = /^[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?$/i;
const show = v => v === undefined ? 'không có gì' : JSON.stringify(v);

/**
 * Trả về chuỗi rỗng khi đúng, nếu không thì nói sai thế nào.
 * want: số, chữ, true/false, {error: '#N/A'}, hoặc null và '' cho ô phải trống.
 * got: giá trị đọc từ ứng dụng, là chuỗi hoặc số. null và undefined nghĩa là không đọc được ô, thường vì mất cả trang.
 */
export function differs(want, got) {
  if (want === undefined || (typeof want === 'number' && !Number.isFinite(want)) || (want && typeof want === 'object' && typeof want.error !== 'string')) throw new Error(`đáp án không dùng được: ${show(want)}`);
  if (got === null || got === undefined) return 'không đọc được ô này, có thể đã mất trang';
  if (want === null || want === '') return got === '' ? '' : `ra ${show(got)}, phải để trống`;
  if (typeof want === 'object') return got === want.error ? '' : `ra ${show(got)}, phải báo lỗi ${want.error}`;
  if (typeof want === 'boolean') return got === want || got === (want ? 'TRUE' : 'FALSE') ? '' : `ra ${show(got)}, phải là ${want ? 'TRUE' : 'FALSE'}`;
  if (typeof want === 'string') return got === want ? '' : `ra ${show(got)}, phải là ${show(want)}`;
  const text = String(got), value = NUMBER.test(text) ? Number(text) : NaN;
  if (!Number.isFinite(value)) return `ra ${show(got)}, phải là số ${want}`;
  const off = Math.abs(value - want);
  return off <= slack(want) ? '' : `ra ${text}, phải là ${want}, lệch ${Number(off.toPrecision(6))}`;
}

/**
 * So cả một sổ. want và got: {trang: {ô: giá trị}}; got chỉ có những ô có gì đó. Ô có đáp án mà ứng dụng để trống, và ô ứng dụng
 * có chữ mà đáp án không nhắc tới, đều là sai. Một trang không có trong got là mất trang.
 */
export function differences(want, got) {
  const out = [];
  for (const [sheet, cells] of Object.entries(want)) {
    const there = got?.[sheet];
    if (!there) { out.push(`mất trang ${sheet}`); continue; }
    for (const [ref, value] of Object.entries(cells)) { const why = differs(value, there[ref] ?? ''); if (why) out.push(`${sheet}!${ref} ${why}`); }
    for (const [ref, value] of Object.entries(there)) if (value !== '' && !(ref in cells)) out.push(`${sheet}!${ref} ${differs('', value)}`);
  }
  return out;
}

/** Đoạn mã chạy trong trang soạn thảo: mọi ô có gì đó của những trang này, hoặc của mọi trang. */
export const everyCell = (sheets = null) => `(() => { const wb = Asc.editor.wbModel, only = ${JSON.stringify(sheets)}, out = {};
  for (let i = 0; i < wb.getWorksheetCount(); i++) { const ws = wb.getWorksheet(i), name = ws.getName(); if (only && !only.includes(name)) continue; const cells = out[name] = {};
    ws.getRange3(0, 0, Math.max(0, ws.getRowsCount() - 1), Math.max(0, ws.getColsCount() - 1))._foreachNoEmpty((cell, r, c) => { const range = ws.getCell3(r, c), v = range.getValueWithoutFormat(); if (v !== '') cells[range.getName().replace(/\\$/g, '')] = v; }); }
  return out; })()`;

/** Đoạn mã chạy trong trang soạn thảo: giá trị của các ô đã nêu. Trang không còn thì ô là null, không phải một chuỗi dễ nhầm với dữ liệu. */
export const someCells = cells => `(() => { const wb = Asc.editor.wbModel, out = {};
  for (const [s, refs] of Object.entries(${JSON.stringify(cells)})) { const ws = wb.getWorksheetByName(s); out[s] = {}; for (const r of refs) out[s][r] = ws ? ws.getRange2(r).getValueWithoutFormat() : null; }
  return out; })()`;
