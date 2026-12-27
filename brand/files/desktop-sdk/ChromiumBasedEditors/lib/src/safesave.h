// SPDX-FileCopyrightText: 2026 RaiivbovvOffice contributors
// SPDX-License-Identifier: AGPL-3.0-only
//
// Puts a finished document in the place of the old one. Whatever goes wrong on the way (full disk, lost drive, another
// program holding the file, no right to create files, the power going out), the place holds the whole old version or the
// whole new one, and the caller learns which. Uses the Windows API only, so tests/test_safesave.py can build it alone.
#ifndef RBV_SAFESAVE_H
#define RBV_SAFESAVE_H

#ifdef _WIN32

#include <windows.h>

#include <cstring>
#include <cwchar>
#include <cwctype>
#include <functional>
#include <string>
#include <vector>

namespace NSSafeSave
{
	enum class State
	{
		Saved,     // the new version is on disk and was read back
		Untouched, // the document was not changed
		Restored,  // writing failed halfway, the old version was put back and read back
		Kept       // the old version could not be checked in its place, a copy of it is in Result::kept
	};

	struct Result
	{
		State state = State::Untouched;
		DWORD error = ERROR_SUCCESS; // why it was not saved
		std::wstring kept;

		bool Saved() const { return State::Saved == state; }
	};

	class CHandle
	{
	public:
		explicit CHandle(HANDLE handle) : m_handle(handle), m_error(INVALID_HANDLE_VALUE == handle ? GetLastError() : ERROR_SUCCESS) {}
		~CHandle() { Close(); }
		CHandle(const CHandle&) = delete;
		CHandle& operator=(const CHandle&) = delete;

		bool IsOpen() const { return INVALID_HANDLE_VALUE != m_handle; }
		DWORD Error() const { return m_error; }
		operator HANDLE() const { return m_handle; }

		void Close()
		{
			if (IsOpen())
				CloseHandle(m_handle);
			m_handle = INVALID_HANDLE_VALUE;
		}

	private:
		HANDLE m_handle;
		DWORD m_error;
	};

	// Makes a folder that was not there before and returns its path. Empty when Windows refuses to make one
	inline std::wstring NewFolder(const std::wstring& root, const std::wstring& prefix, ULONGLONG number = GetTickCount64())
	{
		for (;; ++number)
		{
			wchar_t text[24];
			swprintf_s(text, L"%llX", number);
			const std::wstring folder = root + L"/" + prefix + text;
			if (CreateDirectoryW(folder.c_str(), nullptr))
				return folder;
			if (ERROR_ALREADY_EXISTS != GetLastError())
				return std::wstring();
		}
	}

	inline HANDLE OpenToRead(const std::wstring& path)
	{
		return CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
	}

	inline DWORD Seek(HANDLE file, LONGLONG position)
	{
		LARGE_INTEGER to;
		to.QuadPart = position;
		return SetFilePointerEx(file, to, nullptr, FILE_BEGIN) ? ERROR_SUCCESS : GetLastError();
	}

	inline DWORD Resize(HANDLE file, LONGLONG size)
	{
		const DWORD error = Seek(file, size);
		if (error)
			return error;
		return SetEndOfFile(file) ? ERROR_SUCCESS : GetLastError();
	}

	inline DWORD ReadPart(HANDLE file, std::vector<char>& part, DWORD wanted)
	{
		DWORD total = 0;
		while (total < wanted)
		{
			DWORD count = 0;
			if (!ReadFile(file, part.data() + total, wanted - total, &count, nullptr))
				return GetLastError();
			if (0 == count)
				return ERROR_HANDLE_EOF;
			total += count;
		}
		return ERROR_SUCCESS;
	}

	// ERROR_SUCCESS when both files hold the same bytes
	inline DWORD Compare(HANDLE one, HANDLE other)
	{
		LARGE_INTEGER size, size2;
		if (!GetFileSizeEx(one, &size) || !GetFileSizeEx(other, &size2))
			return GetLastError();
		if (size.QuadPart != size2.QuadPart)
			return ERROR_CRC;
		DWORD error = Seek(one, 0);
		if (!error)
			error = Seek(other, 0);
		std::vector<char> a(1 << 20), b(1 << 20);
		for (LONGLONG left = size.QuadPart; left > 0 && !error;)
		{
			const DWORD part = left < (LONGLONG)a.size() ? (DWORD)left : (DWORD)a.size();
			error = ReadPart(one, a, part);
			if (!error)
				error = ReadPart(other, b, part);
			if (!error && 0 != memcmp(a.data(), b.data(), part))
				error = ERROR_CRC;
			left -= part;
		}
		return error;
	}

