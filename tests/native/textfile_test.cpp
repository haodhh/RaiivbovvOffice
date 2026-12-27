// SPDX-License-Identifier: AGPL-3.0-only
// Gọi textfile.h từ dòng lệnh, để tests/test_textfile.py thử nó.
//   textfile_test options <tệp UTF-8 chứa lựa chọn JSON> [tab|semicolon|comma [tài liệu sắp bị thay]]   in phần gửi cho bộ chuyển đổi
//   textfile_test json <tệp UTF-8 chứa lựa chọn JSON>                      in lựa chọn sau khi báo đây là tệp chữ
//   textfile_test keep <bản mới> <tài liệu đang có>                        sửa bản mới cho giống dạng của tài liệu, in 1 khi được
#include "../../brand/files/desktop-sdk/ChromiumBasedEditors/lib/src/textfile.h"

#include <cstdio>
#include <string>

static std::string Utf8(const std::wstring& text)
{
	const int size = WideCharToMultiByte(CP_UTF8, 0, text.c_str(), (int)text.length(), nullptr, 0, nullptr, nullptr);
	std::string out((size_t)size, '\0');
	if (size > 0)
		WideCharToMultiByte(CP_UTF8, 0, text.c_str(), (int)text.length(), &out[0], size, nullptr, nullptr);
	return out;
}

static std::wstring Wide(const std::string& text)
{
	const int size = MultiByteToWideChar(CP_UTF8, 0, text.c_str(), (int)text.length(), nullptr, 0);
	std::wstring out((size_t)size, L'\0');
	if (size > 0)
		MultiByteToWideChar(CP_UTF8, 0, text.c_str(), (int)text.length(), &out[0], size);
	return out;
}

int wmain(int argc, wchar_t** argv)
{
	const std::wstring what = argc > 1 ? argv[1] : L"";
	std::string json;
	if ((L"options" == what || L"json" == what) && argc >= 3)
	{
		NSTextFile::Read(argv[2], 1 << 20, json);
		const std::wstring kind = argc > 3 ? argv[3] : L"";
		const std::wstring out = L"json" == what ? NSTextFile::SetTextFile(Wide(json)) : NSTextFile::GetOptions(Wide(json), L"tab" == kind, L"semicolon" == kind, argc > 4 ? argv[4] : L"");
		printf("%s\n", Utf8(out).c_str());
		return 0;
	}
	if (L"keep" == what && 4 == argc)
	{
		printf("%d\n", NSTextFile::KeepForm(argv[2], argv[3]) ? 1 : 0);
		return 0;
	}
	return 2;
}
