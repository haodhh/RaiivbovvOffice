# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Ghi mọi kết nối TCP, UDP và truy vấn tên máy của RaiivbovvOffice ở tầng Windows, theo từng tiến trình.

.DESCRIPTION
Nhật ký của Chromium chỉ thấy phần đi qua Chromium. Script này dùng ba nguồn sự kiện của Windows: Kernel-Network (byte gửi, kết
nối), DNS-Client (tên máy được hỏi) và Kernel-Process (tiến trình nào thuộc thư mục cài, kể cả tiến trình sống ngắn).
Cần quyền quản trị, nên chỉ chạy trên máy thử.
    -Start                      bắt đầu ghi vào -Etl
    -Stop -Report <tệp.json>    dừng, đọc lại và tổng hợp
Báo cáo chỉ có tên chương trình, địa chỉ, cổng, tên máy và số byte. Không có nội dung gói tin hay đường dẫn tài liệu.
#>
param([Parameter(Mandatory)][string]$Etl, [switch]$Start, [switch]$Stop, [string]$App = '', [string]$Report = '')
$ErrorActionPreference = 'Stop'
$name = 'RaiivbovvOfficeMang'
$providers = 'Microsoft-Windows-Kernel-Network', 'Microsoft-Windows-DNS-Client', 'Microsoft-Windows-Kernel-Process'
if ($Start) {
    & logman stop $name -ets 2>$null | Out-Null
    & logman create trace $name -ets -o $Etl -p $providers[0] 0xffffffffffffffff 0xff -bs 1024 -nb 64 512 -f bincirc -max 512 | Out-Null
    if ($LASTEXITCODE) { "khong mo duoc phien ghi, ma $LASTEXITCODE"; exit 3 }
    & logman update trace $name -ets -p $providers[1] 0xffffffffffffffff 0xff | Out-Null
    & logman update trace $name -ets -p $providers[2] 0x10 0xff | Out-Null
    if ($LASTEXITCODE) { "khong them duoc nguon, ma $LASTEXITCODE"; exit 3 }
    'dang ghi'; exit 0
}
if (-not $Stop) { 'can -Start hoac -Stop'; exit 2 }
& logman stop $name -ets | Out-Null
$files = @(Get-ChildItem -Path "$([IO.Path]::Combine((Split-Path -Parent $Etl), [IO.Path]::GetFileNameWithoutExtension($Etl)))*.etl")
if (-not $files) { 'khong co tep nhat ky'; exit 3 }
# Kernel-Process ghi đường dẫn dạng \Device\HarddiskVolumeN\..., nên so phần sau ổ đĩa
$tail = ((Resolve-Path -LiteralPath $App).Path.TrimEnd('\') + '\').Substring(2)
$ours = @{}; $rows = New-Object System.Collections.ArrayList; $seen = @{ events = 0; network = 0; dns = 0 }
function Swap([int]$Port) { (($Port -band 0xFF) -shl 8) -bor (($Port -shr 8) -band 0xFF) }
function Address($Value) { if ($Value -is [byte[]]) { ([Net.IPAddress]::new($Value)).ToString() } else { ([Net.IPAddress]::new([BitConverter]::GetBytes([uint32]$Value))).ToString() } }
# TCP: 10/26 gửi, 12/28 kết nối; UDP: 42/58 gửi. Số sau là IPv6
$kinds = @{ 10 = 'tcp-gui'; 26 = 'tcp-gui'; 12 = 'tcp-noi'; 28 = 'tcp-noi'; 42 = 'udp-gui'; 58 = 'udp-gui' }
$events = foreach ($f in $files) { Get-WinEvent -Path $f.FullName -Oldest -ErrorAction SilentlyContinue }
foreach ($e in $events) {
    $seen.events++
    if ($e.ProviderName -eq $providers[2]) {
        if ($e.Id -eq 1) {
            $image = "$(($e.Properties | Where-Object { $_.Value -is [string] } | Select-Object -First 1).Value)"
            if ($image.IndexOf($tail, [StringComparison]::OrdinalIgnoreCase) -ge 0) { $ours[[int]$e.Properties[0].Value] = Split-Path -Leaf $image }
        }
        continue
    }
    if ($e.ProviderName -eq $providers[0]) {
        $seen.network++
        if (-not $kinds.ContainsKey([int]$e.Id)) { continue }
        $id = [int]$e.Properties[0].Value
        if (-not $ours.ContainsKey($id)) { continue }
        [void]$rows.Add([pscustomobject]@{ t = ([DateTimeOffset]$e.TimeCreated).ToUnixTimeMilliseconds(); process = $ours[$id]; kind = $kinds[[int]$e.Id]; to = Address $e.Properties[2].Value; port = Swap ([int]$e.Properties[4].Value); bytes = [int]$e.Properties[1].Value })
    } elseif ($e.ProviderName -eq $providers[1]) {
        $seen.dns++
        if ($e.Id -ne 3006 -or -not $ours.ContainsKey([int]$e.ProcessId)) { continue }
        [void]$rows.Add([pscustomobject]@{ t = ([DateTimeOffset]$e.TimeCreated).ToUnixTimeMilliseconds(); process = $ours[[int]$e.ProcessId]; kind = 'dns'; to = "$($e.Properties[0].Value)".TrimEnd('.'); port = 0; bytes = 0 })
    }
}
$out = [ordered]@{ events = $seen.events; network = $seen.network; dns = $seen.dns; processes = @($ours.Values | Group-Object | ForEach-Object { "$($_.Name) x$($_.Count)" }); rows = @($rows) }
[IO.File]::WriteAllText($Report, ($out | ConvertTo-Json -Depth 4 -Compress), (New-Object Text.UTF8Encoding $false))
"$($seen.events) su kien, $($ours.Count) tien trinh cua ung dung, $($rows.Count) dong"