	struct Written
	{
		DWORD error;
		bool changed; // bytes of the old content may be gone
	};

	// Makes `to` a copy of `from`. bToTheEnd goes on after a part that can't be written: right when putting back the old
	// version, because the parts that refused the new bytes still hold the old ones.
	inline Written Write(HANDLE from, HANDLE to, bool bToTheEnd = false)
	{
		LARGE_INTEGER size, old;
		if (!GetFileSizeEx(from, &size) || !GetFileSizeEx(to, &old))
			return { GetLastError(), false };

		// Ask for the room first: a full disk is found here, while all the old bytes are still in place
		if (size.QuadPart > old.QuadPart)
		{
			const DWORD error = Resize(to, size.QuadPart);
			if (error)
			{
				Resize(to, old.QuadPart);
				return { error, false };
			}
		}

		DWORD error = ERROR_SUCCESS;
		std::vector<char> part(1 << 16);
		for (LONGLONG at = 0; at < size.QuadPart && (!error || bToTheEnd); at += (LONGLONG)part.size())
		{
			const DWORD count = size.QuadPart - at < (LONGLONG)part.size() ? (DWORD)(size.QuadPart - at) : (DWORD)part.size();
			DWORD now = Seek(from, at);
			if (!now)
				now = ReadPart(from, part, count);
			if (!now)
				now = Seek(to, at);
			DWORD done = 0;
			if (!now && !WriteFile(to, part.data(), count, &done, nullptr))
				now = GetLastError();
			if (!now && done != count)
				now = ERROR_DISK_FULL;
			if (now && !error)
				error = now;
		}

		if (!error || bToTheEnd)
		{
			const DWORD now = Resize(to, size.QuadPart);
			if (now && !error)
				error = now;
		}
		if (!error && !FlushFileBuffers(to))
		{
			// Some network drives can't flush. Anything else means the bytes are not safe.
			const DWORD now = GetLastError();
			if (ERROR_INVALID_FUNCTION != now && ERROR_NOT_SUPPORTED != now && ERROR_CALL_NOT_IMPLEMENTED != now)
				error = now;
		}
		// Putting back the old version is judged by what is in the file now, not by the steps that failed on the way
		if (!error || bToTheEnd)
			error = Compare(from, to);
		return { error, true };
	}

	// The file behind links, mapped drives and short names, in the form that has no length limit
	inline std::wstring RealPath(const std::wstring& path)
	{
		CHandle file(CreateFileW(path.c_str(), FILE_READ_ATTRIBUTES, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, nullptr));
		if (!file.IsOpen())
			return L"";
		std::vector<wchar_t> name(32768);
		const DWORD length = GetFinalPathNameByHandleW(file, name.data(), (DWORD)name.size(), FILE_NAME_NORMALIZED | VOLUME_NAME_DOS);
		return (length > 0 && length < name.size()) ? std::wstring(name.data(), length) : path;
	}

	inline void Split(const std::wstring& path, std::wstring& folder, std::wstring& name)
	{
		const std::wstring::size_type at = path.find_last_of(L"/\\");
		folder = (std::wstring::npos == at) ? std::wstring(L".") : path.substr(0, at);
		name = (std::wstring::npos == at) ? path : path.substr(at + 1);
		if (!folder.empty() && L':' == folder.back())
			folder += L'\\';
	}

	// One fixed name per document, so what a crash leaves behind is replaced by the next save
	inline std::wstring Beside(const std::wstring& folder, const std::wstring& name, const wchar_t* ext)
	{
		unsigned int hash = 2166136261u;
		for (wchar_t c : name)
			hash = (hash ^ (unsigned int)std::towlower(c)) * 16777619u;
		wchar_t text[9];
		for (int i = 7; i >= 0; i--, hash >>= 4)
			text[i] = L"0123456789abcdef"[hash & 15];
		text[8] = 0;
		return folder + (L'\\' == folder.back() ? L"" : L"\\") + L"~rbv" + text + ext;
	}

