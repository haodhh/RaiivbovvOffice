// SPDX-FileCopyrightText: 2026 RaiivbovvOffice contributors
// SPDX-License-Identifier: AGPL-3.0-only
//
// What a crash leaves behind is kept for the user, but not for ever.
//
// A draft goes only when both of these are older than the number of days the user chose: the last thing that was written into it, and
// the moment the start page listed it for the first time after that. So somebody who comes back from a long holiday still finds the
// work, and has the full number of days to look at it. Uses the Windows API only, so tests/test_drafts.py can build it alone.
#ifndef RBV_DRAFTS_H
#define RBV_DRAFTS_H

#ifdef _WIN32

#include <windows.h>
#include <shellapi.h>

#include <cwchar>
#include <string>

namespace NSDrafts
{
	typedef unsigned long long Time;            // 100 nanoseconds since 1601, like FILETIME
	const Time c_nDay = 864000000000ULL;
	const int c_nDays = 30;                     // when the user chose nothing

	inline Time ToTime(const FILETIME& t) { return (static_cast<Time>(t.dwHighDateTime) << 32) | t.dwLowDateTime; }
	inline Time Now() { FILETIME t; GetSystemTimeAsFileTime(&t); return ToTime(t); }
	inline std::wstring MarkFile(const std::wstring& folder) { return folder + L"/listed.info"; }

	// When this file was written last. 0: there is no such file
	inline Time GetTime(const std::wstring& path)
	{
		WIN32_FILE_ATTRIBUTE_DATA data;
		if (!GetFileAttributesExW(path.c_str(), GetFileExInfoStandard, &data) || (data.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY))
			return 0;
		return ToTime(data.ftLastWriteTime);
	}

	// When anything in the draft was written last, the mark left out. 0: it holds no file
	inline Time GetWritten(const std::wstring& folder, int depth = 5)
	{
		Time newest = 0;
		WIN32_FIND_DATAW found;
		HANDLE search = FindFirstFileW((folder + L"/*").c_str(), &found);
		if (INVALID_HANDLE_VALUE == search)
			return 0;
		do
		{
			const std::wstring name = found.cFileName;
			if (L"." == name || L".." == name || L"listed.info" == name)
				continue;
			Time time = ToTime(found.ftLastWriteTime);
			if (found.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)
				time = (depth > 0 && !(found.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)) ? GetWritten(folder + L"/" + name, depth - 1) : 0;
			if (time > newest)
				newest = time;
		}
		while (FindNextFileW(search, &found));
		FindClose(search);
		return newest;
	}

	// The start page lists this draft. Only the first time counts, and it counts again after something new was written
	inline bool Listed(const std::wstring& folder, Time now)
	{
		const std::wstring mark = MarkFile(folder);
		const Time before = GetTime(mark);
		if (before && before >= GetWritten(folder))
			return true;
		HANDLE file = CreateFileW(mark.c_str(), GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
		if (INVALID_HANDLE_VALUE == file)
			return false;
		FILETIME time;
		time.dwLowDateTime = static_cast<DWORD>(now);
		time.dwHighDateTime = static_cast<DWORD>(now >> 32);
		const bool done = !!SetFileTime(file, NULL, NULL, &time);
		CloseHandle(file);
		return done;
	}

	// May the draft go? A clock that was wrong, a draft that was never listed, and 0 days all mean no
	inline bool IsOver(const std::wstring& folder, int days, Time now)
	{
		if (days <= 0)
			return false;
		const Time written = GetWritten(folder), listed = GetTime(MarkFile(folder));
		if (0 == written || 0 == listed || listed < written || listed > now)
			return false;
		return now - listed > static_cast<Time>(days) * c_nDay;
	}

	// The number of days from the settings: a number, or what stands in when there is none
	inline int GetDays(const std::string& value)
	{
		if (value.empty() || value.length() > 4 || std::string::npos != value.find_first_not_of("0123456789"))
			return c_nDays;
		return std::stoi(value);
	}

	// 27.12.2026 22:05, the way the list of opened files has it
	inline std::wstring GetDate(Time time)
	{
		FILETIME utc;
		utc.dwLowDateTime = static_cast<DWORD>(time);
		utc.dwHighDateTime = static_cast<DWORD>(time >> 32);
		SYSTEMTIME universal, local;
		if (0 == time || !FileTimeToSystemTime(&utc, &universal) || !SystemTimeToTzSpecificLocalTime(NULL, &universal, &local))
			return std::wstring();
		wchar_t text[32];
		swprintf_s(text, L"%02d.%02d.%04d %02d:%02d", local.wDay, local.wMonth, local.wYear, local.wHour, local.wMinute);
		return text;
	}

	// The user removes a draft from the list. It holds work that is nowhere else, so it goes to the Recycle Bin, where it can be
	// taken back from. false: the bin did not take it
	inline bool Recycle(const std::wstring& folder)
	{
		wchar_t full[MAX_PATH * 4];
		const DWORD length = GetFullPathNameW(folder.c_str(), MAX_PATH * 4 - 2, full, NULL);
		if (0 == length || length >= MAX_PATH * 4 - 2)
			return false;
		full[length + 1] = L'\0';                // the list of names ends with two zeros
		SHFILEOPSTRUCTW task = {};
		task.wFunc = FO_DELETE;
		task.pFrom = full;
		task.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_NOERRORUI | FOF_SILENT;
		const int code = SHFileOperationW(&task);
		return 0 == code && !task.fAnyOperationsAborted && INVALID_FILE_ATTRIBUTES == GetFileAttributesW(full);
	}
}

#endif
#endif
