# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Nhờ WPS Office mở lại các tệp, đọc nội dung rồi đóng, để biết WPS có đọc được không.

.DESCRIPTION
Mở ở chế độ chỉ đọc, không lưu gì. Chỉ đóng tài liệu do script này mở.
#>
param([Parameter(Mandatory)][string[]]$Path)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$apps = @{}
function Get-App([string]$Id) {
    if (-not $apps[$Id]) { $apps[$Id] = New-Object -ComObject $Id; try { $apps[$Id].DisplayAlerts = 0 } catch {} }
    $apps[$Id]
}
foreach ($p in $Path) {
    $full = (Resolve-Path $p).Path
    $name = Split-Path -Leaf $full
    try {
        switch -Regex ($full) {
            '\.(docx|doc|odt|rtf)$' {
                $d = (Get-App 'KWPS.Application').Documents.Open($full, $false, $true)
                $t = $d.Content.Text
                "OK   $name | $($d.ComputeStatistics(2)) trang, $($d.Paragraphs.Count) doan, $($d.Tables.Count) bang | $($t.Substring(0, [Math]::Min(60, $t.Length)).Trim())"
                $d.Close(0)
            }
            '\.(xlsx|xls|ods|csv)$' {
                $b = (Get-App 'KET.Application').Workbooks.Open($full, 0, $true)
                $s = $b.Worksheets.Item(1); $u = $s.UsedRange
                "OK   $name | $($b.Worksheets.Count) trang tinh, vung $($u.Address($false, $false)) | A1=$($s.Range('A1').Text)"
                $b.Close($false)
            }
            '\.(pptx|ppt|odp)$' {
                $v = (Get-App 'KWPP.Application').Presentations.Open($full, -1, 0, 0)
                $w = @(foreach ($h in $v.Slides.Item(1).Shapes) { if ($h.HasTextFrame) { $h.TextFrame.TextRange.Text } }) -join ' / '
                "OK   $name | $($v.Slides.Count) trang chieu | $w"
                $v.Close()
            }
            default { "BO   $name | khong co cach mo qua COM" }
        }
    } catch { "LOI  $name | $($_.Exception.Message)" }
}
# COM luôn chạy trong một tiến trình WPS riêng (/Automation), nên Quit không đụng tới tài liệu đang mở
foreach ($a in $apps.Values) { try { $a.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($a) }
