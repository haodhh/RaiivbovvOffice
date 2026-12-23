; SPDX-License-Identifier: AGPL-3.0-only
; SPDX-FileCopyrightText: 2026 RaiivbovvOffice contributors

; -- @name@ --
;
; common.iss includes this file right after defines.iss when it exists. ISPP
; computes a #define where it stands, so every name derived from an earlier one
; in defines.iss is defined again here.

#define sCompanyName                    "@name@"
#define sIntCompanyName                 "@registry_dir@"
#define sProductName                    "Desktop Editors"
#define sIntProductName                 "DesktopEditors"
#define sAppName                        "@name@"
#define sPackageName                    "@name@"
#define sAppPublisher                   "@name@"
#define sAppPublisherURL                "@repo@"
#define sAppSupportURL                  "@repo@/issues"
#define sAppCopyright                   "© Ascensio System SIA, Euro-Office contributors, @name@ contributors. Licensed under AGPL-3.0"
#define sAppIconName                    "@name@"
#define sOldAppIconName                 "@name@ Editors"
#define sAppProtocol                    '@protocol@'

#define APP_PATH                        str(sIntCompanyName + "\" + sIntProductName)
#define UPD_PATH                        str(sIntProductName + "Updates")
#define APP_REG_PATH                    str("Software\" + APP_PATH)
#define APP_REG_UNINST_KEY              "@name@"
#define APP_USER_MODEL_ID               "@app_user_model_id@"
#define APP_MUTEX_NAME                  "@registry_dir@-DesktopEditors"
#define APPWND_CLASS_NAME               "@registry_dir@EditorsWindowClass"

#define ASSC_APP_NAME                   "@name@"
#define ASCC_REG_PREFIX                 "@registry_dir@"
#define ASCC_REG_REGISTERED_APP_NAME    "@name@"
#define ASSOC_PROG_ID                   "@registry_dir@.Editors"
#define ASSOC_APP_FRIENDLY_NAME         "@name@"

; Not the code of another product: setup refuses to run next to an MSI with it
#define sMsiUpgradeCode                 "{@msi_upgrade_code@}"
#define sUpgradeCode                    "@msi_upgrade_code_packed@"
