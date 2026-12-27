# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Vòng đời của bộ cài cạnh một bộ văn phòng khác: chọn đúng một loại tệp, cài đè, người dùng đổi ý, gỡ, chọn mọi loại rồi gỡ, bấm Hủy giữa chừng.

.DESCRIPTION
Chỉ chạy trên máy thử bỏ đi được (máy của GitHub): script này sửa đăng ký loại tệp của cả máy để giả một bộ văn phòng khác. Sau mỗi lần gỡ, mọi loại tệp
phải trở về đúng chương trình trước đó, trừ loại mà người dùng đã đổi sang chương trình thứ ba, và không nơi nào còn trỏ tới tệp đã xóa.
#>
param([Parameter(Mandatory)][string]$Setup, [Parameter(Mandatory)][string]$Out)
$ErrorActionPreference = 'Stop'
if ([Console]::IsOutputRedirected) { [Console]::OutputEncoding = [Text.Encoding]::UTF8 }
if ($env:GITHUB_ACTIONS -ne 'true') { throw 'Script này sửa đăng ký loại tệp của cả máy, chỉ chạy trên máy thử của GitHub.' }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$name = 'RaiivbovvOffice'; $classes = 'HKEY_LOCAL_MACHINE\SOFTWARE\Classes'; $user = 'HKEY_CURRENT_USER\SOFTWARE\Classes'
$Setup = (Resolve-Path -LiteralPath $Setup).Path
$Out = (New-Item -ItemType Directory -Force $Out).FullName
$un = "HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\${name}_is1"
$report = New-Object System.Collections.ArrayList; $script:failed = 0
function Write-Line([string]$Text) { Write-Host $Text; [void]$report.Add($Text) }
function Test-Item([bool]$Ok, [string]$Text) { if (-not $Ok) { $script:failed++ }; Write-Line ("{0}  {1}" -f $(if ($Ok) { 'ĐẠT' } else { 'SAI' }), $Text) }
function Get-Value([string]$Path, [string]$Value) { $k = Get-Item -LiteralPath "Registry::$Path" -ErrorAction SilentlyContinue; if ($k) { "$($k.GetValue($Value))" } else { '' } }
function Get-Types([string]$File) { & (Join-Path $here 'assoc_snapshot.ps1') -Out (Join-Path $Out $File) | Out-Null; Get-Content -Raw -Encoding UTF8 (Join-Path $Out $File) | ConvertFrom-Json }
function Set-Office([string]$Id, [string[]]$Types) {
    foreach ($e in $Types) {
        [Microsoft.Win32.Registry]::SetValue("$classes\.$e", '', "$Id.$e")
        [Microsoft.Win32.Registry]::SetValue("$classes\$Id.$e\shell\open\command", '', "$env:SystemRoot\System32\notepad.exe `"%1`"")
    }
}
# Mỗi loại tệp đang thuộc về ai, theo cả máy và theo người dùng
function Get-Owners($State) { $o = @{}; foreach ($e in $State.PSObject.Properties.Name) { $s = $State.$e; $o[$e] = if ($s.choice) { "chọn: $($s.choice)" } elseif ($s.hkcu) { $s.hkcu } else { $s.hklm } }; $o }
function Get-Changes($Before, $After) { @($Before.Keys | Where-Object { $Before[$_] -ne $After[$_] } | Sort-Object | ForEach-Object { ".$_ từ $($Before[$_]) thành $($After[$_])" }) }
function Invoke-Setup([string[]]$Options) {
    $more = if ($Options) { @{ ArgumentList = $Options } } else { @{} }                # Start-Process không nhận danh sách rỗng
    $p = Start-Process $Setup -PassThru @more; [void]$p.Handle
    if (-not $p.WaitForExit(600000)) { $p.Kill(); throw 'bộ cài không xong trong 10 phút' }
    $p.ExitCode
}
function Invoke-Clicker([string]$Folder, [string[]]$More) {
    $c = Start-Process powershell -PassThru -ArgumentList (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$here\click_installer.ps1`"", '-Setup', "`"$Setup`"", '-Out', "`"$Out\$Folder`"") + $More); [void]$c.Handle
    $code = Invoke-Setup @()
    if (-not $c.WaitForExit(60000)) { $c.Kill() }
    foreach ($line in Get-Content -Encoding UTF8 "$Out\$Folder\cac-trang.txt" -ErrorAction SilentlyContinue) { if ($line -match 'Hộp thông báo|Hết giờ|trước khi tới') { Write-Line "      $line" } }
    $code
}
function Close-App { powershell -NoProfile -ExecutionPolicy Bypass -File "$here\stop_app.ps1" -Folder (Get-Value $un 'InstallLocation') | Out-Null }
function Uninstall-App {
    $dir = Get-Value $un 'InstallLocation'; $exe = Join-Path $dir 'unins000.exe'
    $p = Start-Process $exe -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART' -PassThru -Wait
    # Trình gỡ tự chép mình ra thư mục tạm rồi làm tiếp ở đó
    for ($i = 0; $i -lt 240 -and ((Test-Path -LiteralPath $exe) -or (Get-Item -LiteralPath "Registry::$un" -ErrorAction SilentlyContinue)); $i++) { Start-Sleep -Milliseconds 500 }
    Start-Sleep 2
    $dir
}
# Mọi chỗ trong đăng ký còn nhắc tới ứng dụng
function Find-Traces {
    $found = New-Object System.Collections.ArrayList
    foreach ($root in 'HKLM\SOFTWARE\Classes', 'HKCU\SOFTWARE\Classes', 'HKLM\SOFTWARE\RegisteredApplications', 'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths', 'HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\FileExts', 'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall', 'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run', 'HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Run') {
        $key = ''
        foreach ($line in (reg query $root /s /f $name 2>$null)) { if ($line -match '^HKEY_') { $key = $line } elseif ($line -match '\S' -and $line -notmatch 'End of search|match') { [void]$found.Add("$key  $($line.Trim())") } }
    }
    @($found | Where-Object { $_ -notmatch 'MuiCache|OpenWithList\s|\\Local Settings\\' } | Select-Object -Unique)
}

try {
$types = @((Get-Types 'may-sach.json').PSObject.Properties.Name)
Set-Office 'OtherOffice' $types
Set-Office 'ThirdOffice' @('xlsx')
[Microsoft.Win32.Registry]::SetValue("$classes\.xlsx", '', 'OtherOffice.xlsx')
$start = Get-Owners (Get-Types '0-truoc.json')

# 1. Chọn đúng một loại
$code = Invoke-Clicker 'mot-loai' @('-Pick', 'DOCX')
Start-Sleep 8; Close-App
$one = Get-Owners (Get-Types '1-mot-loai.json'); $diff = @(Get-Changes $start $one)
Test-Item ($code -eq 0 -and $diff.Count -eq 1 -and $diff[0] -match "^\.docx .*thành $name\.") "chọn riêng DOCX: chỉ .docx đổi chương trình mở ($($diff -join '; '))"
$forced = @($types | Where-Object { (Get-Value "HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.$_\UserChoice" 'ProgId') -like "$name*" })
Test-Item ($forced.Count -eq 0) "không tự ghi lựa chọn mặc định thay người dùng$(if ($forced) { ': ' + ($forced -join ', ') })"

# 2. Cài đè: lựa chọn, thiết lập và bản nháp của người dùng còn nguyên
$draft = "$env:LOCALAPPDATA\$name\DesktopEditors\data\recover\DE_THU\changes"
New-Item -ItemType Directory -Force $draft | Out-Null; Set-Content "$draft\changes0.json" '"giữ lại",' -Encoding utf8
[Microsoft.Win32.Registry]::SetValue("HKEY_CURRENT_USER\SOFTWARE\$name\DesktopEditors", 'thu', 'giữ')
$code = Invoke-Setup @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART')
$two = Get-Owners (Get-Types '2-cai-de.json'); $diff = @(Get-Changes $one $two)
Test-Item ($code -eq 0 -and $diff.Count -eq 0) "cài đè im lặng: không loại tệp nào đổi$(if ($diff) { ': ' + ($diff -join '; ') })"
Test-Item ((Test-Path "$draft\changes0.json") -and (Get-Value "HKEY_CURRENT_USER\SOFTWARE\$name\DesktopEditors" 'thu') -eq 'giữ') 'cài đè giữ bản nháp và thiết lập của người dùng'

# 3. Người dùng đổi .xlsx sang chương trình thứ ba, rồi gỡ RaiivbovvOffice
[Microsoft.Win32.Registry]::SetValue("$classes\.xlsx", '', 'ThirdOffice.xlsx')
$dir = Uninstall-App
$three = Get-Owners (Get-Types '3-sau-go.json'); $diff = @(Get-Changes $start $three)
Test-Item ($diff.Count -eq 1 -and $diff[0] -match '^\.xlsx .*ThirdOffice') "gỡ xong: .docx trở lại chương trình cũ, .xlsx theo lựa chọn mới của người dùng ($($diff -join '; '))"
$dead = @($types | Where-Object { $c = (Get-Types '3-sau-go.json').$_.opens; $c -and -not (Test-Path -LiteralPath $c) })
Test-Item ($dead.Count -eq 0) "không loại tệp nào trỏ tới chương trình đã xóa$(if ($dead) { ': ' + ($dead -join ', ') })"
$traces = Find-Traces
Test-Item ($traces.Count -eq 0) "đăng ký của Windows không còn nhắc tới $name$(if ($traces) { " ($($traces.Count) chỗ)" })"
$traces | Select-Object -First 12 | ForEach-Object { Write-Line "      $_" }
Test-Item (-not (Test-Path -LiteralPath $dir) -or -not @(Get-ChildItem -LiteralPath $dir -Recurse -File -ErrorAction SilentlyContinue).Count) "thư mục chương trình đã trống: $dir"
$links = @(Get-ChildItem -Recurse -Filter *.lnk -ErrorAction SilentlyContinue "$env:ProgramData\Microsoft\Windows\Start Menu\Programs", "$env:PUBLIC\Desktop", "$env:USERPROFILE\Desktop" | Where-Object { $_.FullName -match $name })
Test-Item ($links.Count -eq 0) "không còn lối tắt$(if ($links) { ': ' + (($links | ForEach-Object { $_.Name }) -join ', ') })"
Test-Item (Test-Path "$draft\changes0.json") 'gỡ mà không chọn xóa dữ liệu thì bản nháp chưa lưu vẫn còn'

# 4. Chọn mọi loại, rồi gỡ
Set-Office 'OtherOffice' $types
$code = Invoke-Setup @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/FULLASSOCIATION')
$four = Get-Owners (Get-Types '4-moi-loai.json')
Write-Line "      /FULLASSOCIATION: $(@($types | Where-Object { $four[$_] -like "$name*" }).Count)/$($types.Count) loại tệp đổi ngay, các loại khác chờ người dùng xác nhận trong Windows"
[void](Uninstall-App)
$five = Get-Owners (Get-Types '5-sau-go.json'); $diff = @(Get-Changes $start $five)
Test-Item ($diff.Count -eq 0) "chọn mọi loại rồi gỡ: $($types.Count - $diff.Count)/$($types.Count) loại tệp trở lại như cũ$(if ($diff) { ': ' + (($diff | Select-Object -First 5) -join '; ') })"

# 5. Bấm Hủy ở trang thứ ba
$code = Invoke-Clicker 'huy' @('-StopAt', '3')
$six = Get-Owners (Get-Types '6-huy.json'); $diff = @(Get-Changes $five $six)
Test-Item ($code -ne 0 -and $diff.Count -eq 0 -and -not (Get-Item -LiteralPath "Registry::$un" -ErrorAction SilentlyContinue) -and -not (Test-Path -LiteralPath (Join-Path $dir 'editors.exe'))) "bấm Hủy: không cài gì, không loại tệp nào đổi (mã $code)"

} catch { $script:failed++; Write-Line "SAI  bài thử dừng ở dòng $($_.InvocationInfo.ScriptLineNumber): $($_.Exception.Message)" }
Write-Line $(if ($script:failed) { "$($script:failed) mục SAI" } else { 'Tất cả đạt' })
[IO.File]::WriteAllLines((Join-Path $Out 'ket-qua.txt'), [string[]]$report, (New-Object System.Text.UTF8Encoding $false))
exit $(if ($script:failed) { 1 } else { 0 })
