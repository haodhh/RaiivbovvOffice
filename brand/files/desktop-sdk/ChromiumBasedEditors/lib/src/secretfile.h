// SPDX-FileCopyrightText: 2026 RaiivbovvOffice contributors
// SPDX-License-Identifier: AGPL-3.0-only
//
// Working files of a document that has a password. While a document is open, its content lies unpacked in the recovery
// folder, and after a crash it stays there: anybody at this computer could read it, or open it from the list of files to
// recover without being asked for the password. For such a document the folder holds these files instead, encrypted with
// a key made from its password (PBKDF2-SHA256, AES-256-GCM):
//   sealed.key      salt, and a mark that tells whether a password is the right one
//   sealed.body     the content as it was opened (Editor.bin)
//   sealed.changes  what was typed since then, one record for each time the editor keeps it
// Uses the Windows API only, so tests/test_secretfile.py can build it alone.
#ifndef RBV_SECRETFILE_H
#define RBV_SECRETFILE_H

#ifdef _WIN32

#include <windows.h>
#include <bcrypt.h>
#pragma comment(lib, "bcrypt.lib")

#include <cstring>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

namespace NSSecretFile
{
	typedef std::vector<unsigned char> Bytes;

	inline std::wstring KeyFile(const std::wstring& folder) { return folder + L"/sealed.key"; }
	inline std::wstring BodyFile(const std::wstring& folder) { return folder + L"/sealed.body"; }
	inline std::wstring ChangesFile(const std::wstring& folder) { return folder + L"/sealed.changes"; }
	inline std::wstring PlainBody(const std::wstring& folder) { return folder + L"/Editor.bin"; }
	inline std::wstring PlainChanges(const std::wstring& folder) { return folder + L"/changes/changes0.json"; }

	inline bool IsFile(const std::wstring& path)
	{
		const DWORD attributes = GetFileAttributesW(path.c_str());
		return INVALID_FILE_ATTRIBUTES != attributes && 0 == (attributes & FILE_ATTRIBUTE_DIRECTORY);
	}

	inline bool IsSealed(const std::wstring& folder) { return IsFile(KeyFile(folder)); }
	inline bool HasChanges(const std::wstring& folder) { return IsSealed(folder) && IsFile(ChangesFile(folder)); }

