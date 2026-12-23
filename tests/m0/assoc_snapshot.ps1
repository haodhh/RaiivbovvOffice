# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Ghi lại chương trình mở của mọi loại tệp mà bộ cài đụng tới, hoặc so hai lần ghi.

.EXAMPLE
tests\m0\assoc_snapshot.ps1 -Out truoc.json
tests\m0\assoc_snapshot.ps1 -Out sau.json -Compare truoc.json
#>
param([Parameter(Mandatory)][string]$Out, [string]$Compare = '')
$ErrorActionPreference = 'Stop'
$ext = 'doc docx xls xlsx ppt pptx pps ppsx odt ods odp rtf csv pdf djvu xps pot pptm epub fb2 dotx oxps xlsb fods fodt vsdx xlsm dot xltx xlt potx ott ots otp docxf'.Split(' ')
Add-Type -Namespace Raii -Name Shell -MemberDefinition @'
[DllImport("shlwapi.dll", CharSet = CharSet.Unicode)]
public static extern int AssocQueryString(int flags, int str, string assoc, string extra, System.Text.StringBuilder outText, ref uint length);
'@
function Read-Value([string]$Path, [string]$Name) {
    $k = Get-Item -LiteralPath "Registry::$Path" -ErrorAction SilentlyContinue
    if ($k) { "$($k.GetValue($Name))" } else { '' }
}
$rows = [ordered]@{}
foreach ($e in $ext) {
    $size = [uint32]1024
    $text = New-Object System.Text.StringBuilder 1024
    $opens = if ([Raii.Shell]::AssocQueryString(0, 2, ".$e", 'open', $text, [ref]$size) -eq 0) { $text.ToString() } else { '' }
    $user = "HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.$e"
    $rows[$e] = [ordered]@{
        opens        = $opens
        choice       = Read-Value "$user\UserChoice" 'ProgId'
        choiceLatest = Read-Value "$user\UserChoiceLatest\ProgId" 'ProgId'
        hkcu         = Read-Value "HKEY_CURRENT_USER\Software\Classes\.$e" ''
        hklm         = Read-Value "HKEY_LOCAL_MACHINE\Software\Classes\.$e" ''
    }
}
$json = $rows | ConvertTo-Json -Depth 4
[IO.File]::WriteAllText($Out, $json, (New-Object System.Text.UTF8Encoding $false))
if ($Compare) {
    $old = Get-Content -Raw -Encoding UTF8 $Compare | ConvertFrom-Json
    $new = $json | ConvertFrom-Json
    $changed = 0
    foreach ($e in $ext) {
        foreach ($f in 'opens', 'choice', 'choiceLatest', 'hkcu', 'hklm') {
            if ("$($old.$e.$f)" -ne "$($new.$e.$f)") { $changed++; ".$e $f`: '$($old.$e.$f)' -> '$($new.$e.$f)'" }
        }
    }
    "$changed thay doi tren $($ext.Count) loai tep"
} else { "$($ext.Count) loai tep, $(@($rows.Values | Where-Object { $_.opens }).Count) co chuong trinh mo" }
