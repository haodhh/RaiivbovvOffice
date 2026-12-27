// SPDX-License-Identifier: AGPL-3.0-only
// Gọi safesave.h từ dòng lệnh, để tests/test_safesave.py thử nó với ổ đầy, tệp bị giữ, thư mục cấm tạo tệp...
//   safesave_test put <bản mới> <tài liệu> [khóa]    khóa: giữ tài liệu như ứng dụng đang giữ trong lúc soạn
//   safesave_test complete <tệp>
//   safesave_test folders <thư mục> <số> [bắt đầu]   tạo từng ấy thư mục mới, in tên mỗi cái; bắt đầu dò từ số nào
//   safesave_test watch <tài liệu> [bản chép]        nhớ tài liệu, rồi mỗi dòng nhận vào thì trả lời 1 nếu nó đã bị nơi khác sửa; dòng "r" thì nhớ lại giờ trước đã
#include "../../brand/files/desktop-sdk/ChromiumBasedEditors/lib/src/safesave.h"

#include <cstdio>
#include <string>

static std::string Utf8(const std::wstring& text)
{
	const int size = WideCharToMultiByte(CP_UTF8, 0, text.c_str(), (int)text.length(), nullptr, 0, nullptr, nullptr);
	std::string out((size_t)size, '\0');
	if (size > 0)
		WideCharToMultiByte(CP_UTF8, 0, text.c_str(), (int)text.length(), &out[0], size, nullptr, nullptr);
	std::string escaped;
	for (char c : out)
		escaped += ('\\' == c || '"' == c) ? std::string("\\") + c : std::string(1, c);
	return escaped;
}

int wmain(int argc, wchar_t** argv)
{
	const std::wstring what = argc > 1 ? argv[1] : L"";
	if (L"complete" == what && 3 == argc)
	{
		printf("%d\n", NSSafeSave::IsComplete(argv[2]) ? 1 : 0);
		return 0;
	}
	if (L"folders" == what && argc >= 4)
	{
		for (int i = _wtoi(argv[3]); i > 0; --i)
			printf("%s\n", Utf8(argc > 4 ? NSSafeSave::NewFolder(argv[2], L"DE_", _wcstoui64(argv[4], nullptr, 10)) : NSSafeSave::NewFolder(argv[2], L"DE_")).c_str());
		return 0;
	}
	if (L"watch" == what && argc >= 3)
	{
		NSSafeSave::Look look = NSSafeSave::LookAt(argv[2], argc > 3 ? argv[3] : L"");
		printf("%s\n", !look.known ? "unknown" : look.summed ? "summed" : "known");
		fflush(stdout);
		for (int c = getchar(); EOF != c; c = getchar())
		{
			if ('r' == c)
				NSSafeSave::Renew(look, argv[2]);
			if ('\n' != c)
				continue;
			printf("%d\n", NSSafeSave::IsChanged(look, argv[2]) ? 1 : 0);
			fflush(stdout);
		}
		return 0;
	}
	if (L"put" != what || argc < 4)
		return 2;

	HANDLE held = INVALID_HANDLE_VALUE;
	bool wasHeld = false;
	const std::wstring target = argv[3];
	auto take = [&]() { held = CreateFileW(target.c_str(), GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr); wasHeld = INVALID_HANDLE_VALUE != held; };
	auto release = [&]() { if (INVALID_HANDLE_VALUE != held) CloseHandle(held); held = INVALID_HANDLE_VALUE; };
	const bool lock = argc > 4;
	if (lock)
		take();
	const bool before = wasHeld;
	const NSSafeSave::Result r = lock ? NSSafeSave::Put(argv[2], target, release, take) : NSSafeSave::Put(argv[2], target);
	const char* const names[] = { "Saved", "Untouched", "Restored", "Kept" };
	printf("{\"state\":\"%s\",\"error\":%lu,\"kept\":\"%s\",\"held_before\":%s,\"held_after\":%s}\n", names[(int)r.state], r.error, Utf8(r.kept).c_str(), before ? "true" : "false", INVALID_HANDLE_VALUE != held ? "true" : "false");
	release();
	return 0;
}