	inline bool IsBusy(DWORD error)
	{
		return ERROR_SHARING_VIOLATION == error || ERROR_LOCK_VIOLATION == error || ERROR_USER_MAPPED_FILE == error;
	}

	// Gives the finished file `beside` the name of the document in one step of the file system
	inline DWORD Swap(const std::wstring& beside, const std::wstring& target, const std::wstring& old, DWORD attributes, std::wstring& kept)
	{
		if (INVALID_FILE_ATTRIBUTES == attributes)
			return MoveFileExW(beside.c_str(), target.c_str(), MOVEFILE_WRITE_THROUGH) ? ERROR_SUCCESS : GetLastError();

		DeleteFileW(old.c_str());
		DWORD error = ERROR_SUCCESS;
		// Virus scanners, indexers and previews hold a file for a moment
		for (int turn = 0; turn < 40; turn++)
		{
			if (turn > 0)
				Sleep(50);
			// Keeps the creation time, the permissions and the extra streams of the document
			bool done = !!ReplaceFileW(target.c_str(), beside.c_str(), old.c_str(), REPLACEFILE_IGNORE_MERGE_ERRORS | REPLACEFILE_IGNORE_ACL_ERRORS, nullptr, nullptr);
			error = done ? ERROR_SUCCESS : GetLastError();
			if (ERROR_UNABLE_TO_MOVE_REPLACEMENT_2 == error)
			{
				// The document is already called `old`: finish the job, or give it its name back
				done = !!MoveFileExW(beside.c_str(), target.c_str(), MOVEFILE_WRITE_THROUGH);
				if (!done && !MoveFileExW(old.c_str(), target.c_str(), MOVEFILE_WRITE_THROUGH))
				{
					kept = old;
					return error;
				}
			}
			if (!done && (ERROR_NOT_SUPPORTED == error || ERROR_INVALID_FUNCTION == error || ERROR_INVALID_PARAMETER == error || ERROR_CALL_NOT_IMPLEMENTED == error))
				done = !!MoveFileExW(beside.c_str(), target.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH);
			if (done)
			{
				DeleteFileW(old.c_str());
				const DWORD wanted = attributes & (FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM | FILE_ATTRIBUTE_ARCHIVE | FILE_ATTRIBUTE_NOT_CONTENT_INDEXED);
				SetFileAttributesW(target.c_str(), wanted ? wanted : FILE_ATTRIBUTE_NORMAL);
				return ERROR_SUCCESS;
			}
			if (!IsBusy(error) && !((ERROR_ACCESS_DENIED == error || ERROR_UNABLE_TO_REMOVE_REPLACED == error) && turn < 4))
				break;
		}
		return error;
	}

