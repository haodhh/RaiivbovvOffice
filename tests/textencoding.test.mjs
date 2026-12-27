// SPDX-License-Identifier: AGPL-3.0-only
// Đoán bảng mã của tệp chữ không ghi bảng mã, và tìm chữ không ghi được vào một bảng mã cũ.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';

const window = {};
new Function('window', fs.readFileSync(new URL('../brand/files/sdkjs/common/TextEncoding.js', import.meta.url), 'utf8'))(window);
const { guess, getMissing } = window.AscCommon.CTextEncoding;
const UTF8 = 46, UTF16 = 48, UTF16BE = 49, NONE = -1, CENTRAL = 16, WESTERN = 44, VIETNAMESE = 45, LATIN2 = 19, CYRILLIC = 14, DOS = 15;

// Mã hóa ngược bằng chính bảng của trình duyệt
function encode(text, label) {
  if (label === 'utf-8') return new Uint8Array(Buffer.from(text, 'utf8'));
  const table = new Map(), decoder = new TextDecoder(label);
  for (let i = 0; i < 256; i++) table.set(decoder.decode(Uint8Array.of(i)), i);
  return Uint8Array.from(text, c => { assert.ok(table.has(c), `${label} không có chữ ${c}`); return table.get(c); });
}
const wide = (text, big) => { const b = Buffer.from(text, 'utf16le'); return new Uint8Array(big ? b.swap16() : b); };
const CZ = 'Kód;Název;Množství;Cena;Datum\r\n0012;Žluťoučký kůň;1,5;1234,50;05.01.2026\r\n007;Příliš;0,25;99,90;31.12.2026\r\n12;Šálek čaje;3;45;1.2.2026\r\n';
const VI = 'Mã hàng;Tên hàng;Ghi chú\r\n0012;Cà phê sữa đá;ít đường\r\n0013;Trà đào;Có "đá"\r\n';
// Windows-1258 ghi dấu thanh thành một chữ riêng đứng sau nguyên âm
const apart = text => text.normalize('NFC').replace(/[^\x00-\x7F]/g, c => { const [base, ...marks] = c.normalize('NFD'); let letter = base; for (const m of marks) if (!'\u0300\u0301\u0303\u0309\u0323'.includes(m)) letter = (letter + m).normalize('NFC'); return letter + marks.filter(m => '\u0300\u0301\u0303\u0309\u0323'.includes(m)).join(''); });

test('tệp tự cho biết mình là Unicode', () => {
  for (const language of ['vi', 'cs', 'en-US', '']) {
    assert.equal(guess(encode(CZ, 'utf-8'), language), UTF8);
    assert.equal(guess(encode(VI, 'utf-8'), language), UTF8);
    assert.equal(guess(wide(VI), language), UTF16);
    assert.equal(guess(wide(VI, true), language), UTF16BE);
  }
  assert.equal(guess(encode('Giá: 5 €; 😀', 'utf-8'), 'vi'), UTF8);
});

test('chỉ có chữ không dấu thì không đoán gì', () => {
  for (const text of ['', 'a', 'Code,Name\r\n0012,Coffee\r\n']) assert.equal(guess(encode(text, 'utf-8'), 'vi'), NONE);
});

test('tệp tiếng Séc của máy tính tiền là Windows-1250, giao diện tiếng nào cũng vậy', () => {
  for (const language of ['vi', 'cs-CZ', 'en-US', 'sk', '']) {
    assert.equal(guess(encode(CZ, 'windows-1250'), language), CENTRAL, language);
    assert.equal(guess(encode('kod;nazev;cena\r\n001;Voda;25 Kč\r\n002;Chleb;39 Kč\r\n', 'windows-1250'), language), CENTRAL, `chỉ có Kč, ${language}`);
    assert.equal(guess(encode('Číslo;Zákazník\r\n1;Řeznictví U Dvořáků\r\n', 'windows-1250'), language), CENTRAL, language);
    assert.equal(guess(encode('Ďábel; ťuk; Ústí nad Labem, Plzeň; „uvozovky“ – 5 °C; 10 €', 'windows-1250'), language), CENTRAL, language);
  }
});

test('ISO-8859-2 khác Windows-1250 ở š, ž, ť', () => {
  for (const language of ['vi', 'cs', 'en']) assert.equal(guess(encode('Množství;Šálek;může;těšit;ťuk;příliš žluťoučký', 'iso-8859-2'), language), LATIN2, language);
});

