# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Nhờ WPS Office mở lại các tệp và đọc hết nội dung, để biết WPS có thấy đúng những gì đã lưu không.

.DESCRIPTION
-List là tệp JSON chứa mảng đường dẫn, -Out là tệp JSON nhận kết quả. Mở ở chế độ chỉ đọc, không lưu gì. COM của WPS
chạy trong một tiến trình riêng (/Automation). Nếu tiến trình nhận được lại đang có tài liệu mở sẵn, tức là nó dùng
chung với người dùng, script dừng ngay mà không đụng vào. Mã tiến trình đã mở được ghi vào <Out>.pid, để bên gọi
tắt đúng những tiến trình đó khi WPS treo.
Mỗi tệp trả về: chữ từng đoạn, từng ô (giá trị và công thức), từng trang chiếu, số trang, và mã băm trước sau khi mở.
#>
param([Parameter(Mandatory)][string]$List, [Parameter(Mandatory)][string]$Out)
$ErrorActionPreference = 'Stop'
$utf8 = New-Object Text.UTF8Encoding $false
$paths = @([IO.File]::ReadAllText($List, $utf8) | ConvertFrom-Json | ForEach-Object { $_ })
$apps = @{}; $result = [ordered]@{ present = $true; versions = [ordered]@{}; files = [ordered]@{} }
function Save-Result { [IO.File]::WriteAllText($Out, ($result | ConvertTo-Json -Depth 8 -Compress), $utf8) }
function Get-Automation { @(Get-CimInstance Win32_Process -Filter "Name='wps.exe' OR Name='et.exe' OR Name='wpp.exe'" | Where-Object { $_.CommandLine -match '/Automation' } | ForEach-Object { [int]$_.ProcessId }) }
if (-not [type]::GetTypeFromProgID('KWPS.Application')) { $result.present = $false; Save-Result; exit 0 }
$before = Get-Automation
$opens = @{ 'KWPS.Application' = 'Documents'; 'KET.Application' = 'Workbooks'; 'KWPP.Application' = 'Presentations' }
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
function Get-Hash([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLower() }
foreach ($full in $paths) {
    $r = [ordered]@{ ok = $false }; $doc = $null
    try {
        $r.before = Get-Hash $full
        switch -Regex ($full) {
            '\.(docx|doc|odt|rtf|wps)$' {
                $doc = (Get-App 'KWPS.Application').Documents.Open($full, $false, $true)
                $r.name = $doc.Name; $r.pages = $doc.ComputeStatistics(2); $r.tables = $doc.Tables.Count
                $r.text = $doc.Content.Text
                $doc.Close(0)
            }
            '\.(xlsx|xls|ods|csv|et)$' {
                $doc = (Get-App 'KET.Application').Workbooks.Open($full, 0, $true)
                $r.name = $doc.Name
                $r.sheets = @(foreach ($s in $doc.Worksheets) {
                        $u = $s.UsedRange; $rows = $u.Rows.Count; $cols = $u.Columns.Count; $top = $u.Row; $left = $u.Column
                        $cells = [ordered]@{}
                        for ($i = 1; $i -le $rows; $i++) {
                            for ($k = 1; $k -le $cols; $k++) {
                                $c = $u.Cells.Item($i, $k)
                                if ($null -ne $c.Value2 -or $c.HasFormula) {
                                    $cells[$c.Address($false, $false)] = @{ value = $c.Value2; text = "$($c.Text)"; formula = $(if ($c.HasFormula) { "$($c.Formula)" } else { $null }); type = $(if ($null -eq $c.Value2) { 'none' } else { $c.Value2.GetType().Name }) }
                                }
                            }
                        }
                        @{ name = $s.Name; cells = $cells; charts = $s.ChartObjects().Count }
                    })
                $doc.Close($false)
            }
            '\.(pptx|ppt|odp|dps)$' {
                $doc = (Get-App 'KWPP.Application').Presentations.Open($full, -1, 0, 0)
                $r.name = $doc.Name
                $r.slides = @(foreach ($s in $doc.Slides) { , @(foreach ($h in $s.Shapes) { if ($h.HasTextFrame) { $h.TextFrame.TextRange.Text -split "[\r\n\v]" } }) })
                $doc.Close()
            }
            default { throw 'không có cách mở qua COM' }
        }
        $doc = $null
        $r.after = Get-Hash $full
        $r.ok = $true
    } catch {
        $r.error = "$($_.Exception.Message)"
        if ($doc) { try { if ($full -match '\.pptx?$') { $doc.Close() } else { $doc.Close(0) } } catch {} }
    }
    $result.files[$full] = $r
    Save-Result
}
foreach ($a in $apps.Values) { try { $a.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($a) }
Save-Result
