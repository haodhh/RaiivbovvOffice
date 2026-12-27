#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Sổ kết quả của một lượt thử, chấm theo danh mục cố định trong catalog.json.

    python tests/m0/report.py plan <bộ thử> <hồ sơ> [--only xlsx,docx] [--method telex|vni]
    python tests/m0/report.py judge <thư mục kết quả>

Bộ thử: app (run_app.mjs), convert (convert_smoke.py), pdf (pdf_matrix.mjs), new (new_documents.mjs),
readers (libreoffice_check.py), start (start_places.mjs), network (network.mjs), save (save_faults.mjs),
recover (recover.mjs), untrusted (untrusted.mjs).
Hồ sơ:
    smoke          chạy được trên máy CI không có WPS, không dùng để nghiệm thu
    qualification  nghiệm thu, thiếu một mục cũng không đạt
    selection      chỉ chạy phần được chọn bằng --only, để chẩn đoán
    real-keys      chỉ gõ, bằng bộ gõ thật trên máy

Trạng thái: PASS đúng; FAIL đã chạy và sai; SKIP bỏ theo hồ sơ đã công bố; BLOCKED thiếu điều kiện để kết luận;
N/A không áp dụng, phải kèm lý do. Mục phải có mà không có kết quả thì thành BLOCKED.
Mã thoát: 0 đủ và đúng, 1 có mục sai, 2 gọi sai lệnh hoặc sổ hỏng, 3 thiếu hoặc vướng mục phải có.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

CATALOG = json.loads((Path(__file__).with_name("catalog.json")).read_text(encoding="utf-8"))
STATUS = {"PASS": "ĐẠT", "FAIL": "SAI", "SKIP": "BỎ", "BLOCKED": "VƯỚNG", "N/A": "KHÔNG ÁP DỤNG"}
PROFILES = ("smoke", "qualification", "selection", "real-keys")
SUITES = ("app", "convert", "pdf", "new", "readers", "start", "network", "save", "recover", "untrusted")
KINDS = tuple(CATALOG["samples"])


class Broken(Exception):
    """Sổ hoặc lời gọi không dùng được, khác với một mục bị sai."""


