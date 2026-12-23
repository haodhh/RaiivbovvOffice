# SPDX-License-Identifier: AGPL-3.0-only
# Đóng ngay bản RaiivbovvOffice đang thử nằm trong một thư mục, không đụng tới bản nào khác.
param([Parameter(Mandatory)][string]$Folder)
$f = (Resolve-Path $Folder).Path.TrimEnd('\') + '\'
$p = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -in 'editors.exe', 'editors_helper.exe', 'DesktopEditors.exe', 'x2t.exe' -and "$($_.ExecutablePath)".Replace('/', '\').StartsWith($f, 'OrdinalIgnoreCase') })
$p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -Confirm:$false -ErrorAction SilentlyContinue }
Start-Sleep 1
"da dong $($p.Count) tien trinh, con $(@(Get-Process editors -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$f*" }).Count)"
