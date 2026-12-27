# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Nhờ WPS Office đang cài trên máy xuất các tệp ra PDF, để so trang trước và sau khi ứng dụng lưu bằng chính WPS.

.DESCRIPTION
-List là tệp JSON chứa mảng [tệp nguồn, tệp PDF], -Out là tệp JSON nhận kết quả từng tệp. Mở ở chế độ chỉ đọc. COM của WPS chạy trong một tiến trình
riêng (/Automation); nếu tiến trình nhận được đang có tài liệu mở sẵn, tức là nó dùng chung với người dùng, script dừng ngay mà không đụng vào. Mã tiến
trình đã mở được ghi vào <Out>.pid, để bên gọi tắt đúng những tiến trình đó khi WPS treo. Bảng tính được tính lại hết trước khi xuất.
#>
param([Parameter(Mandatory)][string]$List, [Parameter(Mandatory)][string]$Out)
$ErrorActionPreference = 'Stop'
$utf8 = New-Object Text.UTF8Encoding $false
$work = [IO.File]::ReadAllText($List, $utf8) | ConvertFrom-Json
$apps = @{}; $result = [ordered]@{ versions = [ordered]@{}; files = [ordered]@{} }
$opens = @{ 'KWPS.Application' = 'Documents'; 'KET.Application' = 'Workbooks'; 'KWPP.Application' = 'Presentations' }
function Get-Automation { @(Get-CimInstance Win32_Process -Filter "Name='wps.exe' OR Name='et.exe' OR Name='wpp.exe'" | Where-Object { $_.CommandLine -match '/Automation' } | ForEach-Object { [int]$_.ProcessId }) }
$before = Get-Automation
function Get-App([string]$Id) {
    if (-not $apps[$Id]) {
        $a = New-Object -ComObject $Id
        [IO.File]::WriteAllText("$Out.pid", ((Get-Automation | Where-Object { $_ -notin $before }) -join "`n"), $utf8)
        if ($a.($opens[$Id]).Count -ne 0) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($a); throw 'WPS đang dùng chung phiên với tài liệu của người dùng, không chạy' }
        try { $a.DisplayAlerts = 0 } catch {}
        $result.versions[$Id] = "$($a.Version) $($a.Build)".Trim()
        $apps[$Id] = $a
    }
    $apps[$Id]
}
foreach ($pair in $work) {
    $source, $pdf = $pair; $said = ''; $doc = $null
    try {
        switch -Regex ($source) {
            '\.docx?$' { $doc = (Get-App 'KWPS.Application').Documents.Open($source, $false, $true); $doc.ExportAsFixedFormat($pdf, 17); $doc.Close(0) }
            '\.xlsx?$' { $doc = (Get-App 'KET.Application').Workbooks.Open($source, 0, $true); $apps['KET.Application'].CalculateFull(); $doc.ExportAsFixedFormat(0, $pdf); $doc.Close($false) }
            '\.pptx?$' { $doc = (Get-App 'KWPP.Application').Presentations.Open($source, -1, 0, 0); $doc.SaveAs($pdf, 32); $doc.Close() }
            default { throw 'không có cách mở qua COM' }
        }
        $doc = $null
    } catch {
        $said = "$($_.Exception.Message)"
        if ($doc) { try { if ($source -match '\.pptx?$') { $doc.Close() } else { $doc.Close(0) } } catch {} }
    }
    $result.files[$source] = $said
}
foreach ($a in $apps.Values) { try { $a.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($a) }
[IO.File]::WriteAllText($Out, ($result | ConvertTo-Json -Depth 5), $utf8)