def plan(suite, profile, only=(), method=None):
    """Danh mục của một lượt: mã -> {need, title, skip, total, most, issue}.

    need: must phải đạt; if-present bỏ được khi máy thiếu, có chạy thì phải đạt; known đã biết là sai, ghi lại và
    dẫn tới việc đang theo dõi; skip không thuộc lượt này.
    """
    if suite not in SUITES or profile not in PROFILES:
        raise Broken(f"không có bộ thử {suite!r} hoặc hồ sơ {profile!r}")
    only = tuple(only)
    if set(only) - set(KINDS):
        raise Broken("--only chỉ nhận " + ", ".join(KINDS))
    if bool(only) != (profile == "selection") and profile != "real-keys":
        raise Broken("--only đi cùng hồ sơ selection, và hồ sơ selection phải có --only")
    if (profile == "real-keys") != (method is not None) or (method and method not in CATALOG["methods"]):
        raise Broken("hồ sơ real-keys cần đúng một kiểu gõ: " + ", ".join(CATALOG["methods"]))
    if profile == "real-keys" and suite != "app":
        raise Broken("hồ sơ real-keys chỉ dùng cho bộ thử app")
    if only and suite not in ("app", "convert"):
        raise Broken(f"bộ thử {suite} luôn chạy đủ")
    out = {}

    def add(key, title, need="must", why=None, **more):
        out[key] = {"need": "skip" if why else need, "title": title, **({"skip": why} if why else {}), **more}

    def picked(kind):
        return "không nằm trong phần được chọn" if only and kind not in only else None

    if suite == "readers":
        for kind, targets in CATALOG["conversions"].items():
            for target in targets:
                if target != "pdf":
                    add(f"readers.{kind}.{target}", f"LibreOffice đọc {CATALOG['samples'][kind]} đã đổi sang {target.upper()}", kind=kind, target=target)
        for m in CATALOG["methods"]:
            for kind in CATALOG["conversions"]:
                add(f"readers.typed.{m}.{kind}", f"LibreOffice đọc tệp {kind} đã gõ {m} và lưu", kind=kind, method=m)
        return out
    add(f"{suite}.source", "biết rõ gói đang thử: commit, mã kiểm tra, khớp từng tệp", need="must" if profile in ("qualification", "real-keys") else "if-present")
    if suite == "convert":
        for kind, targets in CATALOG["conversions"].items():
            for target in targets:
                add(f"convert.{kind}.{target}", f"{CATALOG['samples'][kind]} sang {target.upper()}", why=picked(kind), kind=kind, target=target)
        return out

    if suite == "pdf":
        m = CATALOG["pdf_matrix"]
        add("pdf.start", "cửa sổ mở ra")
        add("pdf.control", "tệp mẫu chưa chèn chữ phải bị chấm là sai")
        for size in m["windows"]:
            for k in CATALOG["methods"]:
                for n in range(1, m["times"] + 1):
                    add(f"pdf.{size}.{k}.{n}", f"chèn 20 câu {k} vào PDF, cửa sổ {size}, lần {n}", window=size, method=k, folded=False, total=CATALOG["sentences"])
                add(f"pdf.{size}.{k}.folded", f"như trên, thanh công cụ thu gọn, {k}, {size}", window=size, method=k, folded=True, total=CATALOG["sentences"])
        add("pdf.close", "đóng bằng nút X, không sót tiến trình")
        return out

    if suite == "new":
        add("new.language", "giao diện lần đầu mở là tiếng Việt, hoặc theo Windows khi Windows không dùng tiếng Anh")
        for n in (1, 2):
            for kind in ("docx", "xlsx", "pptx"):
                add(f"new.{n}.{kind}", f"tài liệu {kind} mới, lần mở ứng dụng thứ {n}: ngôn ngữ, khổ giấy, phông, đơn vị", kind=kind, turn=n)
        add("new.cs.language", "chọn tiếng Séc thì lần mở sau giao diện là tiếng Séc")
        for kind in ("docx", "xlsx", "pptx"):
            add(f"new.cs.{kind}", f"tài liệu {kind} mới khi giao diện là tiếng Séc: ngôn ngữ, khổ giấy, đơn vị theo tiếng Séc", kind=kind)
        add("new.options", "tham số gỡ lỗi của lượt trước không bị lưu lại")
        add("new.close", "đóng bằng nút X, không sót tiến trình")
        return out

    if suite == "start":
        for way, name in (("cli", "dòng lệnh"), ("explorer", "Explorer")):
            for place, where in (("plain", "thư mục thường"), ("unicode", "đường dẫn tiếng Việt có dấu cách"), ("readonly", "thư mục chỉ đọc")):
                # Bản ZIP không đăng ký với Windows nên không mở được từ Explorer theo loại tệp
                add(f"start.{way}.{place}", f"mở tài liệu từ {name} ở {where}, không để lại tệp lạ", need="must" if way == "cli" else "if-present", way=way, place=place)
        add("start.program", "thư mục chương trình không có tệp nhật ký mới")
        add("start.close", "đóng bằng nút X, không sót tiến trình")
        return out

    if suite == "save":
        times = CATALOG["save_rounds"]
        for fault, what, rare in (("write", "lệnh ghi thất bại giữa chừng", False), ("converter", "bộ chuyển bị tắt giữa chừng", False), ("folder", "thư mục không cho tạo tệp", False),
                                  ("crash", "ứng dụng bị tắt ngang lúc đang lưu", False), ("full", "ổ đĩa đầy", True), ("gone", "ổ đĩa bị rút lúc đang lưu", True)):
            for kind in KINDS:
                # Ổ đĩa thử cần quyền quản trị, nên chỉ hồ sơ nghiệm thu mới bắt buộc
                add(f"save.{fault}.{kind}", f"{what}, {kind}, {times} lượt: còn trọn bản cũ hoặc bản mới, ứng dụng nói đúng", need="if-present" if rare and profile != "qualification" else "must", kind=kind, fault=fault, total=times)
        for kind in KINDS:
            add(f"save.closing.{kind}", f"lưu hỏng khi đang đóng, {kind}, 3 lượt: tài liệu ở lại, còn báo chưa lưu, hết sự cố thì lưu được", kind=kind, total=3)
        add("save.changed", "tệp bị nơi khác sửa trong lúc ổ vắng mặt: báo trước, giữ cả hai bản", need="must" if profile == "qualification" else "if-present")
        add("save.temporary", "không để lại tệp tạm nào trong thư mục tạm của Windows")
        add("save.close", "đóng bằng nút X, không sót tiến trình")
        return out

    if suite == "untrusted":
        strange = CATALOG["untrusted"]
        add("untrusted.control", "máy chủ thử thấy yêu cầu đối chứng do chính ứng dụng gửi")
        for f in strange["remote"]:
            add(f"untrusted.{f}", f"mở {f}: không tự lấy gì từ nơi khác, không tự chạy gì", file=f)
        add("untrusted.control.share", "máy thử thấy được khi có chương trình mở thư mục mạng")
        for f in strange["share"]:
            add(f"untrusted.{f}", f"mở {f}: không tự mở thư mục mạng nào, nên không gửi tên đăng nhập của Windows đi đâu", file=f)
        for f in strange["macro"]:
            add(f"untrusted.{f}", f"mở {f}: macro không tự chạy khi chưa được phép", file=f)
        for f in strange["broken"]:
            add(f"untrusted.{f}", f"mở {f}: mở được hoặc báo lỗi trong {strange['seconds']} giây, bộ chuyển không quá {strange['memory_mb']} MB, tài liệu khác vẫn soạn được", file=f)
        add("untrusted.wrong", "sai mật khẩu ba lần rồi thôi: tệp nguồn nguyên vẹn, không lộ nội dung")
        add("untrusted.keep", "sửa và lưu tệp có mật khẩu: vẫn cần đúng mật khẩu đó để mở")
        add("untrusted.close", "đóng bằng nút X, không sót tiến trình")
        return out

    if suite == "recover":
        most = CATALOG["recover_seconds"]
        # Số giây là tuổi của thay đổi cũ nhất bị mất, tính tới lúc tắt thật. Không mất gì thì là 0, dù tài liệu để yên bao lâu. recovered.mjs
        add("recover.list", "tắt ngang với năm tài liệu đang mở: danh sách khôi phục có đủ năm, bản mới nhất đứng đầu")
        add("recover.told", "danh sách khôi phục nói mỗi bản là của tài liệu ở thư mục nào, đổi lần cuối lúc nào, và giữ bao lâu")
        for kind in KINDS:
            add(f"recover.{kind}", f"khôi phục {kind} đang sửa dở: không mất thay đổi nào cũ hơn {most} giây, không mất gì ở giữa", kind=kind, most=most)
        add("recover.new", f"khôi phục tài liệu mới chưa đặt tên: không mất thay đổi nào cũ hơn {most} giây, không mất gì ở giữa", most=most)
        add("recover.long", f"gõ liền {most + 15} giây không nghỉ rồi tắt ngang: không mất thay đổi nào cũ hơn {most} giây", most=most)
        steady = CATALOG["recover_steady"]
        for kind in KINDS[1:]:
            add(f"recover.steady.{kind}", f"gõ liền {steady['typing']} giây vào {kind} rồi tắt ngang: không mất thay đổi nào cũ hơn {steady['lost']} giây", kind=kind, most=steady["lost"])
        add("recover.original", "tệp gốc giữ nguyên từng byte cho tới khi người dùng lưu")
        add("recover.done", "tài liệu đã khôi phục và lưu thì rời danh sách")
        add("recover.own", "mở tài liệu khi còn bản nháp cũ của tài liệu khác: không bao giờ nhận nhầm bản nháp đó")
        add("recover.old", "dọn bản nháp: chỉ bản đã hiện ra quá số ngày người dùng chọn bị xóa; bản chưa hiện lần nào và bản còn hạn giữ nguyên từng byte")
        add("recover.keep", "chọn giữ bản nháp cho tới khi tự xóa: bản cũ đến mấy cũng còn")
        add("recover.remove", "bỏ một bản nháp khỏi danh sách trong lúc đang khôi phục bản khác: chỉ bản đó đi, bản đang mở lưu ra còn đủ chữ")
        add("recover.traces", "công cụ tìm chữ rõ thấy đủ mẫu đối chứng, kể cả trong gói nén")
        add("recover.secret", "tài liệu có mật khẩu bị tắt ngang: không còn chữ đọc được nào của nó trong thư mục khôi phục, dữ liệu ứng dụng, thư mục tạm, cạnh tài liệu")
        add("recover.unlock", "khôi phục tài liệu có mật khẩu: hỏi mật khẩu, sai thì không mở, đúng thì đủ chữ và lưu ra vẫn có mật khẩu")
        add("recover.close", "đóng bằng nút X, không sót tiến trình")
        return out

    if suite == "network":
        add("network.trace", "nguồn đo của Windows thấy yêu cầu đối chứng do chính ứng dụng gửi")
        add("network.outside", "nguồn đo thấy cả dữ liệu ra ngoài khi cố ý gửi")
        for key, when in (("new.start", "hồ sơ mới, 90 giây đầu"), ("new.tour", "đi qua các mục của trang chủ"), ("new.work", "mở, gõ, lưu và in đủ bốn loại"),
                          ("new.idle", "để yên với một tài liệu đang mở"), ("old.start", "hồ sơ cũ, 90 giây đầu")):
            add(f"network.{key}", f"không gửi gì ra ngoài: {when}")
        add("network.browser", "nhật ký của Chromium ở lượt hồ sơ cũ cũng không có gì ra ngoài")
        for kind in KINDS:
            add(f"network.print.{kind}", f"in {kind} ra PDF bằng máy in có sẵn của Windows", need="must" if profile == "qualification" else "if-present", kind=kind)
        add("network.lan", "không dò thiết bị trong mạng nội bộ, kể cả khi tường lửa có quy tắc cho ứng dụng")
        add("network.block", "chặn mạng của ứng dụng có tác dụng")
        add("network.offline.start", "không có mạng: ứng dụng mở bình thường")
        for kind in KINDS:
            add(f"network.offline.{kind}", f"không có mạng: tạo, gõ, lưu, mở lại {kind}", kind=kind)
        add("network.close", "đóng bằng nút X, không sót tiến trình")
        return out

    typing_only = "hồ sơ này chỉ thử gõ bằng bộ gõ thật" if profile == "real-keys" else None
    add("app.start", "cửa sổ mở ra")
    for m in CATALOG["methods"]:
        other = f"lượt này gõ kiểu {method}" if method and m != method else None
        for kind in KINDS:
            why = other or picked(kind)
            add(f"app.type.{m}.{kind}", f"gõ 20 câu {m} vào {CATALOG['samples'][kind]}", why=why, kind=kind, method=m, total=CATALOG["sentences"])
            add(f"app.dash.{m}.{kind}", f"giữ nguyên dấu gạch đã gõ, {m} {kind}", need="known", why=why, kind=kind, method=m, issue="B12")
            if kind == "xlsx":
                add(f"app.cells.{m}.{kind}", f"13 ô liền nhau, {m}", why=why, kind=kind, method=m, total=CATALOG["cells"])
    add("app.close", "đóng bằng nút X, không sót tiến trình")
    add("app.stray", "không bỏ lại tệp trong thư mục đang mở và thư mục chương trình")
    add("app.network", "không có yêu cầu nào ra ngoài", why=typing_only)
    for m in CATALOG["methods"]:
        for kind in KINDS:
            who = "Windows" if kind == "pdf" else "WPS"
            add(f"app.reopen.{m}.{kind}", f"{who} mở lại tệp {kind} đã gõ {m}", why=typing_only or picked(kind), kind=kind, method=m,
                need="if-present" if who == "WPS" and profile != "qualification" else "must")
    return out


