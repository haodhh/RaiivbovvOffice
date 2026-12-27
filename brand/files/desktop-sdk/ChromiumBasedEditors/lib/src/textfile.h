// SPDX-FileCopyrightText: 2026 RaiivbovvOffice contributors
// SPDX-License-Identifier: AGPL-3.0-only
//
// A CSV or TSV file that is opened and saved keeps its form: the sign between the columns, the encoding, the mark at its start and
// the ends of its lines. Programs that read such files (tills, accounting, web shops) are strict about them. Uses the Windows API
// only, so tests/test_textfile.py can build it alone.
#ifndef RBV_TEXTFILE_H
#define RBV_TEXTFILE_H

#ifdef _WIN32

#include <windows.h>

#include <string>

namespace NSTextFile
{
	const int c_nUtf8 = 46;      // the numbers of the encodings in the list of the converter
	const int c_nUtf16 = 48;
	const int c_nUtf16Big = 49;
	const int c_nTab = 1;        // the numbers of the delimiters there
	const int c_nSemicolon = 2;
	const int c_nComma = 4;

	// The part of the options that belongs to a name: what stands between "name":{ and }
	inline std::wstring GetPart(const std::wstring& json, const std::wstring& name)
	{
		const std::wstring start = L"\"" + name + L"\":{";
		const size_t from = json.find(start);
		if (std::wstring::npos == from)
			return std::wstring();
		const size_t to = json.find(L'}', from);
		return std::wstring::npos == to ? std::wstring() : json.substr(from + start.length(), to - from - start.length());
	}

	// none: the answer when the name is missing or has no number
	inline int GetNumber(const std::wstring& part, const std::wstring& name, int none)
	{
		const std::wstring start = L"\"" + name + L"\":";
		size_t at = part.find(start);
		if (std::wstring::npos == at)
			return none;
		int number = 0;
		bool isFound = false;
		for (at += start.length(); at < part.length() && part[at] >= L'0' && part[at] <= L'9' && number < 0x10000; ++at)
		{
			number = number * 10 + (part[at] - L'0');
			isFound = true;
		}
		return isFound ? number : none;
	}

	// The converter writes the cells of such a file as the text that the editor gives them
	inline std::wstring SetTextFile(const std::wstring& json)
	{
		return json.length() < 2 || L'{' != json[0] ? L"{\"isTextFile\":true}" : L"{\"isTextFile\":true" + std::wstring(L'}' == json[1] ? L"" : L",") + json.substr(1);
	}

	inline bool Read(const std::wstring& path, size_t limit, std::string& data)
	{
		data.clear();
		HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
		if (INVALID_HANDLE_VALUE == file)
			return false;
		LARGE_INTEGER size;
		bool isRead = FALSE != GetFileSizeEx(file, &size);
		if (isRead)
		{
			const size_t length = (ULONGLONG)size.QuadPart < limit ? (size_t)size.QuadPart : limit;
			data.resize(length);
			for (size_t at = 0; isRead && at < length;)
			{
				DWORD read = 0;
				const DWORD part = (DWORD)(length - at < 0x1000000 ? length - at : 0x1000000);
				isRead = ReadFile(file, &data[at], part, &read, nullptr) && 0 != read;
				at += read;
			}
		}
		CloseHandle(file);
		return isRead;
	}

	inline bool Write(const std::wstring& path, const std::string& data)
	{
		HANDLE file = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
		if (INVALID_HANDLE_VALUE == file)
			return false;
		bool isWritten = true;
		for (size_t at = 0; isWritten && at < data.length();)
		{
			DWORD written = 0;
			const DWORD part = (DWORD)(data.length() - at < 0x1000000 ? data.length() - at : 0x1000000);
			isWritten = WriteFile(file, &data[at], part, &written, nullptr) && 0 != written;
			at += written;
		}
		isWritten = FALSE != FlushFileBuffers(file) && isWritten;
		CloseHandle(file);
		return isWritten;
	}

	struct Form
	{
		bool isMarked = false; // starts with the mark of UTF-8
		bool isWide = false;   // two bytes for a letter
		bool isBig = false;    // the high byte first
		bool isReturn = false; // lines end with CR LF, not with LF alone
		bool isEnded = false;  // the last line has an end too
	};

	inline wchar_t GetLetter(const std::string& data, size_t at, const Form& form)
	{
		const unsigned char first = (unsigned char)data[at];
		if (!form.isWide)
			return first;
		const unsigned char second = at + 1 < data.length() ? (unsigned char)data[at + 1] : 0;
		return (wchar_t)(form.isBig ? first << 8 | second : second << 8 | first);
	}

