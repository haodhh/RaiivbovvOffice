#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# Lấy mã Euro-Office đúng commit ghi trong brand/brand.json vào một thư mục trống.
#
#   tools/fetch_upstream.sh <thư mục> [--light]
#
# --light chỉ lấy các thành phần mà công cụ thương hiệu chạm tới, đủ để kiểm tra
# bản vá. Trên Windows nên dùng đường dẫn ngắn (ví dụ /d/u): tên tệp trong gói rất dài.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
dest="${1:?cần thư mục đích}"
commit="$(sed -n 's/.*"upstream_commit": *"\([0-9a-f]\{40\}\)".*/\1/p' "$here/brand/brand.json")"
[ -n "$commit" ] || { echo "brand.json không có upstream_commit" >&2; exit 1; }
if [ -e "$dest" ] && [ -n "$(ls -A "$dest")" ]; then echo "$dest không trống" >&2; exit 1; fi

retry() {
    local n
    for n in 1 2 3; do
        "$@" && return 0
        echo "Lần $n không được: $*" >&2
        sleep $((n * 10))
    done
    return 1
}

mkdir -p "$dest"
cd "$dest"
git init -q .
git config core.longpaths true
git config advice.detachedHead false
git remote add origin https://github.com/Euro-Office/DesktopEditors.git
retry git fetch -q --depth 1 origin "$commit"
git checkout -q FETCH_HEAD
[ "$(git rev-parse HEAD)" = "$commit" ] || { echo "sai commit" >&2; exit 1; }
if [ "${2:-}" = "--light" ]; then
    retry git -c core.longpaths=true submodule update --init --depth 1 --jobs 4 -- desktop-apps desktop-sdk dictionaries document-templates sdkjs web-apps
else
    retry git -c core.longpaths=true submodule update --init --recursive --depth 1 --jobs 8
fi
git submodule status
