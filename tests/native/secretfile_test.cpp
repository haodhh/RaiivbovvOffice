// SPDX-License-Identifier: AGPL-3.0-only
// Gọi secretfile.h từ dòng lệnh, để tests/test_secretfile.py thử như ứng dụng dùng nó. Chữ vào ra là UTF-8.
//   secretfile_test start <thư mục> <mật khẩu>            niêm phong tệp làm việc; sau đó mỗi dòng nhận vào là một lệnh:
//        add <chữ> | cut <số byte giữ lại> | read | password <mật khẩu mới, để trống là bỏ> | quit
//   secretfile_test open <thư mục> <mật khẩu> [mật khẩu khác ...]     mở niêm phong cho bộ chuyển: in 1 hoặc 0
//   secretfile_test close <thư mục>                       bộ chuyển xong: xóa các bản đọc được
#include "../../brand/files/desktop-sdk/ChromiumBasedEditors/lib/src/secretfile.h"

#include <cstdio>
#include <iostream>
#include <string>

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
	if (L"open" == what && argc >= 4)
	{
		printf("%d\n", NSSecretFile::OpenFor(argv[2], std::vector<std::wstring>(argv + 3, argv + argc)) ? 1 : 0);
		return 0;
	}
	if (L"close" == what && 3 == argc)
	{
		NSSecretFile::Close(argv[2]);
		return 0;
	}
	if (L"start" != what || 4 != argc)
		return 2;

	const std::wstring folder = argv[2];
	NSSecretFile::StartLater(folder + L"\\", argv[3]);
	NSSecretFile::StartNow(folder);
	printf("%d\n", NSSecretFile::Find(folder) ? 1 : 0);
	fflush(stdout);
	for (std::string line; std::getline(std::cin, line);)
	{
		if (!line.empty() && '\r' == line.back())
			line.pop_back();
		const size_t gap = line.find(' ');
		const std::string order = line.substr(0, gap), rest = std::string::npos == gap ? "" : line.substr(gap + 1);
		const std::shared_ptr<NSSecretFile::CKey> key = NSSecretFile::Find(folder);
		std::string text;
		if ("quit" == order)
			return 0;
		if ("password" == order)
			printf("%d\n", NSSecretFile::Start(folder, Wide(rest)) ? 1 : 0);
		else if (!key)
			printf("không niêm phong\n");
		else if ("add" == order)
			printf("%d\n", key->AddChanges(rest) ? 1 : 0);
		else if ("read" == order)
			printf("%s\n", key->ReadChanges(text) ? text.c_str() : "hỏng");
		else if ("cut" == order)
			printf("%d\n", key->ReadChanges(text) && key->ReplaceChanges(text.substr(0, (size_t)std::stoul(rest))) ? 1 : 0);
		fflush(stdout);
	}
	return 0;
}
