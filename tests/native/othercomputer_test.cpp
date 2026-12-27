// SPDX-License-Identifier: AGPL-3.0-only
// Mỗi dòng nhận vào là hai đường dẫn cách nhau bằng dấu |, trả lời 1 nếu mở đường dẫn đầu sẽ chạm tới máy khác với máy giữ đường dẫn sau.
// OtherComputer.h được test_othercomputer.py lấy ra từ các bản vá của lõi.
#include "OtherComputer.h"

#include <cstdio>
#include <iostream>
#include <string>

int main()
{
	std::string line;
	while (std::getline(std::cin, line))
	{
		if (!line.empty() && '\r' == line.back())
			line.pop_back();
		const size_t at = line.find('|');
		const std::wstring path(line.begin(), line.begin() + (std::ptrdiff_t)at), own(line.begin() + (std::ptrdiff_t)at + 1, line.end());
		printf("%d\n", NSSystemPath::IsOnAnotherComputer(path, own) ? 1 : 0);
	}
	return 0;
}
