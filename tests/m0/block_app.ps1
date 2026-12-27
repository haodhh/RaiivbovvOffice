# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Chặn mọi kết nối ra ngoài của các chương trình trong thư mục cài, để thử khi không có mạng. Chỉ dùng trên máy thử.

.DESCRIPTION
-On thêm một quy tắc tường lửa cho từng tệp .exe trong -App, và bật tường lửa nếu nó đang tắt. -Off bỏ các quy tắc đó và trả
tường lửa về như cũ. Kết nối trong máy (127.0.0.1) không bị chặn.
#>
param([Parameter(Mandatory)][string]$App, [switch]$On, [switch]$Off)
$ErrorActionPreference = 'Stop'
$group = 'RaiivbovvOffice-thu'
$was = Join-Path $env:TEMP 'rbv-tuong-lua.txt'
if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { 'can quyen quan tri'; exit 3 }
Get-NetFirewallRule -Group $group -ErrorAction SilentlyContinue | Remove-NetFirewallRule
if ($Off) {
    if (Test-Path -LiteralPath $was) { foreach ($p in Get-Content -LiteralPath $was) { Set-NetFirewallProfile -Name $p -Enabled False }; Remove-Item -LiteralPath $was }
    'da bo chan'; exit 0
}
if (-not $On) { 'can -On hoac -Off'; exit 2 }
# Không đặt tên biến là $off: PowerShell không phân biệt hoa thường nên đó chính là tham số -Off
$asleep = @(Get-NetFirewallProfile | Where-Object { "$($_.Enabled)" -ne 'True' } | ForEach-Object { $_.Name })
if ($asleep) { Set-Content -LiteralPath $was -Value $asleep; foreach ($p in $asleep) { Set-NetFirewallProfile -Name $p -Enabled True -DefaultOutboundAction Allow } }
$programs = @(Get-ChildItem -LiteralPath $App -Recurse -Filter *.exe)
foreach ($p in $programs) { New-NetFirewallRule -DisplayName "RaiivbovvOffice $($p.Name)" -Group $group -Direction Outbound -Action Block -Program $p.FullName -Profile Any | Out-Null }
"da chan $($programs.Count) chuong trinh$(if ($asleep) { ", bat tuong lua $($asleep -join ', ')" })"
exit 0
