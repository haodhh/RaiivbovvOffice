# SPDX-License-Identifier: AGPL-3.0-only
"""Bộ tệp mẫu có đáp án. Mỗi trình dựng tự ghi những gì nó đưa vào tệp; đáp án không lấy từ việc đọc lại tệp."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "brand"))
