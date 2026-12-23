# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Mở RaiivbovvOffice và ghi lại mọi kết nối ra ngoài trong một khoảng thời gian.

.DESCRIPTION
Dùng hai nguồn: nhật ký mạng của chính Chromium (đủ mọi yêu cầu, kể cả yêu cầu
hỏng) và danh sách kết nối TCP của các tiến trình, để thấy cả phần không đi qua
Chromium. Không cần quyền quản trị.

.EXAMPLE
tests\m0\watch_network.ps1 -App C:\thu\editors.exe -Seconds 60 -Out C:\thu\mang
#>
param(
    [Parameter(Mandatory)][string]$App,
    [int]$Seconds = 60,
    [Parameter(Mandatory)][string]$Out,
    [string[]]$Arguments = @()
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
New-Item -ItemType Directory -Force $Out | Out-Null
$netlog = Join-Path $Out 'netlog.json'
$folder = (Split-Path -Parent (Resolve-Path $App).Path).TrimEnd('\') + '\'
$before = @(Get-DnsClientCache | Select-Object -ExpandProperty Entry -Unique)
$started = Start-Process -FilePath $App -ArgumentList (@("--log-net-log=`"$netlog`"", '--net-log-capture-mode=Everything') + $Arguments) -PassThru
$seen = @{}
$end = (Get-Date).AddSeconds($Seconds)
while ((Get-Date) -lt $end) {
    $ids = @(Get-CimInstance Win32_Process -Property ProcessId, ExecutablePath, Name |
        Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($folder, 'OrdinalIgnoreCase') })
    $map = @{}
    foreach ($p in $ids) { $map[[int]$p.ProcessId] = $p.Name }
    foreach ($c in Get-NetTCPConnection -ErrorAction SilentlyContinue) {
        if ($map.ContainsKey([int]$c.OwningProcess) -and $c.RemoteAddress -notin '0.0.0.0', '::', '127.0.0.1', '::1') {
            $seen["$($map[[int]$c.OwningProcess])  $($c.RemoteAddress):$($c.RemotePort)"] = $true
        }
    }
    Start-Sleep -Milliseconds 300
}
$new = @(Get-DnsClientCache | Select-Object -ExpandProperty Entry -Unique | Where-Object { $_ -notin $before })
[pscustomobject]@{
    process = $started.Id
    tcp     = @($seen.Keys | Sort-Object)
    dns_new = @($new | Sort-Object)
} | ConvertTo-Json | Out-File -Encoding utf8 (Join-Path $Out 'connections.json')
Get-Content (Join-Path $Out 'connections.json')