	inline bool Read(const std::wstring& path, Bytes& data)
	{
		HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr);
		if (INVALID_HANDLE_VALUE == file)
			return false;
		LARGE_INTEGER size;
		bool ok = !!GetFileSizeEx(file, &size) && size.QuadPart < 0x7FFFFFFF;
		data.resize(ok ? (size_t)size.QuadPart : 0);
		for (size_t at = 0; ok && at < data.size();)
		{
			const DWORD part = data.size() - at < (1u << 26) ? (DWORD)(data.size() - at) : (1u << 26);
			DWORD count = 0;
			ok = ReadFile(file, data.data() + at, part, &count, nullptr) && count > 0;
			at += count;
		}
		CloseHandle(file);
		return ok;
	}

	// how: CREATE_ALWAYS replaces the file, OPEN_ALWAYS adds to its end
	inline bool Write(const std::wstring& path, const void* data, size_t size, DWORD how)
	{
		HANDLE file = CreateFileW(path.c_str(), OPEN_ALWAYS == how ? FILE_APPEND_DATA : GENERIC_WRITE, FILE_SHARE_READ, nullptr, how, FILE_ATTRIBUTE_NORMAL, nullptr);
		if (INVALID_HANDLE_VALUE == file)
			return false;
		bool ok = true;
		for (size_t at = 0; ok && at < size;)
		{
			const DWORD part = size - at < (1u << 26) ? (DWORD)(size - at) : (1u << 26);
			DWORD count = 0;
			ok = WriteFile(file, (const unsigned char*)data + at, part, &count, nullptr) && count == part;
			at += count;
		}
		return !!CloseHandle(file) && ok;
	}

	// Overwrites what can be read before it lets go of it
	inline void Wipe(const std::wstring& path)
	{
		HANDLE file = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, 0, nullptr);
		if (INVALID_HANDLE_VALUE != file)
		{
			LARGE_INTEGER size;
			if (GetFileSizeEx(file, &size))
			{
				const std::vector<char> zeros(1 << 16, 0);
				for (LONGLONG left = size.QuadPart; left > 0;)
				{
					DWORD count = 0;
					if (!WriteFile(file, zeros.data(), left < (LONGLONG)zeros.size() ? (DWORD)left : (DWORD)zeros.size(), &count, nullptr) || 0 == count)
						break;
					left -= count;
				}
				FlushFileBuffers(file);
			}
			CloseHandle(file);
		}
		DeleteFileW(path.c_str());
	}

	// What a converter leaves behind when it is stopped halfway: its settings hold the password itself
	inline void WipePlain(const std::wstring& folder)
	{
		for (const std::wstring& path : { PlainBody(folder), PlainChanges(folder), folder + L"/params_from.xml", folder + L"/params_to.xml" })
		{
			if (IsFile(path))
				Wipe(path);
		}
	}

	class CKey
	{
	public:
		CKey() = default;
		CKey(const CKey&) = delete;
		CKey& operator=(const CKey&) = delete;
		~CKey()
		{
			if (m_key)
				BCryptDestroyKey(m_key);
			if (m_aes)
				BCryptCloseAlgorithmProvider(m_aes, 0);
		}

		// The key of a sealed folder. False when the password is wrong or something is missing.
		bool Open(const std::wstring& folder, const std::wstring& password)
		{
			Bytes head, mark;
			if (!Read(KeyFile(folder), head) || head.size() <= c_salt + 8 || 0 != memcmp(head.data(), "RBVSEAL1", 8))
				return false;
			m_folder = folder;
			return Derive(password, head.data() + 8) && Unpack(head.data() + 8 + c_salt, head.size() - 8 - c_salt, 0, mark) && 0 == memcmp(mark.data(), "right", mark.size() < 5 ? mark.size() : 5) && 5 == mark.size();
		}

		// A new key for the folder. Nothing is written yet.
		bool Create(const std::wstring& folder, const std::wstring& password)
		{
			m_head.assign(8 + c_salt, 0);
			memcpy(m_head.data(), "RBVSEAL1", 8);
			m_folder = folder;
			if (0 != BCryptGenRandom(nullptr, m_head.data() + 8, c_salt, BCRYPT_USE_SYSTEM_PREFERRED_RNG) || !Derive(password, m_head.data() + 8))
				return false;
			Bytes mark;
			if (!Pack("right", 5, 0, mark))
				return false;
			m_head.insert(m_head.end(), mark.begin(), mark.end());
			return true;
		}

		// Encrypts the readable working files and removes them. The key file comes last and makes the folder a sealed one:
		// whenever this is cut off, either all the readable files or all the sealed ones are complete.
		bool Seal()
		{
			Bytes data, out;
			if (IsFile(PlainBody(m_folder)))
			{
				if (!Read(PlainBody(m_folder), data) || !Pack(data.data(), data.size(), 1, out) || !Write(BodyFile(m_folder), out.data(), out.size(), CREATE_ALWAYS))
					return false;
			}
			data.clear();
			if (IsFile(PlainChanges(m_folder)) && !Read(PlainChanges(m_folder), data))
				return false;
			if (!ReplaceChanges(std::string(data.begin(), data.end())) || !Write(KeyFile(m_folder), m_head.data(), m_head.size(), CREATE_ALWAYS))
				return false;
			WipePlain(m_folder);
			return true;
		}

		// Writes readable working files for the converter. The sealed ones stay.
		bool Unseal()
		{
			Bytes sealed, data;
			if (IsFile(BodyFile(m_folder)))
			{
				if (!Read(BodyFile(m_folder), sealed) || !Unpack(sealed.data(), sealed.size(), 1, data) || !Write(PlainBody(m_folder), data.data(), data.size(), CREATE_ALWAYS))
					return false;
			}
			std::string changes;
			if (!ReadChanges(changes))
				return false;
			if (changes.empty())
				return true;
			CreateDirectoryW((m_folder + L"/changes").c_str(), nullptr);
			return Write(PlainChanges(m_folder), changes.data(), changes.size(), CREATE_ALWAYS);
		}

		bool AddChanges(const std::string& text)
		{
			Bytes out;
			return Pack(text.data(), text.size(), 2, out) && Write(ChangesFile(m_folder), out.data(), out.size(), OPEN_ALWAYS);
		}

		// Everything typed so far. A record that a crash cut off at the end is left out.
		bool ReadChanges(std::string& text)
		{
			text.clear();
			Bytes all, data;
			if (!IsFile(ChangesFile(m_folder)))
				return true;
			if (!Read(ChangesFile(m_folder), all))
				return false;
			for (size_t at = 0; at + c_head <= all.size();)
			{
				const size_t size = Length(all.data() + at) + c_head;
				if (at + size > all.size())
					break;
				if (!Unpack(all.data() + at, size, 2, data))
					return false;
				text.append(data.begin(), data.end());
				at += size;
			}
			return true;
		}

		bool ReplaceChanges(const std::string& text)
		{
			DeleteFileW(ChangesFile(m_folder).c_str());
			return text.empty() || AddChanges(text);
		}

		const std::wstring& Folder() const { return m_folder; }

	private:
		static const DWORD c_salt = 16, c_nonce = 12, c_tag = 16, c_head = 4 + c_nonce + c_tag;

		static size_t Length(const unsigned char* record)
		{
			return (size_t)record[0] | ((size_t)record[1] << 8) | ((size_t)record[2] << 16) | ((size_t)record[3] << 24);
		}

		bool Derive(const std::wstring& password, const unsigned char* salt)
		{
			BCRYPT_ALG_HANDLE hmac = nullptr;
			unsigned char key[32];
			if (0 != BCryptOpenAlgorithmProvider(&hmac, BCRYPT_SHA256_ALGORITHM, nullptr, BCRYPT_ALG_HANDLE_HMAC_FLAG))
				return false;
			const bool ok = 0 == BCryptDeriveKeyPBKDF2(hmac, (PUCHAR)password.data(), (ULONG)(password.size() * sizeof(wchar_t)), (PUCHAR)salt, c_salt, 200000, key, sizeof(key), 0);
			BCryptCloseAlgorithmProvider(hmac, 0);
			if (!ok)
				return false;
			if (!m_aes && 0 != BCryptOpenAlgorithmProvider(&m_aes, BCRYPT_AES_ALGORITHM, nullptr, 0))
				return false;
			if (0 != BCryptSetProperty(m_aes, BCRYPT_CHAINING_MODE, (PUCHAR)BCRYPT_CHAIN_MODE_GCM, sizeof(BCRYPT_CHAIN_MODE_GCM), 0))
				return false;
			if (m_key)
				BCryptDestroyKey(m_key);
			m_key = nullptr;
			const bool made = 0 == BCryptGenerateSymmetricKey(m_aes, &m_key, nullptr, 0, key, sizeof(key), 0);
			SecureZeroMemory(key, sizeof(key));
			return made;
		}

		// kind goes into the signature, so one sealed file can't be put in the place of another
		bool Pack(const void* data, size_t size, unsigned char kind, Bytes& out)
		{
			if (size > 0x7FFFFF00)
				return false;
			out.assign(c_head + size, 0);
			for (int i = 0; i < 4; i++)
				out[i] = (unsigned char)(size >> (8 * i));
			if (0 != BCryptGenRandom(nullptr, out.data() + 4, c_nonce, BCRYPT_USE_SYSTEM_PREFERRED_RNG))
				return false;
			BCRYPT_AUTHENTICATED_CIPHER_MODE_INFO info;
			Fill(info, out.data() + 4, kind, out.data() + 4 + c_nonce);
			ULONG done = 0;
			return 0 == BCryptEncrypt(m_key, (PUCHAR)data, (ULONG)size, &info, nullptr, 0, out.data() + c_head, (ULONG)size, &done, 0) && done == size;
		}

		bool Unpack(const unsigned char* record, size_t size, unsigned char kind, Bytes& out)
		{
			if (size < c_head || Length(record) != size - c_head)
				return false;
			out.assign(size - c_head, 0);
			Bytes nonce(record + 4, record + 4 + c_nonce), tag(record + 4 + c_nonce, record + c_head);
			BCRYPT_AUTHENTICATED_CIPHER_MODE_INFO info;
			Fill(info, nonce.data(), kind, tag.data());
			ULONG done = 0;
			unsigned char none = 0;
			return 0 == BCryptDecrypt(m_key, (PUCHAR)record + c_head, (ULONG)out.size(), &info, nullptr, 0, out.empty() ? &none : out.data(), (ULONG)out.size(), &done, 0) && done == out.size();
		}

		void Fill(BCRYPT_AUTHENTICATED_CIPHER_MODE_INFO& info, unsigned char* nonce, unsigned char kind, unsigned char* tag)
		{
			m_kind = kind;
			BCRYPT_INIT_AUTH_MODE_INFO(info);
			info.pbNonce = nonce;
			info.cbNonce = c_nonce;
			info.pbAuthData = &m_kind;
			info.cbAuthData = 1;
			info.pbTag = tag;
			info.cbTag = c_tag;
		}

		BCRYPT_ALG_HANDLE m_aes = nullptr;
		BCRYPT_KEY_HANDLE m_key = nullptr;
		unsigned char m_kind = 0;
		Bytes m_head;
		std::wstring m_folder;
	};

	// The keys of the documents that this process shows, by folder
	inline std::map<std::wstring, std::shared_ptr<CKey>>& Keys()
	{
		static std::map<std::wstring, std::shared_ptr<CKey>> keys;
		return keys;
	}
	inline std::mutex& Guard()
	{
		static std::mutex guard;
		return guard;
	}
	inline std::wstring Name(const std::wstring& folder)
	{
		std::wstring name = folder;
		for (wchar_t& c : name)
			c = L'\\' == c ? L'/' : c;
		while (!name.empty() && L'/' == name.back())
			name.pop_back();
		return name;
	}

	// The key of an open document, or nothing when its working files are readable
	inline std::shared_ptr<CKey> Find(const std::wstring& folder)
	{
		std::lock_guard<std::mutex> lock(Guard());
		const auto i = Keys().find(Name(folder));
		return Keys().end() == i ? nullptr : i->second;
	}

	// From now on the working files of this document are sealed with this password. An empty password ends that. When
	// something goes wrong they stay readable: losing what was typed would be worse.
	inline bool Start(const std::wstring& folder, const std::wstring& password)
	{
		const std::shared_ptr<CKey> old = Find(folder);
		if (old && !old->Unseal())
			return false;
		DeleteFileW(KeyFile(folder).c_str());
		std::shared_ptr<CKey> key;
		bool ok = true;
		if (!password.empty())
		{
			key = std::make_shared<CKey>();
			ok = key->Create(Name(folder), password) && key->Seal();
			if (!ok)
				DeleteFileW(KeyFile(folder).c_str());
		}
		if (!key || !ok)
		{
			DeleteFileW(BodyFile(folder).c_str());
			DeleteFileW(ChangesFile(folder).c_str());
		}
		std::lock_guard<std::mutex> lock(Guard());
		if (key && ok)
			Keys()[Name(folder)] = key;
		else
			Keys().erase(Name(folder));
		return ok;
	}

	// The password is known when a document is being opened, but its working files are still to be read then
	inline std::map<std::wstring, std::wstring>& Waiting()
	{
		static std::map<std::wstring, std::wstring> waiting;
		return waiting;
	}
	inline void StartLater(const std::wstring& folder, const std::wstring& password)
	{
		std::lock_guard<std::mutex> lock(Guard());
		if (password.empty())
			Waiting().erase(Name(folder));
		else
			Waiting()[Name(folder)] = password;
	}
	inline void StartNow(const std::wstring& folder)
	{
		std::wstring password;
		{
			std::lock_guard<std::mutex> lock(Guard());
			const auto i = Waiting().find(Name(folder));
			if (Waiting().end() == i)
				return;
			password = i->second;
			Waiting().erase(i);
		}
		Start(folder, password);
	}

	// For the converter: readable working files, whichever of the passwords they were sealed with. Call Close after it.
	inline bool OpenFor(const std::wstring& folder, const std::vector<std::wstring>& passwords)
	{
		for (size_t i = passwords.size(); i-- > 0;)
		{
			CKey key;
			if (!passwords[i].empty() && key.Open(Name(folder), passwords[i]))
				return key.Unseal();
		}
		return false;
	}
	inline void Close(const std::wstring& folder)
	{
		if (IsSealed(folder))
			WipePlain(Name(folder));
	}
}

#endif // _WIN32

#endif // RBV_SECRETFILE_H