	// sReady: the finished new version, on any drive. sTarget: the document, which may not exist yet. fRelease and fTake
	// close and open again the handle with which the caller keeps others from writing to the document.
	inline Result Put(const std::wstring& sReady, const std::wstring& sTarget, const std::function<void()>& fRelease = nullptr, const std::function<void()>& fTake = nullptr)
	{
		Result result;
		CHandle ready(OpenToRead(sReady));
		if (!ready.IsOpen())
		{
			result.error = ready.Error();
			return result;
		}

		std::wstring target = RealPath(sTarget), folder, name;
		const bool bExists = !target.empty();
		Split(bExists ? target : sTarget, folder, name);
		if (!bExists)
		{
			const std::wstring real = RealPath(folder);
			if (!real.empty())
				folder = real;
			target = folder + (L'\\' == folder.back() ? L"" : L"\\") + name;
		}
		const DWORD attributes = bExists ? GetFileAttributesW(target.c_str()) : INVALID_FILE_ATTRIBUTES;
		if (INVALID_FILE_ATTRIBUTES != attributes && (attributes & (FILE_ATTRIBUTE_READONLY | FILE_ATTRIBUTE_DIRECTORY)))
		{
			result.error = (attributes & FILE_ATTRIBUTE_READONLY) ? ERROR_FILE_READ_ONLY : ERROR_ACCESS_DENIED;
			return result;
		}

		// A document with several names has to stay one file, so its content is replaced and not its name
		bool bManyNames = false;
		if (bExists)
		{
			CHandle file(CreateFileW(target.c_str(), FILE_READ_ATTRIBUTES, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr));
			BY_HANDLE_FILE_INFORMATION info;
			bManyNames = file.IsOpen() && GetFileInformationByHandle(file, &info) && info.nNumberOfLinks > 1;
		}

		struct CLock
		{
			const std::function<void()>& fTake;
			bool bReleased = false;
			~CLock() { if (bReleased && fTake) fTake(); }
		} lock{ fTake };
		auto fFree = [&]() { if (!lock.bReleased && fRelease) fRelease(); lock.bReleased = true; };

		// 1. Write a second file next to the document, then swap the names
		if (!bManyNames)
		{
			const std::wstring beside = Beside(folder, name, L".tmp");
			CHandle file(CreateFileW(beside.c_str(), GENERIC_READ | GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr));
			result.error = file.Error();
			if (file.IsOpen())
			{
				result.error = Write(ready, file).error;
				file.Close();
				if (!result.error)
				{
					fFree();
					result.error = Swap(beside, target, Beside(folder, name, L".old"), attributes, result.kept);
				}
				if (!result.error)
				{
					result.state = State::Saved;
					return result;
				}
				DeleteFileW(beside.c_str());
				if (!result.kept.empty())
				{
					result.state = State::Kept;
					return result;
				}
			}
		}

		if (!bExists)
		{
			// The folder refused the second file, so it most likely refuses the document too
			CHandle file(CreateFileW(target.c_str(), GENERIC_READ | GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr));
			if (file.IsOpen())
			{
				result.error = Write(ready, file).error;
				file.Close();
				if (result.error)
					DeleteFileW(target.c_str());
				else
					result.state = State::Saved;
			}
			else
				result.error = file.Error();
			return result;
		}

		// 2. No room or no right for a second file here, or another program holds on to the name: write into the document
		// itself, and keep the old version elsewhere until the new one has been read back
		std::wstring readyFolder, readyName;
		Split(sReady, readyFolder, readyName);
		const std::wstring kept = readyFolder + L"\\RaiivbovvOffice-" + std::to_wstring(GetTickCount64()) + L"-" + name;
		{
			CHandle from(OpenToRead(target)), to(CreateFileW(kept.c_str(), GENERIC_READ | GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr));
			const DWORD error = !from.IsOpen() ? from.Error() : !to.IsOpen() ? to.Error() : Write(from, to).error;
			to.Close();
			if (error)
			{
				DeleteFileW(kept.c_str());
				result.error = error;
				return result;
			}
		}

		fFree();
		CHandle document(CreateFileW(target.c_str(), GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr));
		if (!document.IsOpen())
		{
			result.error = document.Error();
			DeleteFileW(kept.c_str());
			return result;
		}
		const Written written = Write(ready, document);
		result.error = written.error;
		if (!written.error)
			result.state = State::Saved;
		else if (written.changed)
		{
			CHandle back(OpenToRead(kept));
			result.state = (back.IsOpen() && !Write(back, document, true).error) ? State::Restored : State::Kept;
		}
		document.Close();
		if (State::Kept == result.state)
			result.kept = kept;
		else
			DeleteFileW(kept.c_str());
		return result;
	}

	// What a document looked like when it was last read or written here
	struct Look
	{
		bool known = false;
		LONGLONG size = 0;
		FILETIME time = {};
		bool summed = false;
		unsigned long long sum = 0;
	};