test('tiếng Ba Lan, Hung, Slovak cũng là Windows-1250', () => {
  assert.equal(guess(encode('Zażółć gęślą jaźń', 'windows-1250'), 'en'), CENTRAL);
  assert.equal(guess(encode('Árvíztűrő tükörfúrógép', 'windows-1250'), 'en'), CENTRAL);
  assert.equal(guess(encode('Kŕdeľ ďatľov učí koňa žrať kôru', 'windows-1250'), 'vi'), CENTRAL);
});

test('tiếng Đức, Pháp, Bắc Âu là Windows-1252', () => {
  for (const [text, languages] of [['Größe;Übergröße;Straße', ['en', 'de']], ['Crème brûlée; Garçon; Œuvre; déjà vu; hôtel', ['en', 'vi', 'cs']], ['Rødgrød med fløde på Ærø', ['en', 'vi', 'cs']], ['Señor; mañana; ¿qué?', ['en', 'vi']]])
    for (const language of languages) assert.equal(guess(encode(text, 'windows-1252'), language), WESTERN, `${text} ${language}`);
  // ä, ö, ü, ß nằm cùng chỗ ở Windows-1250 nên với người dùng Séc bảng nào cũng đọc đúng
  assert.equal(new TextDecoder('windows-1250').decode(encode('Größe', 'windows-1252')), 'Größe');
});

test('tiếng Việt kiểu cũ là Windows-1258', () => {
  for (const text of ['Tên hàng; Cà phê sữa đá; Trà đào; ít đường', 'Người nhận; Địa chỉ; Số điện thoại; Nghiêng ngả', 'Chè xanh'])
    for (const language of ['vi', 'cs', 'en']) assert.equal(guess(encode(apart(text), 'windows-1258'), language), VIETNAMESE, `${text} ${language}`);
});

test('chữ Nga là Windows-1251; dữ liệu không phải chữ thì không đoán', () => {
  assert.equal(guess(encode('Наименование;Цена;Количество', 'windows-1251'), 'ru'), CYRILLIC);
  assert.equal(guess(encode('Наименование;Цена;Количество', 'windows-1251'), 'vi'), CYRILLIC);
  assert.equal(guess(Uint8Array.from({ length: 3000 }, (_, i) => 128 + (i * 37 + (i >> 3)) % 128), 'vi'), NONE);
  assert.equal(guess(Uint8Array.from({ length: 3000 }, (_, i) => (i * 73) % 256), 'vi'), NONE);
});

test('UTF-8 hỏng ở giữa hoặc bị cắt thì không còn là UTF-8; cắt do giới hạn đọc thì vẫn là', () => {
  const good = encode(VI, 'utf-8'), cut = good.subarray(0, good.findIndex((c, i) => c >= 0xE0 && i > 60) + 1);
  assert.notEqual(guess(cut, 'vi'), UTF8);
  assert.notEqual(guess(Uint8Array.of(0x61, 0xC3, 0x28, 0x61), 'vi'), UTF8);
  assert.notEqual(guess(Uint8Array.of(0xC0, 0xAF, 0xED, 0xA0, 0x80), 'vi'), UTF8);
  const long = new Uint8Array(0x400000 + 10).fill(97);
  long.set([0xC3, 0xA1], 0x400000 - 1);                       // chữ á nằm vắt qua giới hạn đọc
  assert.equal(guess(long, 'vi'), UTF8);
});

test('tệp lớn vẫn nhanh', () => {
  const big = encode(CZ.repeat(40000), 'windows-1250'), start = Date.now();
  assert.equal(guess(big, 'vi'), CENTRAL);
  assert.ok(Date.now() - start < 1500, `${Date.now() - start} ms cho ${big.length} byte`);
});

test('chữ không ghi được vào bảng mã của tệp', () => {
  assert.deepEqual(getMissing(CENTRAL, 'Žluťoučký kůň 5 € – „a“'), []);
  assert.deepEqual(getMissing(CENTRAL, new Set('Cà phê sữa')), ['à', 'ê', 'ữ']);
  assert.deepEqual(getMissing(WESTERN, 'Kůň, café'), ['ů', 'ň']);
  for (const all of [UTF8, UTF16, UTF16BE, 47, 50, 51]) assert.deepEqual(getMissing(all, 'Cà phê 漢字 😀'), []);
  assert.deepEqual(getMissing(18, '汉字 abc à'), []);               // GBK có cả à
  assert.deepEqual(getMissing(18, '汉字 ữ ř'), ['ữ', 'ř']);
  assert.deepEqual(getMissing(27, '漢字カナ'), []);
});

test('bảng mã mà trình duyệt không biết: chỉ tin những chữ tệp đã có sẵn', () => {
  assert.deepEqual(getMissing(DOS, 'Kůň, ýč', new Set('ůň')), ['ý', 'č']);
  assert.deepEqual(getMissing(DOS, 'abc 123'), []);
});
