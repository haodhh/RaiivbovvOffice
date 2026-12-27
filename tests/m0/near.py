# SPDX-License-Identifier: AGPL-3.0-only
"""So một số đọc được với đáp án, dùng chung cho mọi phép so bằng Python. Cùng quy tắc với differs() trong compare.mjs.

Không có ngưỡng theo tỷ lệ: ở số tiền hàng nghìn tỷ, một phần triệu đã là hàng triệu đồng.
"""
import math


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def near(want, got):
    """Số nguyên không được lệch tới một phần nghìn, số lẻ không quá một phần tỷ. Số lớn thì tới vài đơn vị cuối của số thực."""
    if not number(want):
        raise ValueError(f"đáp án không phải là số: {want!r}")
    if not number(got):
        return False
    whole, ulp = float(want).is_integer(), math.ulp(float(want))
    return abs(got - want) <= (max(1e-3, 4 * ulp) if whole else max(1e-9, 64 * ulp))
