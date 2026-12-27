# SPDX-License-Identifier: AGPL-3.0-only
"""Những chỗ trong mã gốc được thay bằng tên và địa chỉ của RaiivbovvOffice.

Mỗi quy tắc ghi rõ số lần phải tìm thấy. Mã gốc đổi khác đi thì công cụ dừng lại
thay vì bỏ sót trong im lặng. @ten@ được thay bằng giá trị trong brand/brand.json.
Dòng bản quyền của Ascensio System SIA và Euro-Office luôn được giữ nguyên.
"""
from collections import namedtuple

Rule = namedtuple("Rule", "path find repl count regex", defaults=(1, False))

APP = "desktop-apps/win-linux/"
SRC = APP + "src/"
PKG = "desktop-apps/package/"
START = "desktop-apps/common/loginpage/"
COPYRIGHT = "© Ascensio System SIA, Euro-Office contributors "


def version_h(path, description, product):
    return [
        Rule(path, 'VER_COMPANYNAME_STR         "Euro-Office\\0"', 'VER_COMPANYNAME_STR         "@name@\\0"'),
        Rule(path, COPYRIGHT, "© Ascensio System SIA, Euro-Office contributors, @name@ contributors "),
        Rule(path, 'VER_COMPANYDOMAIN_STR       "https://github.com/Euro-Office\\0"', 'VER_COMPANYDOMAIN_STR       "@repo@\\0"'),
        Rule(path, f'VER_FILEDESCRIPTION_STR     "{description}\\0"', 'VER_FILEDESCRIPTION_STR     "@name@\\0"'),
        Rule(path, f'VER_PRODUCTNAME_STR         "{product}\\0"', 'VER_PRODUCTNAME_STR         "@name@\\0"'),
    ]


