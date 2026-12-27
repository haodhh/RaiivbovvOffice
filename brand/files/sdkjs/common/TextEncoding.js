// SPDX-License-Identifier: AGPL-3.0-only

"use strict";

(function (window, undefined) {
	/**
	 * The encoding of a text file that doesn't tell it: a CSV of a Czech till, a TXT of an old program. The dialog used to offer UTF-8, or
	 * the encoding of the file before, and whoever pressed OK got "Kód" as something else, saved for good.
	 *
	 * The numbers are those of AscCommon.c_oAscEncodings. Letters are judged word by word: which language would write them like this?
	 */
	const UTF8 = 46, UTF16 = 48, UTF16BE = 49, NONE = -1;
	const LATIN2 = 19, CENTRAL = 16, WESTERN = 44, VIETNAMESE = 45, CYRILLIC = 14;
	const LABELS = {
		0: "iso-8859-6", 2: "windows-1256", 3: "iso-8859-4", 4: "iso-8859-13", 6: "windows-1257", 7: "iso-8859-14", 8: "iso-8859-5", 9: "koi8-r", 10: "koi8-u", 11: "x-mac-cyrillic", 13: "ibm866", 14: "windows-1251",
		16: "windows-1250", 17: "big5", 18: "gbk", 19: "iso-8859-2", 20: "iso-8859-7", 23: "windows-1253", 24: "iso-8859-8", 26: "windows-1255", 27: "shift_jis", 28: "euc-kr", 29: "euc-kr", 32: "windows-874", 33: "iso-8859-3",
		36: "windows-1254", 38: "iso-8859-15", 44: "windows-1252", 45: "windows-1258", 52: "euc-jp"
	};
	const WIDE = [17, 18, 27, 28, 29, 52];
	// Enough to be sure, and quick for a file of any size
	const LIMIT = 0x400000, WORDS = 4000;

	const CARON = "čřšžťďň", CZECH_NEAR = "aeiouyáéíóúýěůrl";
	/** A Czech or Slovak word has no č, ř or š without a vowel, r or l beside it. "Kč" is the exception that every price has */
	function isSlavic(word, at) {
		return -1 === CARON.indexOf(word[at]) || "kč" === word || (at > 0 && -1 !== CZECH_NEAR.indexOf(word[at - 1])) || (at + 1 < word.length && -1 !== CZECH_NEAR.indexOf(word[at + 1]));
	}
	// One syllable: a beginning, vowels with at most one tone, an end. The tone may be a letter of its own
	const SYLLABLE = /^(?:ngh|gh|gi|ch|kh|nh|ph|th|tr|ng|qu|[bcdđghklmnprstvx])?[aăâeêioôơuưy\u0300\u0301\u0303\u0309\u0323]+(?:ch|ng|nh|[cmnpt])?$/;
	function isVietnamese(word) {
		if (!isWestern(word)) {
			return false;
		}
		// NFD splits ư, ơ, â too: put them back, only the tones stay apart
		const parts = word.normalize("NFD").replace(/([aeo])([\u0300\u0301\u0303\u0309\u0323]*)\u0302/g, function (all, letter, tone) {
			return {a: "â", e: "ê", o: "ô"}[letter] + tone;
		}).replace(/a([\u0300\u0301\u0303\u0309\u0323]*)\u0306/g, "ă$1").replace(/([ou])([\u0300\u0301\u0303\u0309\u0323]*)\u031B/g, function (all, letter, tone) {
			return ("o" === letter ? "ơ" : "ư") + tone;
		});
		return (parts.match(/[\u0300\u0301\u0303\u0309\u0323]/g) || []).length < 2 && SYLLABLE.test(parts);
	}

	/** The bytes of "Kč" are "Kè" in the other encodings, and prices are more common than that word */
	function isWestern(word) {
		return "kè" !== word;
	}

	/** Nobody mixes both alphabets in one word */
	function isCyrillic(word) {
		return !/[a-z]/.test(word);
	}

	const CZ = "áčďéěíňóřšťúůýž", SK = "áäčďéíĺľňóôŕšťúýž", PL = "ąćęłńóśźż", HU = "áéíóöőúüű";
	const LANGUAGES = [
		{encoding: CENTRAL, letters: CZ, test: isSlavic}, {encoding: CENTRAL, letters: SK, test: isSlavic}, {encoding: CENTRAL, letters: PL}, {encoding: CENTRAL, letters: HU},
		{encoding: CENTRAL, letters: "ăâîşţ"}, {encoding: CENTRAL, letters: "čćđšž", test: isSlavic},
		{encoding: WESTERN, letters: "äöüß", test: isWestern}, {encoding: WESTERN, letters: "àâæçéèêëîïôœùûüÿ", test: isWestern}, {encoding: WESTERN, letters: "áéíñóúü", test: isWestern}, {encoding: WESTERN, letters: "àáâãçéêíóôõú", test: isWestern}, {encoding: WESTERN, letters: "àèéìîòù", test: isWestern},
		{encoding: WESTERN, letters: "æøåé", test: isWestern}, {encoding: WESTERN, letters: "åäöé", test: isWestern},
		{encoding: VIETNAMESE, letters: "àáâãăèéêìíòóôõơùúưýđĩũ\u0300\u0301\u0303\u0309\u0323", test: isVietnamese},
		{encoding: CYRILLIC, letters: "абвгдежзийклмнопрстуфхцчшщъыьэюяёіїєґ", test: isCyrillic},
		{encoding: LATIN2, letters: CZ, test: isSlavic}, {encoding: LATIN2, letters: SK, test: isSlavic}, {encoding: LATIN2, letters: PL}, {encoding: LATIN2, letters: HU}
	];
	// When a file fits several languages, "chè" and "č" for example are one byte, the language of the user decides
	const FIRST = {
		cs: [CENTRAL, LATIN2, WESTERN, VIETNAMESE], sk: [CENTRAL, LATIN2, WESTERN, VIETNAMESE], pl: [CENTRAL, LATIN2, WESTERN, VIETNAMESE], hu: [CENTRAL, LATIN2, WESTERN, VIETNAMESE], ro: [CENTRAL, LATIN2, WESTERN, VIETNAMESE],
		vi: [VIETNAMESE, CENTRAL, WESTERN, LATIN2], ru: [CYRILLIC], uk: [CYRILLIC], bg: [CYRILLIC], sr: [CYRILLIC, CENTRAL]
	};
	const SIGNS = /[\u00A1\u00BF\u00A0\u00AB\u00BB\u00A7\u00B0\u00B1\u00B2\u00B3\u00B4\u00B5\u00B7\u00D7\u00F7\u00A9\u00AE\u2013\u2014\u2018\u2019\u201A\u201C\u201D\u201E\u2020\u2021\u2022\u2026\u2030\u2039\u203A\u20AC\u20AB\u2122\u00A3]/;

	function getDecoder(encoding) {
		try {
			return LABELS[encoding] ? new TextDecoder(LABELS[encoding]) : null;
		} catch (e) {
			return null;
		}
	}

	/** @return {number} the encoding when the bytes tell it without doubt, NONE for ASCII, undefined for one of the old encodings */
	function readBytes(data, end) {
		let isAscii = true, even = 0, odd = 0, i = 0;
		for (; i < Math.min(end, 4096); ++i) {
			0 === data[i] && (i % 2 ? ++odd : ++even);
		}
		if (even + odd) {
			// Text in two bytes without a mark at its start
			return odd > 8 * even && odd > i / 8 ? UTF16 : even > 8 * odd && even > i / 8 ? UTF16BE : NONE;
		}
		for (i = 0; i < end;) {
			const first = data[i];
			if (first < 0x80) {
				++i;
				continue;
			}
			isAscii = false;
			const more = first >= 0xC2 && first <= 0xDF ? 1 : 0xE0 === (first & 0xF0) ? 2 : first >= 0xF0 && first <= 0xF4 ? 3 : 0;
			if (!more) {
				return undefined;
			}
			for (let k = 1; k <= more; ++k) {
				if (i + k >= end) {
					// The last letter was cut: by the limit that is no mistake, at the end of the file it is
					return end < data.length ? UTF8 : undefined;
				}
				if (0x80 !== (data[i + k] & 0xC0)) {
					return undefined;
				}
			}
			const second = data[i + 1];
			if ((0xE0 === first && second < 0xA0) || (0xED === first && second > 0x9F) || (0xF0 === first && second < 0x90) || (0xF4 === first && second > 0x8F)) {
				return undefined;
			}
			i += more + 1;
		}
		return isAscii ? NONE : UTF8;
	}

	/** The words with a letter beyond ASCII, each as a string with a character for every byte, and how often they are there */
	function getWords(data, end) {
		const words = new Map();
		let start = -1, isHigh = false;
		for (let i = 0; i <= end && words.size < WORDS; ++i) {
			const c = i < end ? data[i] : 32;
			if (c >= 0x80 || (c >= 65 && c <= 90) || (c >= 97 && c <= 122)) {
				start < 0 && (start = i);
				isHigh = isHigh || c >= 0x80;
			} else if (start >= 0) {
				if (isHigh && i - start < 64) {
					const word = String.fromCharCode.apply(null, data.subarray(start, i));
					words.set(word, (words.get(word) || 0) + 1);
				}
				start = -1;
				isHigh = false;
			}
		}
		return words;
	}

	/** How many of the letters beyond ASCII belong to this language, from 0 to 1 */
	function judge(language, words, table) {
		let good = 0, bad = 0;
		words.forEach(function (count, raw) {
			const weight = Math.min(count, 20);
			let text = "";
			for (let i = 0; i < raw.length; ++i) {
				text += raw.charCodeAt(i) < 0x80 ? raw[i] : table[raw.charCodeAt(i) - 0x80];
			}
			text.split(SIGNS).forEach(function (part) {
				const word = part.toLowerCase();
				// A capital after a small letter: "cheĚ" is what a wrong encoding looks like
				let isMixed = false;
				for (let i = 1; i < part.length && !isMixed; ++i) {
					isMixed = part[i] !== part[i].toLowerCase() && part[i - 1] !== part[i - 1].toUpperCase();
				}
				for (let i = 0; i < word.length; ++i) {
					if (word.charCodeAt(i) >= 0x80) {
						!isMixed && -1 !== language.letters.indexOf(word[i]) && (!language.test || language.test(word, i)) ? good += weight : bad += weight;
					}
				}
			});
		});
		return good ? good / (good + bad) : 0;
	}

	/**
	 * @param {Uint8Array} data the file
	 * @param {string} language of the user, "vi" or "cs-CZ"
	 * @return {number} -1 when nothing speaks for one of them
	 */
	function guess(data, language) {
		const end = Math.min(data.length, LIMIT), sure = readBytes(data, end);
		if (undefined !== sure) {
			return sure;
		}
		const words = getWords(data, end), tables = {}, order = (FIRST[(language || "").slice(0, 2).toLowerCase()] || [WESTERN, CENTRAL, VIETNAMESE, LATIN2]);
		let best = NONE, bestScore = 0.75, bestPlace = 0;
		LANGUAGES.forEach(function (one) {
			if (undefined === tables[one.encoding]) {
				const decoder = getDecoder(one.encoding), bytes = new Uint8Array(1);
				tables[one.encoding] = decoder && Array.from({length: 128}, function (nothing, i) {
					bytes[0] = 128 + i;
					return decoder.decode(bytes);
				});
			}
			const score = tables[one.encoding] ? judge(one, words, tables[one.encoding]) : 0, place = -1 === order.indexOf(one.encoding) ? order.length : order.indexOf(one.encoding);
			if (score > bestScore + 1e-9 || (NONE !== best && score > bestScore - 1e-9 && place < bestPlace)) {
				best = one.encoding;
				bestScore = score;
				bestPlace = place;
			}
		});
		return best;
	}

	const written = {};
	/** Every character that a file in this encoding can hold, null when the browser doesn't know the encoding */
	function getCharacters(encoding) {
		if (undefined === written[encoding]) {
			const decoder = getDecoder(encoding);
			let set = null;
			if (decoder) {
				set = new Set();
				const isWide = -1 !== WIDE.indexOf(encoding), bytes = new Uint8Array(isWide ? 2 : 1);
				for (let i = 0; i < 256; ++i) {
					bytes[0] = i;
					if (!isWide || i < 0x80) {
						set.add(decoder.decode(bytes.subarray(0, 1)));
					} else {
						for (let k = 0x40; k < 0xFF; ++k) {
							bytes[1] = k;
							const text = decoder.decode(bytes);
							1 === text.length && set.add(text);
						}
					}
				}
				set.delete("\uFFFD");
			}
			written[encoding] = set;
		}
		return written[encoding];
	}

	/**
	 * The characters that would become a question mark in a file of this encoding
	 * @param {number} encoding
	 * @param {Iterable<string>} characters
	 * @param {Set<string>} known those that the file had when it was opened: they can be written, also when the encoding is an unusual one
	 * @return {string[]}
	 */
	function getMissing(encoding, characters, known) {
		const missing = [];
		if (encoding < UTF8 || encoding > 51) {
			const set = getCharacters(encoding);
			for (const c of characters) {
				if (!(c < "\u0080") && !(known && known.has(c)) && !(set && set.has(c))) {
					missing.push(c);
				}
			}
		}
		return missing;
	}

	/** The language of the user interface: both editors have it in their address */
	function getLanguage() {
		const found = window.location && /[?&]lang=([\w-]+)/.exec(window.location.search);
		return found ? found[1] : "";
	}

	window["AscCommon"] = window["AscCommon"] || {};
	window["AscCommon"].guessEncoding = function (data) {
		return guess(data, getLanguage());
	};
	window["AscCommon"].CTextEncoding = {guess: guess, getMissing: getMissing};
})(window);
