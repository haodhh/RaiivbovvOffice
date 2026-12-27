# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Cất hồ sơ RaiivbovvOffice của người dùng đi trong lúc thử, để ứng dụng chạy như lần đầu, rồi trả lại nguyên vẹn.

.DESCRIPTION
-Save dời thư mục dữ liệu và khóa registry của RaiivbovvOffice vào -Folder. -Restore bỏ hồ sơ do lượt thử tạo ra và trả
hồ sơ cũ về chỗ. Không chạy khi ứng dụng đang mở. Nếu -Folder đã giữ một hồ sơ thì -Save dừng, để không ghi đè nó.
#>
param([Parameter(Mandatory)][string]$Folder, [switch]$Save, [switch]$Restore)
$ErrorActionPreference = 'Stop'
$data = Join-Path $env:LOCALAPPDATA 'RaiivbovvOffice\DesktopEditors'
$key = 'HKCU\Software\RaiivbovvOffice'
$mark = Join-Path $Folder 'da-cat.txt'
function Test-Key { [bool](Get-Item -LiteralPath "Registry::HKEY_CURRENT_USER\Software\RaiivbovvOffice" -ErrorAction SilentlyContinue) }
if (Get-Process editors -ErrorAction SilentlyContinue | Where-Object { $_.Path -and (Split-Path -Leaf $_.Path) -eq 'editors.exe' }) { 'RaiivbovvOffice dang mo'; exit 2 }
if ($Save) {
    if (Test-Path -LiteralPath $mark) { "Da co mot ho so duoc cat o $Folder"; exit 2 }
    New-Item -ItemType Directory -Force $Folder | Out-Null
    $kept = @()
    if (Test-Path -LiteralPath $data) { Move-Item -LiteralPath $data -Destination (Join-Path $Folder 'du-lieu'); $kept += 'du-lieu' }
    if (Test-Key) {
        $p = Start-Process reg.exe -ArgumentList 'export', $key, "`"$(Join-Path $Folder 'hkcu.reg')`"", '/y' -Wait -PassThru -WindowStyle Hidden
        if ($p.ExitCode) { throw 'khong xuat duoc registry' }
        Remove-Item -LiteralPath "Registry::HKEY_CURRENT_USER\Software\RaiivbovvOffice" -Recurse -Force; $kept += 'registry'
    }
    [IO.File]::WriteAllText($mark, ($kept -join ','))
    "Da cat: $(if ($kept) { $kept -join ', ' } else { 'chua co ho so nao' })"
} elseif ($Restore) {
    if (-not (Test-Path -LiteralPath $mark)) { "Khong co ho so nao trong $Folder"; exit 2 }
    # Hồ sơ đang ở chỗ này là của lượt thử, vì hồ sơ thật đã được dời đi
    if (Test-Path -LiteralPath $data) { Remove-Item -LiteralPath $data -Recurse -Force }
    if (Test-Key) { Remove-Item -LiteralPath "Registry::HKEY_CURRENT_USER\Software\RaiivbovvOffice" -Recurse -Force }
    if (Test-Path -LiteralPath (Join-Path $Folder 'du-lieu')) { Move-Item -LiteralPath (Join-Path $Folder 'du-lieu') -Destination $data }
    if (Test-Path -LiteralPath (Join-Path $Folder 'hkcu.reg')) {
        $p = Start-Process reg.exe -ArgumentList 'import', "`"$(Join-Path $Folder 'hkcu.reg')`"" -Wait -PassThru -WindowStyle Hidden
        if ($p.ExitCode) { throw 'khong nhap lai duoc registry' }
    }
    Remove-Item -LiteralPath $mark
    'Da tra lai ho so cu'
} else { 'Can -Save hoac -Restore'; exit 2 }