RULES = [
    # --- định danh của ứng dụng trên Windows; phải khớp với branding.iss
    Rule(SRC + "defines.h", '#define APP_TITLE "Euro-Office"', '#define APP_TITLE "@name@"'),
    Rule(SRC + "defines.h", '"/Euro-Office/DesktopEditors"', '"/@registry_dir@/DesktopEditors"'),
    Rule(SRC + "defines.h", '# define APP_REG_NAME  "Euro-Office"', '# define APP_REG_NAME  "@name@"'),
    Rule(SRC + "defines.h", '# define REG_GROUP_KEY "Euro-Office"', '# define REG_GROUP_KEY "@registry_dir@"'),
    Rule(SRC + "defines.h", '# define REG_UNINST_KEY "Euro-Office Desktop Editors"', '# define REG_UNINST_KEY "@name@"'),
    Rule(SRC + "defines.h", '"EuroOffice-DesktopEditors"', '"@registry_dir@-DesktopEditors"'),
    Rule(SRC + "defines.h", '#define WINDOW_NAME "Euro-Office"', '#define WINDOW_NAME "@name@"'),
    Rule(SRC + "defines.h", 'L"EuroOfficeEditorsWindowClass"', 'L"@registry_dir@EditorsWindowClass"'),
    Rule(SRC + "defines.h", '"EuroOffice.Documents.5"', '"@app_user_model_id@"'),
    Rule(SRC + "defines.h", '"Euro-Office Editor"', '"@name@"'),
    Rule(SRC + "defines.h", '#define APP_PROTOCOL "oo-office"', '#define APP_PROTOCOL "@protocol@"'),
    Rule(SRC + "defines.h", '#define FILE_PREFIX "eurooffice_"', '#define FILE_PREFIX "@file_prefix@"'),
    # Ngôn ngữ khi người dùng, bộ cài và Windows đều không chọn thứ tiếng nào khác tiếng Anh
    Rule(SRC + "defines.h", '#define APP_DEFAULT_LOCALE "en-US"', '#define APP_DEFAULT_LOCALE "vi-VN"'),
    # --- địa chỉ
    Rule(SRC + "defines.h", '"https://github.com/Euro-Office"', '"@repo@"'),
    Rule(SRC + "defines.h", '"https://onlyoffice.com/registration.aspx?desktop=true"', '"@repo@"'),
    Rule(SRC + "defines.h", '"https://www.onlyoffice.com/en/download-desktop.aspx"', '"@repo@/releases"'),
    Rule(SRC + "defines.h", '"https://github.com/ONLYOFFICE/DesktopEditors/blob/master/CHANGELOG.md"', '"@repo@/releases"'),
    *version_h(SRC + "version.h", "Euro-Office Desktop Editors", "Euro-Office"),
    *version_h(APP + "extras/projicons/src/version.h", "Euro-Office Editors", "Euro-Office Editors"),
    *version_h(APP + "extras/update-daemon/src/version.h", "Euro-Office Update Service", "Euro-Office Update Service"),
    Rule(APP + "CMakeLists.txt", '"EuroOffice.Documents.5"', '"@app_user_model_id@"'),
    Rule(APP + "extras/projicons/ProjIcons.pro", "EuroOffice.Documents.5", "@app_user_model_id@"),
    Rule(SRC + "prop/cmainwindowimpl.cpp", '"Euro-Office Desktop Editors"', '"@name@"'),
    Rule(SRC + "ccredentialstore.cpp", 'QStringLiteral("Euro-Office/")', 'QStringLiteral("@name@/")'),
    # --- tên chương trình ghi trong thuộc tính của tệp được lưu
    Rule("desktop-sdk/ChromiumBasedEditors/lib/src/applicationmanager.cpp", 'converter_application_name    = "Euro-Office";',
         'converter_application_name    = "@name@";'),
    Rule("desktop-sdk/ChromiumBasedEditors/lib/src/applicationmanager.cpp", 'converter_application_company = "Euro-Office";',
         'converter_application_company = "@name@";'),
    Rule("sdkjs/.docker/sdkjs.bake.Dockerfile", "    ENV SDK_PLATFORM=desktop\n", "    ENV SDK_PLATFORM=desktop\n    ENV COMPANY_NAME=@name@\n"),
    # --- chữ người dùng nhìn thấy
    Rule(SRC + "components/cfiledialog.cpp", 'tr("ONLYOFFICE Form Document (*.pdf)")', 'tr("@name@ Form Document (*.pdf)")'),
    Rule(APP + "langs/*.ts", "ONLYOFFICE", "@name@", 137),
    Rule(PKG + "inno/_messages.iss", r"(?m)^(;?\w+\.extDOCXF\s*=.*?)Euro-Office", r"\1@name@", 46, True),
    Rule("web-apps/apps/*/main/locale/*.json", "ONLYOFFICE", "@name@", 14),
    # --- trang chủ
    Rule(START + "src/utils.js", "'https://www.onlyoffice.com/registration.aspx?app=desktop'", "'@repo@'"),
    Rule(START + "src/utils.js", "'https://www.onlyoffice.com/signin.aspx'", "'@repo@'"),
    Rule("desktop-apps/.docker/desktop-js.bake.Dockerfile", "    ENV ABOUT_HTML_SCRIPT=/web-apps/build/about-html.mjs\n",
         "    ENV ABOUT_HTML_SCRIPT=/web-apps/build/about-html.mjs\n    ENV THEME=@theme@\n    ENV HELP_URL=@repo@\n"),
    # --- các trình soạn thảo dùng bộ thương hiệu riêng
    Rule("web-apps/.docker/web-apps.bake.Dockerfile", "THEME=euro-office", "THEME=@theme@"),
    Rule("web-apps/theme/@theme@/assets/less/theme.less", "@nc-primary: #0082c9;", "@nc-primary: #0b7a66;"),
    Rule("web-apps/theme/@theme@/assets/less/theme.less", "@nc-primary-dark: #006aa3;", "@nc-primary-dark: #09483e;"),
    Rule("web-apps/theme/@theme@/assets/less/theme.less", "@nc-primary-light: #00a2f5;", "@nc-primary-light: #2fa38c;"),
    Rule("web-apps/theme/@theme@/assets/less/theme.less", "@theme-about-logo-dark-url: '@{common-image-const-path}/about/logo.svg';",
         "@theme-about-logo-dark-url: '@{common-image-const-path}/about/logo-dark.svg';"),
    # --- đóng gói
    Rule("build/windows/packaging-helpers.ps1", '"{0}-DesktopEditors-{1}-windows-{2}"', '"{0}-{1}-windows-{2}"'),
    # Máy build không dùng bộ nhớ đệm Docker trên đĩa: chiếm nhiều GB mà lần sau không còn
    Rule("build/docker-bake.hcl", r"(?m)^  cache-(?:from|to) +=.*\n", "", 9, True),
    # Chỉ giữ bộ mẫu tiếng Anh: chín ngôn ngữ kia nặng 194 MB và có tên tệp quá dài cho Windows. Bộ tiếng Việt do tools/brand/templates.py dựng
    Rule("build/.docker/desktop-composer.bake.Dockerfile", "COPY desktop-apps/common/templates /converter/templates",
         "COPY desktop-apps/common/templates/EN /converter/templates/EN\nCOPY desktop-apps/common/templates/VI /converter/templates/VI\nCOPY desktop-apps/common/templates/manifest.json /converter/templates/manifest.json"),
]

# Thư mục được chép trước khi áp quy tắc, để bản gốc đổi gì thì mình nhận theo
COPIES = [("web-apps/theme/euro-office", "web-apps/theme/@theme@")]

# Tệp mới của mình; mọi tệp khác trong brand/files phải thay một tệp đã có sẵn
NEW_FILES = ("desktop-apps/package/inno/branding.iss", "web-apps/theme/@theme@/assets/img/about/logo-dark.svg",
             "desktop-sdk/ChromiumBasedEditors/lib/src/safesave.h", "desktop-sdk/ChromiumBasedEditors/lib/src/secretfile.h", "desktop-sdk/ChromiumBasedEditors/lib/src/textfile.h",
             "desktop-sdk/ChromiumBasedEditors/lib/src/drafts.h",
             "web-apps/apps/common/main/lib/controller/CommandSearch.js", "sdkjs/cell/model/TextFile.js", "sdkjs/common/TextEncoding.js")
