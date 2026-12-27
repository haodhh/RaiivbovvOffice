// SPDX-License-Identifier: AGPL-3.0-only
// Gọi drafts.h từ dòng lệnh, để tests/test_drafts.py thử nó. Mọi mốc giờ là mili giây từ 1970.
//   drafts_test written <thư mục>              lần ghi cuối của bản nháp, 0 khi không có tệp nào
//   drafts_test listed <thư mục> <giờ>         ghi nhận bản nháp được hiện ra lúc đó, in 1 khi được
//   drafts_test over <thư mục> <ngày> <giờ>    in 1 khi được dọn
//   drafts_test days <chữ>                     số ngày đọc từ thiết lập
//   drafts_test date <giờ>                     ngày giờ như trong danh sách
//   drafts_test recycle <thư mục>              đưa vào Thùng rác, in 1 khi được
#include "../../brand/files/desktop-sdk/ChromiumBasedEditors/lib/src/drafts.h"

#include <cstdio>
#include <string>

static const NSDrafts::Time c_n1970 = 116444736000000000ULL;
static NSDrafts::Time FromMs(const wchar_t* text) { return static_cast<NSDrafts::Time>(_wtoi64(text)) * 10000 + c_n1970; }

int wmain(int argc, wchar_t** argv)
{
	const std::wstring what = argc > 1 ? argv[1] : L"";
	if (L"written" == what && 3 == argc)
	{
		const NSDrafts::Time time = NSDrafts::GetWritten(argv[2]);
		printf("%llu\n", time ? (time - c_n1970) / 10000 : 0ULL);
		return 0;
	}
	if (L"listed" == what && 4 == argc)
	{
		printf("%d\n", NSDrafts::Listed(argv[2], FromMs(argv[3])) ? 1 : 0);
		return 0;
	}
	if (L"over" == what && 5 == argc)
	{
		printf("%d\n", NSDrafts::IsOver(argv[2], _wtoi(argv[3]), FromMs(argv[4])) ? 1 : 0);
		return 0;
	}
	if (L"days" == what && 3 == argc)
	{
		std::string text;
		for (const wchar_t* c = argv[2]; *c; ++c)
			text += static_cast<char>(*c < 128 ? *c : '?');
		printf("%d\n", NSDrafts::GetDays(text));
		return 0;
	}
	if (L"date" == what && 3 == argc)
	{
		printf("%ls\n", NSDrafts::GetDate(FromMs(argv[2])).c_str());
		return 0;
	}
	if (L"recycle" == what && 3 == argc)
	{
		printf("%d\n", NSDrafts::Recycle(argv[2]) ? 1 : 0);
		return 0;
	}
	return 2;
}
