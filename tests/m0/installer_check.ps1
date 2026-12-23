# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Chạy bộ cài cạnh các bộ văn phòng đang có trên máy, rồi kiểm tra nó không giành quyền mở tệp.

.DESCRIPTION
Ghi lại chương trình mở của từng loại tệp, dịch vụ và mục tự khởi động, chạy bộ cài, ghi lại
lần nữa rồi so hai lần. Chạy trong cửa sổ PowerShell thường: Windows tự hỏi quyền quản trị khi
bộ cài mở. Kết quả nằm trong thư mục -Out, tệp ket-qua.txt.

.EXAMPLE
tests\m0\installer_check.ps1 -Setup RaiivbovvOffice-0.0.1.2-x64.exe -Out ket-qua

.EXAMPLE
Kiểm tra lại sau khi đã mở ứng dụng vài lần, không chạy bộ cài nữa:
tests\m0\installer_check.ps1 -CheckOnly -Out ket-qua
#>
param(
    [string]$Setup = '',
    [Parameter(Mandatory)][string]$Out,
    [switch]$Silent,
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
if ([Console]::IsOutputRedirected) { [Console]::OutputEncoding = [Text.Encoding]::UTF8 }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$name = 'RaiivbovvOffice'
$utf8 = New-Object System.Text.UTF8Encoding $false
$Out = (New-Item -ItemType Directory -Force $Out).FullName
$before = Join-Path $Out 'truoc.json'
$after = Join-Path $Out 'sau.json'
$system = Join-Path $Out 'he-thong-truoc.json'
$report = New-Object System.Collections.ArrayList
$script:failed = 0

function Write-Line([string]$Text) { Write-Host $Text; [void]$report.Add($Text) }
function Test-Item([bool]$Ok, [string]$Text) {
    if (-not $Ok) { $script:failed++ }
    Write-Line ("{0}  {1}" -f $(if ($Ok) { 'ĐẠT' } else { 'SAI' }), $Text)
}
function Save-Report { [IO.File]::WriteAllLines((Join-Path $Out 'ket-qua.txt'), [string[]]$report, $utf8) }
function Get-Value([string]$Path, [string]$Value) {
    $k = Get-Item -LiteralPath "Registry::$Path" -ErrorAction SilentlyContinue
    if ($k) { "$($k.GetValue($Value))" } else { '' }
}
# Những thứ một bộ cài hay lặng lẽ thêm vào
function Get-SystemState {
    $run = foreach ($k in 'HKEY_LOCAL_MACHINE\Software\Microsoft\Windows\CurrentVersion\Run', 'HKEY_LOCAL_MACHINE\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run', 'HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run') {
        $i = Get-Item -LiteralPath "Registry::$k" -ErrorAction SilentlyContinue
        if ($i) { $i.GetValueNames() }
    }
    [pscustomobject]@{
        services = @(Get-Service | ForEach-Object { $_.Name } | Sort-Object -Unique)
        run      = @($run | Sort-Object -Unique)
        tasks    = @(Get-ScheduledTask -ErrorAction SilentlyContinue | ForEach-Object { $_.TaskPath + $_.TaskName } | Sort-Object -Unique)
    }
}

if (-not $CheckOnly) {
    if (-not $Setup) { throw 'Cần -Setup <tệp bộ cài>, hoặc -CheckOnly.' }
    $Setup = (Resolve-Path -LiteralPath $Setup).Path
    if (Get-Process editors, DesktopEditors -ErrorAction SilentlyContinue) { throw "Hãy đóng các cửa sổ $name đang mở rồi chạy lại." }
    Remove-Item -LiteralPath (Join-Path $Out 'ket-qua.txt') -ErrorAction SilentlyContinue
    & (Join-Path $here 'assoc_snapshot.ps1') -Out $before | Out-Null
    [IO.File]::WriteAllText($system, (Get-SystemState | ConvertTo-Json -Depth 3), $utf8)

    $arguments = @("/LOG=`"$(Join-Path $Out 'bo-cai.log')`"")
    if ($Silent) { $arguments += '/SILENT', '/NORESTART' }
    Write-Host "Đang mở bộ cài. Khi Windows hỏi, bấm Yes; trong bộ cài, giữ nguyên mọi lựa chọn."
    try { $p = Start-Process -FilePath $Setup -ArgumentList $arguments -PassThru }
    catch { Write-Line "Bộ cài không chạy: $($_.Exception.Message)"; Save-Report; exit 2 }
    [void]$p.Handle            # giữ tay nắm để còn đọc được mã thoát
    $p.WaitForExit()
    Write-Line "Bộ cài kết thúc với mã $($p.ExitCode)"
    if ($p.ExitCode -ne 0) { Save-Report; exit 2 }
}
if (-not (Test-Path $before)) { throw "Không có $before để so." }
& (Join-Path $here 'assoc_snapshot.ps1') -Out $after | Out-Null

$un = "HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\${name}_is1"
$dir = Get-Value $un 'InstallLocation'
Test-Item ([bool]$dir -and (Test-Path -LiteralPath (Join-Path $dir 'editors.exe'))) "đã cài: $(Get-Value $un 'DisplayName'), bản $(Get-Value $un 'DisplayVersion'), ở $dir"

$old = Get-Content -Raw -Encoding UTF8 $before | ConvertFrom-Json
$new = Get-Content -Raw -Encoding UTF8 $after | ConvertFrom-Json
$taken = @(); $filled = @(); $types = @($old.PSObject.Properties.Name)
foreach ($e in $types) {
    $o = $old.$e; $n = $new.$e
    $default = @('choice', 'choiceLatest', 'hkcu', 'hklm' | Where-Object { "$($o.$_)" -ne "$($n.$_)" })
    $had = $o.opens -and $o.opens -notmatch '\\OpenWith\.exe$'
    if ($default.Count -or ($had -and $o.opens -ne $n.opens)) { $taken += ".$e ($(Split-Path -Leaf "$($o.opens)") thành $(Split-Path -Leaf "$($n.opens)"))" }
    elseif ($o.opens -ne $n.opens) { $filled += ".$e" }
}
Test-Item ($taken.Count -eq 0) "$($types.Count - $taken.Count)/$($types.Count) loại tệp giữ nguyên chương trình mở$(if ($taken) { '; bị đổi: ' + ($taken -join ', ') })"
if ($filled) { Write-Line "      trước đây chưa có chương trình nào mở, nay Windows gợi ý ${name}: $($filled -join ', ')" }
foreach ($e in 'docx', 'xlsx', 'pptx', 'pdf') { Write-Line ("      .{0,-5} mở bằng {1}" -f $e, (Split-Path -Leaf "$($new.$e.opens)")) }

$classes = 'HKEY_LOCAL_MACHINE\SOFTWARE\Classes'
$open = @($types | Where-Object { $k = Get-Item -LiteralPath "Registry::$classes\.$_\OpenWithProgids" -ErrorAction SilentlyContinue; $k -and @($k.GetValueNames() | Where-Object { $_ -like "$name.*" }).Count })
Test-Item ($open.Count -eq $types.Count) "có mặt trong mục 'Mở bằng' của $($open.Count)/$($types.Count) loại tệp"
Test-Item ((Get-Value "HKEY_LOCAL_MACHINE\SOFTWARE\$name\DesktopEditors" 'ignoreAssocMsg') -eq 'true') 'ứng dụng không hỏi xin làm mặc định khi mở'

if (Test-Path $system) {
    $was = Get-Content -Raw -Encoding UTF8 $system | ConvertFrom-Json; $now = Get-SystemState
    $added = @('services', 'run', 'tasks' | ForEach-Object { $f = $_; $now.$f | Where-Object { $_ -notin $was.$f } | ForEach-Object { "${f}: $_" } })
    $ours = @($added | Where-Object { $_ -match "$name|Euro-?Office|ONLYOFFICE|updatesvc" })
    Test-Item ($ours.Count -eq 0) "không thêm dịch vụ, mục tự khởi động hay tác vụ hẹn giờ$(if ($ours) { ': ' + ($ours -join ', ') })"
    if ($added.Count -gt $ours.Count) { Write-Line "      thay đổi khác trong lúc cài: $(@($added | Where-Object { $_ -notin $ours }) -join ', ')" }
}
$links = @(Get-ChildItem -Recurse -Filter *.lnk -ErrorAction SilentlyContinue "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\$name", "$env:PUBLIC\Desktop" | Where-Object { $_.FullName -match $name })
Test-Item ($links.Count -gt 0) "$($links.Count) lối tắt trong menu Start và màn hình chính"
if ($old.docx.opens) { Test-Item (Test-Path -LiteralPath $old.docx.opens) "bộ văn phòng cũ vẫn còn: $($old.docx.opens)" }

Write-Line $(if ($script:failed) { "$($script:failed) mục SAI" } else { 'Tất cả đạt' })
Save-Report
exit $(if ($script:failed) { 1 } else { 0 })