	inline Form GetForm(const std::string& data)
	{
		Form form;
		form.isMarked = 0 == data.compare(0, 3, "\xEF\xBB\xBF");
		form.isBig = 0 == data.compare(0, 2, "\xFE\xFF");
		form.isWide = form.isBig || 0 == data.compare(0, 2, "\xFF\xFE");
		bool isQuoted = false;
		wchar_t before = 0;
		for (size_t at = 0; at < data.length(); at += form.isWide ? 2 : 1)
		{
			const wchar_t letter = GetLetter(data, at, form);
			if (L'"' == letter)
				isQuoted = !isQuoted;
			if (L'\n' == letter && !isQuoted)
			{
				form.isReturn = L'\r' == before;
				break;
			}
			before = letter;
		}
		if (!data.empty())
			form.isEnded = L'\n' == GetLetter(data, data.length() - (form.isWide && data.length() > 1 ? 2 : 1), form);
		return form;
	}

	// The encoding that the mark at the start of a file tells, -1 without a mark
	inline int GetMarkedEncoding(const std::wstring& path)
	{
		std::string start;
		if (path.empty() || !Read(path, 4, start) || start.empty())
			return -1;
		const Form form = GetForm(start);
		return form.isWide ? (form.isBig ? c_nUtf16Big : c_nUtf16) : (form.isMarked ? c_nUtf8 : -1);
	}

	// How the converter writes the file: as it was opened. before is the document whose place it takes: a TSV file with a mark opens
	// without a question, so the editor can't tell its encoding. A workbook that becomes a CSV file gets the sign that Excel takes, a
	// semicolon where the comma belongs to the numbers
	inline std::wstring GetOptions(const std::wstring& json, bool isTab, bool isSemicolon, const std::wstring& before = std::wstring())
	{
		const std::wstring part = GetPart(json, L"textFile");
		const int code = GetNumber(part, L"delimiterCode", 0);
		int encoding = GetNumber(part, L"encoding", -1), delimiter = GetNumber(part, L"delimiter", 0);
		if (-1 == encoding)
			encoding = GetMarkedEncoding(before);
		if (-1 == encoding)
			encoding = c_nUtf8;
		if (isTab)
			delimiter = c_nTab;
		else if (isSemicolon)
			delimiter = c_nSemicolon;
		else if (0 == delimiter)
			delimiter = std::wstring::npos != json.find(L"\"decimalSeparator\":\",\"") ? c_nSemicolon : c_nComma;

		std::wstring options = L"<m_nCsvTxtEncoding>" + std::to_wstring(encoding) + L"</m_nCsvTxtEncoding>";
		if (0 != code && !isTab && !isSemicolon)
			options += L"<m_nCsvDelimiterChar>&#" + std::to_wstring(code) + L";</m_nCsvDelimiterChar>";
		else
			options += L"<m_nCsvDelimiter>" + std::to_wstring(delimiter) + L"</m_nCsvDelimiter>";
		return options;
	}

	// made: the new version, still beside the document. before: the document whose place it takes. A line break inside of a cell stays
	// as it is. When anything fails, made is as the converter wrote it
	inline bool KeepForm(const std::wstring& made, const std::wstring& before)
	{
		std::string old, data;
		if (!Read(before, 0x7FFFFFFF, old) || old.empty() || !Read(made, 0x7FFFFFFF, data) || data.empty())
			return false;
		const Form was = GetForm(old), now = GetForm(data);
		if (was.isWide != now.isWide || was.isBig != now.isBig)
			return false;

		const size_t step = now.isWide ? 2 : 1;
		std::string text;
		text.reserve(data.length() + data.length() / 32);
		size_t at = now.isMarked && !was.isMarked ? 3 : 0, end = data.length();
		if (now.isEnded && !was.isEnded)
		{
			end -= step;
			if (end >= step && L'\r' == GetLetter(data, end - step, now))
				end -= step;
		}
		bool isQuoted = false;
		wchar_t last = 0;
		for (; at < end; at += step)
		{
			const wchar_t letter = GetLetter(data, at, now);
			if (L'"' == letter)
				isQuoted = !isQuoted;
			if (L'\n' == letter && !isQuoted && was.isReturn && L'\r' != last)
				text.append(now.isWide ? (now.isBig ? std::string("\0\r", 2) : std::string("\r\0", 2)) : std::string("\r"));
			text.append(data, at, step);
			last = letter;
		}
		if (text == data)
			return true;

		const std::wstring ready = made + L".txt";
		DeleteFileW(ready.c_str());
		if (Write(ready, text) && MoveFileExW(ready.c_str(), made.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
			return true;
		DeleteFileW(ready.c_str());
		return false;
	}
}

#endif

#endif