def judge(data):
    """Chấm một sổ. Trả về (sổ đã điền đủ mục, mã thoát). Sổ sai cấu trúc thì ném Broken."""
    if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("cases"), list):
        raise Broken("results.json sai cấu trúc")
    wanted = plan(data.get("suite"), data.get("profile"), data.get("only") or (), data.get("method"))
    seen, problems = {}, []
    for c in data["cases"]:
        key, status = c.get("id"), c.get("status")
        if key in seen:
            raise Broken(f"trùng mã {key}")
        if key not in wanted:
            raise Broken(f"mã {key} không có trong danh mục")
        if status not in STATUS:
            raise Broken(f"{key}: trạng thái lạ {status!r}")
        if status not in ("PASS", "FAIL") and not c.get("reason"):
            raise Broken(f"{key}: {status} phải có lý do")
        seen[key] = c
    if not data["cases"]:
        problems.append("sổ rỗng, không có phép thử nào chạy")
    if not data.get("finished"):
        problems.append("trình thử dừng giữa chừng" + (f": {data['error']}" if data.get("error") else ""))
    cases, failed, missing = [], 0, 0
    for key, item in wanted.items():
        c = dict(seen.get(key) or ({"id": key, "status": "SKIP", "reason": item["skip"]} if item["need"] == "skip"
                                   else {"id": key, "status": "BLOCKED", "reason": "không có kết quả"}))
        total = item.get("total")
        if c["status"] == "PASS" and total is not None and (c.get("expected"), c.get("actual")) != (total, total):
            c.update(status="BLOCKED", reason=f"ghi là đạt nhưng số đếm không phải {total}/{total}")
        most, actual = item.get("most"), c.get("actual")
        if c["status"] == "PASS" and most is not None and not (c.get("expected") == most and isinstance(actual, (int, float)) and 0 <= actual <= most):
            c.update(status="BLOCKED", reason=f"ghi là đạt nhưng số đo {actual} không nằm trong mức {most}")
        if item["need"] == "skip" and c["status"] != "SKIP":
            raise Broken(f"{key} không thuộc lượt này mà vẫn có kết quả")
        need = item["need"]
        c["required"] = need == "must" or (need == "if-present" and c["status"] != "SKIP")
        c["title"] = item["title"]
        if need == "known":
            c["issue"] = item["issue"]
        cases.append(c)
        if c["required"] and c["status"] != "PASS":
            failed += c["status"] == "FAIL"
            missing += c["status"] != "FAIL"
    if not any(c["required"] for c in cases):
        problems.append("không có mục nào phải có")
    code = 1 if failed else 3 if missing or problems else 0
    counts = {s: sum(c["status"] == s for c in cases) for s in STATUS}
    known = [c["id"] for c in cases if c.get("issue") and c["status"] == "FAIL"]
    done = dict(data, cases=cases, verdict={
        "ok": code == 0, "accepted": code == 0 and data["profile"] in ("qualification", "real-keys") and not data.get("only"),
        "failed": failed, "missing": missing, "counts": counts, "known": known, "problems": problems,
        "judged": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    return done, code


def headline(v, profile):
    head = "Tất cả đạt" if v["ok"] else ", ".join(filter(None, [f"{v['failed']} mục SAI" * bool(v["failed"]),
                                                              f"{v['missing']} mục thiếu hoặc vướng" * bool(v["missing"]), *v["problems"]]))
    if v["ok"] and not v["accepted"]:
        head += f" trong phạm vi hồ sơ {profile}, không dùng để nghiệm thu"
    if v["known"]:
        head += f"; {len(v['known'])} mục đã biết là sai, không tính ở đây"
    return head


def summary(done):
    v = done["verdict"]
    lines = [f"# {done['suite']} · {done['profile']}", "", headline(v, done["profile"]), "",
             "| Mục | Kết quả | Cần | Thấy | Ghi chú |", "|---|---|---|---|---|"]

    def cell(x):
        return ("" if x is None else str(x)).replace("|", "\\|").replace("\n", " ")
    for c in done["cases"]:
        note = c.get("reason") or ""
        if c.get("issue"):
            note = f"{note} (theo dõi ở {c['issue']})".strip() if c["status"] != "PASS" else note
        lines.append(f"| `{c['id']}` {cell(c['title'])} | {STATUS[c['status']]}{'' if c['required'] else ' (không bắt buộc)'} | {cell(c.get('expected'))} | {cell(c.get('actual'))} | {cell(note)} |")
    return "\n".join(lines) + "\n"


class Report:
    """Sổ của một lượt đang chạy. Ghi ra đĩa sau mỗi mục, nên dừng giữa chừng vẫn còn kết quả."""

    def __init__(self, out, suite, profile, only=(), method=None):
        self.plan = plan(suite, profile, only, method)
        self.path = Path(out) / "results.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = {"schema": 1, "suite": suite, "profile": profile, "only": list(only), "method": method, "manifest": "manifest.json",
                     "started": datetime.now(timezone.utc).isoformat(timespec="seconds"), "finished": None, "cases": []}
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    def add(self, key, status, **detail):
        if key not in self.plan or any(c["id"] == key for c in self.data["cases"]):
            raise Broken(f"mã {key} lạ hoặc đã ghi rồi")
        self.data["cases"].append({"id": key, "status": status, **{k: v for k, v in detail.items() if v is not None}})
        self.save()

    def finish(self, error=None):
        if error:
            self.data["error"] = error
        else:
            self.data["finished"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.save()
        return conclude(self.path.parent)


def conclude(folder):
    """Chấm results.json trong một thư mục, ghi lại sổ đầy đủ và summary.md. Trả về (sổ, mã thoát)."""
    path = Path(folder) / "results.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Broken(f"không đọc được {path.name}: {e}")
    done, code = judge(data)
    path.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    path.with_name("summary.md").write_text(summary(done), encoding="utf-8")
    return done, code


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="in danh mục của một lượt dưới dạng JSON")
    p.add_argument("suite", choices=SUITES)
    p.add_argument("profile", choices=PROFILES)
    p.add_argument("--only", default="")
    p.add_argument("--method")
    j = sub.add_parser("judge", help="chấm results.json trong một thư mục")
    j.add_argument("folder", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "plan":
        print(json.dumps(plan(a.suite, a.profile, [k for k in a.only.split(",") if k], a.method), ensure_ascii=False))
        return 0
    done, code = conclude(a.folder)
    print(headline(done["verdict"], done["profile"]))
    return code


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except Broken as e:
        print(f"sổ hỏng: {e}")
        sys.exit(2)