	// Only has to notice that somebody wrote something else, so a fast sum is enough
	inline bool Sum(const std::wstring& path, LONGLONG size, unsigned long long& sum)
	{
		CHandle file(OpenToRead(path));
		LARGE_INTEGER now;
		if (!file.IsOpen() || !GetFileSizeEx(file, &now) || now.QuadPart != size)
			return false;
		sum = 14695981039346656037ull;
		std::vector<char> part(1 << 20);
		for (LONGLONG left = size; left > 0;)
		{
			const DWORD count = left < (LONGLONG)part.size() ? (DWORD)left : (DWORD)part.size();
			if (ReadPart(file, part, count))
				return false;
			DWORD i = 0;
			for (; i + 8 <= count; i += 8)
			{
				unsigned long long word = 0;
				memcpy(&word, part.data() + i, 8);
				sum = (sum ^ word) * 1099511628211ull;
				sum ^= sum >> 32;
			}
			for (; i < count; i++)
				sum = (sum ^ (unsigned char)part[i]) * 1099511628211ull;
			left -= count;
		}
		return true;
	}

	// sCopy holds the same bytes on a local drive. Without it only the size and the time are remembered.
	inline Look LookAt(const std::wstring& path, const std::wstring& sCopy = L"")
	{
		Look look;
		CHandle file(CreateFileW(path.c_str(), FILE_READ_ATTRIBUTES, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr));
		LARGE_INTEGER size;
		if (!file.IsOpen() || !GetFileSizeEx(file, &size) || !GetFileTime(file, nullptr, nullptr, &look.time))
			return look;
		look.known = true;
		look.size = size.QuadPart;
		look.summed = !sCopy.empty() && Sum(sCopy, look.size, look.sum);
		return look;
	}

	// Somebody else wrote to the document since then: on a memory stick that was away, or in a network folder after the
	// connection broke. A new time alone is no proof, because memory sticks round it and file servers set it again.
	inline bool IsChanged(const Look& look, const std::wstring& path)
	{
		const Look now = LookAt(path);
		if (!look.known || !now.known)
			return false;
		if (now.size != look.size)
			return true;
		if (0 == CompareFileTime(&now.time, &look.time))
			return false;
		// Not readable now counts as changed: with a new time on it nobody can tell, and Put can take the place of a file it can't read
		unsigned long long sum = 0;
		return !look.summed || !Sum(path, now.size, sum) || sum != look.sum;
	}

	// The document has the same content as before under a new time: a save failed and Put restored the old version
	inline void Renew(Look& look, const std::wstring& path)
	{
		const Look now = LookAt(path);
		if (look.known && now.known && now.size == look.size)
			look.time = now.time;
	}

	// A converter that ran out of room may still report success. Looks at both ends of the file, not at its content.
	inline bool IsComplete(const std::wstring& path)
	{
		CHandle file(OpenToRead(path));
		LARGE_INTEGER size;
		if (!file.IsOpen() || !GetFileSizeEx(file, &size))
			return false;
		std::vector<char> head(8), tail((size_t)(size.QuadPart < 65557 ? size.QuadPart : 65557));
		if (size.QuadPart < 8)
			return true; // an empty text file is a valid document
		if (ReadPart(file, head, 8) || Seek(file, size.QuadPart - (LONGLONG)tail.size()) || ReadPart(file, tail, (DWORD)tail.size()))
			return false;

		if (0 == memcmp(head.data(), "PK\3\4", 4))
		{
			for (size_t i = tail.size() < 22 ? 0 : tail.size() - 21; i-- > 0;)
			{
				if (0 != memcmp(tail.data() + i, "PK\5\6", 4))
					continue;
				DWORD length = 0, start = 0;
				memcpy(&length, tail.data() + i + 12, 4);
				memcpy(&start, tail.data() + i + 16, 4);
				const LONGLONG end = size.QuadPart - (LONGLONG)tail.size() + (LONGLONG)i;
				return 0xFFFFFFFF == start || (LONGLONG)start + (LONGLONG)length <= end;
			}
			return false;
		}
		if (0 == memcmp(head.data(), "%PDF", 4))
		{
			for (size_t i = tail.size() - 4; i-- > 0 && tail.size() - i < 2048;)
			{
				if (0 == memcmp(tail.data() + i, "%%EOF", 5))
					return true;
			}
			return false;
		}
		if (0 == memcmp(head.data(), "\xD0\xCF\x11\xE0", 4))
			return size.QuadPart >= 1536 && 0 == size.QuadPart % 512;
		return true;
	}
}

#endif // _WIN32

#endif // RBV_SAFESAVE_H
