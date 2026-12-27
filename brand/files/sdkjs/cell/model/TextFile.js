// SPDX-License-Identifier: AGPL-3.0-only

"use strict";

(function (window, undefined) {
	/**
	 * The cells of a CSV or TSV file. The converter hands over the text of each cell, together with a value of its own: it reads numbers the
	 * English way only, turns 0012 into 12, 123456789012345678 into 123456789012345680 and 03/04 into a date, and runs =1+1.
	 *
	 * Here a text becomes a number, a date or a time only when the same text can be written again from it. Everything else stays text, so that
	 * a file that is opened and saved is the same file. Two looks at the file: the first one finds out how it writes numbers and dates and
	 * which columns hold codes (one 0007 makes a whole column text, or half of the codes would be numbers).
	 *
	 * @param {{decimal: string, group: string, dayFirst: boolean}} region how the user writes numbers and dates, for a file that doesn't tell
	 * @constructor
	 */
	function CTextFile(region) {
		this.region = region;
		this.decimal = region.decimal;
		this.group = region.group;
		this.dayFirst = region.dayFirst;
		this.codes = {};
		this.english = 0;
		this.continental = 0;
		this.widths = {};
		this.dayFirstSeen = 0;
		this.monthFirstSeen = 0;
		this.patterns = null;
		this.letters = new Set();                           // beyond ASCII: its encoding has these for sure
	}

	const DATE = /^(?:(\d{4})([-\/.])(\d{1,2})\2(\d{1,2})|(\d{1,2})([-\/.])(\d{1,2})\6(\d{4}))(?:([ T])(\d{1,2}):(\d\d)(?::(\d\d))?)?$/;
	const TIME = /^(\d{1,2}):(\d\d)(?::(\d\d))?$/;
	const DAY = 86400000;
	const NOT_ASCII = /[^\x00-\x7F]/;

	/**
	 * The first look
	 * @param {number} column
	 * @param {string} text
	 */
	CTextFile.prototype.look = function (column, text) {
		if (NOT_ASCII.test(text)) {
			for (const letter of text) {
				letter > "\u007F" && this.letters.add(letter);
			}
		}
		text = text.trim();
		this.widths[column] = Math.max(this.widths[column] || 0, Math.min(text.length, 48));
		const first = text.charCodeAt(0);
		if (!(48 <= first && first <= 57) && 45 !== first) {
			return;
		}
		if (/^(?:0\d+|\d{16,}|\d+[eEdD]\d+)$/.test(text)) {
			this.codes[column] = true;
			return;
		}
		let parts = /^-?(\d+)([.,])(\d+)$/.exec(text);
		if (parts) {
			// 1.234 and 1,234 tell nothing: a thousand or one and a bit. 14.50, 0.350 and 1234.5 do
			if (3 !== parts[3].length || parts[1].length > 3 || "0" === parts[1]) {
				"." === parts[2] ? ++this.english : ++this.continental;
			}
			return;
		}
		if (/^-?\d{1,3}(?:,\d{3})+\.\d+$/.test(text) || /^-?\d{1,3}(?:,\d{3}){2,}$/.test(text)) {
			++this.english;
		} else if (/^-?\d{1,3}(?:\.\d{3})+,\d+$/.test(text) || /^-?\d{1,3}(?:\.\d{3}){2,}$/.test(text)) {
			++this.continental;
		} else if (/^-?\d{1,3}([ \u00A0\u202F])\d{3}(?:\1\d{3})*,\d+$/.test(text)) {
			++this.continental;
		} else if ((parts = DATE.exec(text)) && parts[5]) {
			if (parts[5] > 12 && parts[7] <= 12) {
				++this.dayFirstSeen;
			} else if (parts[7] > 12 && parts[5] <= 12) {
				++this.monthFirstSeen;
			}
		}
	};

	/**
	 * After the first look
	 */
	CTextFile.prototype.settle = function () {
		if (this.english > this.continental) {
			this.decimal = ".";
			this.group = ",";
		} else if (this.continental > this.english) {
			this.decimal = ",";
			this.group = "," === this.region.decimal ? this.region.group : ".";
		}
		if (this.dayFirstSeen !== this.monthFirstSeen) {
			this.dayFirst = this.dayFirstSeen > this.monthFirstSeen;
		}
		const decimal = "[" + this.decimal + "]", groups = "[" + ("," === this.decimal ? "." : ",") + " \\u00A0\\u202F]";
		this.patterns = {
			plain: new RegExp("^(-?)(0|[1-9]\\d*)(?:" + decimal + "(\\d+))?(%?)$"),
			grouped: new RegExp("^(-?)([1-9]\\d{0,2}(?:(" + groups + ")\\d{3})(?:\\3\\d{3})*)(?:" + decimal + "(\\d+))?$")
		};
	};

	/**
	 * @param {number} column
	 * @param {string} text
	 * @return {{text: (string|undefined), guard: (boolean|undefined), number: (number|undefined), format: (string|undefined), places: (number|undefined), bool: (boolean|undefined), formula: (string|undefined)}}
	 */
	CTextFile.prototype.read = function (column, text) {
		const parts = /^( *)([^]*?)( *)$/.exec(text), value = parts[2], isAlone = value === text;
		if (isAlone && ("TRUE" === value || "FALSE" === value)) {
			return {bool: "TRUE" === value};
		}
		let found = this.readNumber(column, value) || this.readDate(value);
		if (found && !isAlone) {
			// Spaces around a number belong to the file as well: it is still a number, and its format has the spaces. The minus stands
			// before everything in a format, unless the format says where
			const before = "\\ ".repeat(parts[1].length), after = "\\ ".repeat(parts[3].length), format = found.format || "0" + (found.places ? "." + "0".repeat(found.places) : "");
			found.format = before + format + after + (before && undefined !== found.places ? ";" + before + "\\-" + format + after : "");
		}
		return found || (isAlone && this.readFormula(value)) || {
			text: text,
			// Typed again as it is, this text would become something else
			guard: !/^[^\W\d_]|^[\u0080-\uFFFF]/.test(value) || /^(?:true|false)$/i.test(value)
		};
	};

	CTextFile.prototype.readNumber = function (column, text) {
		const plain = this.patterns.plain.exec(text), parts = plain || this.patterns.grouped.exec(text);
		if (!parts) {
			return null;
		}
		const sign = plain ? "" : parts[3], grouped = !plain, whole = grouped ? parts[2].split(sign).join("") : parts[2];
		const rest = (grouped ? parts[4] : parts[3]) || "", percent = "%" === (plain && plain[4]);
		// A number keeps fifteen digits
		if ((whole + rest).replace(/^0+/, "").length > 15 || (this.codes[column] && !grouped && !rest && !percent)) {
			return null;
		}
		const digits = whole + (rest ? "." + rest : "");
		let number = Number(parts[1] + digits);
		if (0 === number && parts[1]) {
			return null;                                    // -0
		}
		if (percent) {
			return {number: Number((number / 100).toPrecision(15)), format: "0" + (rest ? "." + "0".repeat(rest.length) : "") + "%", places: rest.length};
		}
		let format;
		if (grouped || String(Math.abs(number)) !== digits || whole.length > 11) {
			// Trailing zeros, and long numbers that a cell would show as 8.93E+11
			format = grouped ? "#,##0" : "0";
			if (grouped && sign !== this.group) {
				// 1 234 567 in a file that otherwise writes 1.234.567: the format says where the spaces are
				format = "#\\" + sign + ("###\\" + sign).repeat(parts[2].split(sign).length - 2) + "##0";
			}
			format += rest ? "." + "0".repeat(rest.length) : "";
		}
		return {number: number, format: format, places: rest.length};
	};

	CTextFile.prototype.readDate = function (text) {
		let parts = TIME.exec(text);
		if (parts) {
			return parts[1] > 23 || parts[2] > 59 || (parts[3] || 0) > 59 ? null : {
				number: (parts[1] * 3600 + parts[2] * 60 + Number(parts[3] || 0)) / 86400, format: (2 === parts[1].length ? "hh:mm" : "h:mm") + (parts[3] ? ":ss" : "")
			};
		}
		parts = DATE.exec(text);
		if (!parts || "T" === parts[9]) {
			return null;
		}
		const isoLike = !!parts[1], sign = "\\" + (parts[2] || parts[6]);
		const year = isoLike ? parts[1] : parts[8], month = isoLike ? parts[3] : this.dayFirst ? parts[7] : parts[5], day = isoLike ? parts[4] : this.dayFirst ? parts[5] : parts[7];
		const time = Date.UTC(year, month - 1, day), date = new Date(time);
		// Before March 1900 the calendar of a workbook has a day too many
		if (date.getUTCMonth() !== month - 1 || date.getUTCDate() !== Number(day) || time < Date.UTC(1900, 2, 1) || parts[10] > 23 || parts[11] > 59 || (parts[12] || 0) > 59) {
			return null;
		}
		const monthFormat = 2 === month.length ? "mm" : "m", dayFormat = 2 === day.length ? "dd" : "d";
		let format = isoLike ? "yyyy" + sign + monthFormat + sign + dayFormat : (this.dayFirst ? dayFormat + sign + monthFormat : monthFormat + sign + dayFormat) + sign + "yyyy";
		let number = time / DAY + 25569;
		if (parts[10]) {
			format += "\\ " + (2 === parts[10].length ? "hh:mm" : "h:mm") + (parts[12] ? ":ss" : "");
			number += (parts[10] * 3600 + parts[11] * 60 + Number(parts[12] || 0)) / 86400;
		}
		return {number: number, format: format};
	};

	/**
	 * Only ="0012", with which programs keep the zeros of a code in Excel. Other formulas are data: a file from elsewhere must not run them
	 */
	CTextFile.prototype.readFormula = function (text) {
		return /^="[^"]*"$/.test(text) ? {formula: text.slice(1)} : null;
	};

	/**
	 * Takes the value that the converter gave to the cell away and puts the right one there
	 * @param {AscCommonExcel.Cell} cell
	 * @param {string} text
	 * @return {string|undefined} a formula to read
	 */
	CTextFile.prototype.fill = function (cell, text) {
		const type = window["AscCommon"].CellValueType, found = this.read(cell.nCol, text);
		if (-1 === text.indexOf("\n")) {
			cell.setStyle(null);                            // with a line break the converter gave it a style that wraps
		}
		if (undefined !== found.number) {
			cell.setTypeInternal(type.Number);
			cell.setValueNumberInternal(found.number);
			found.format && cell.setNumFormat(found.format);
		} else if (undefined !== found.bool) {
			cell.setTypeInternal(type.Bool);
			cell.setValueNumberInternal(found.bool ? 1 : 0);
		} else if (undefined !== found.text) {
			cell.setTypeInternal(type.String);
			cell.setValueTextInternal(found.text);
			found.guard && cell.setNumFormat("@");
		}
		return found.formula;
	};

	/**
	 * A date in a narrow column shows as ####. The widths are as in a file, the view measures them when the font is there
	 * @param {AscCommonExcel.Worksheet} sheet
	 */
	CTextFile.prototype.setWidths = function (sheet) {
		for (const column in this.widths) {
			if (this.widths[column] > 7) {
				const col = sheet._getCol(Number(column));
				col.width = Math.round(this.widths[column] * 108 + 200) / 100;
				col.CustomWidth = true;
			}
		}
	};

	/**
	 * Before a CSV or TSV file is written: every cell of the sheet becomes the text that belongs in the file, in the way the file writes
	 * numbers. For the converter only, the workbook is of no use afterwards
	 * @param {AscCommonExcel.Workbook} workbook
	 */
	CTextFile.write = function (workbook) {
		const AscCommon = window["AscCommon"], type = AscCommon.CellValueType, sheet = workbook.getActiveWs(), file = workbook.textFile;
		const culture = Object.assign({}, AscCommon.g_oDefaultCultureInfo);
		if (file) {
			culture.NumberDecimalSeparator = file.decimal;
			culture.NumberGroupSeparator = file.group;
		}
		sheet.getRange3(0, 0, Math.max(0, sheet.getRowsCount() - 1), Math.max(0, sheet.getColsCount() - 1))._foreachNoEmpty(function (cell) {
			const formula = cell.isFormula() ? cell.getFormula() : "", kind = cell.getType();
			let text = null;
			if (/^"[^"]*"$/.test(formula)) {
				text = "=" + formula;
			} else if (type.Number === kind) {
				const number = cell.getNumberValue(), format = cell.getNumFormatStr();
				if (null === number || undefined === number) {
					return;
				}
				text = "General" === format ? String(Number(number.toPrecision(15))).replace(".", culture.NumberDecimalSeparator) :
					AscCommon.oNumFormatCache.get(format).format(number, type.Number, AscCommon.gc_nMaxDigCount, false, culture, true).reduce(function (result, part) {
						return part.format && part.format.getSkip && part.format.getSkip() ? result : result + (part.text || "");
					}, "").trim();
				// The spaces that the file had around the number. Other spaces at the ends come from formats that line up columns
				text = " ".repeat(/^(?:\\ )*/.exec(format)[0].length / 2) + text + " ".repeat(/(?:\\ )*$/.exec(format)[0].length / 2);
			} else if (type.Bool === kind) {
				text = cell.getNumberValue() ? "TRUE" : "FALSE";
			} else {
				return;
			}
			cell.setFormulaInternal(null);
			cell.setTypeInternal(type.String);
			cell.setValueTextInternal(text);
		});
	};

	/**
	 * Before a CSV or TSV file is saved in its own place. A letter that its encoding doesn't have would become a question mark there,
	 * and nobody would notice: Vietnamese names in the price list of a Czech till
	 * @param {Asc.spreadsheet_api} api
	 * @return {boolean} true when the user has to decide first, nothing may be saved then
	 */
	CTextFile.ask = function (api) {
		const options = api.textFileOptions, workbook = api.wbModel, AscCommon = window["AscCommon"];
		// Unicode has every letter
		if (!options || !workbook || (options["encoding"] >= AscCommon.c_oAscCodePageUtf8 && options["encoding"] <= AscCommon.c_oAscCodePageUtf32BE) ||
			!/\.(?:csv|tsv|scsv)$/i.test(window["AscDesktopEditor"]["LocalFileGetSourcePath"]())) {
			return false;
		}
		const sheet = workbook.getActiveWs(), letters = new Set();
		sheet.getRange3(0, 0, Math.max(0, sheet.getRowsCount() - 1), Math.max(0, sheet.getColsCount() - 1))._foreachNoEmpty(function (cell) {
			const text = cell.getType() === AscCommon.CellValueType.String ? cell.getValueWithoutFormat() : cell.getNumFormatStr();
			if (NOT_ASCII.test(text)) {
				for (const letter of text) {
					letters.add(letter);
				}
			}
		});
		const missing = AscCommon.CTextEncoding.getMissing(options["encoding"], letters, workbook.textFile && workbook.textFile.letters);
		if (!missing.length) {
			return false;
		}
		const encoding = AscCommon.c_oAscEncodings.find(function (item) {
			return item[0] === options["encoding"];
		});
		api.handlers.trigger("asc_onConfirmAction", window["Asc"].c_oAscConfirm.ConfirmTextFileEncoding, function (isCopy) {
			if (isCopy) {
				// The old options come back when the user cancels the dialog for the name, see DesktopOfflineAppDocumentEndSave
				api.textFileOptionsBefore = options;
				api.textFileOptions = Object.assign({}, options, {"encoding": AscCommon.c_oAscCodePageUtf8});
				api.asc_Save(false, true);
			}
		}, [encoding ? encoding[3] : "", missing.slice(0, 20).join(" ")]);
		return true;
	};

	/**
	 * @return {{decimal: string, group: string, dayFirst: boolean}}
	 */
	CTextFile.getRegion = function () {
		const culture = window["AscCommon"].g_oDefaultCultureInfo, pattern = culture.ShortDatePattern;
		// In the pattern 0 and 1 are the day, 2 and 3 the month
		return {decimal: culture.NumberDecimalSeparator, group: culture.NumberGroupSeparator, dayFirst: pattern.search(/[01]/) < pattern.search(/[23]/)};
	};

	window["AscCommonExcel"] = window["AscCommonExcel"] || {};
	window["AscCommonExcel"].CTextFile = CTextFile;
})(window);
