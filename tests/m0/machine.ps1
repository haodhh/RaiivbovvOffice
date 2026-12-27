# SPDX-License-Identifier: AGPL-3.0-only
# In ra một dòng JSON mô tả máy đang thử, cho manifest.py. Không có tên máy, tên người dùng hay tên máy in riêng.
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
$os = Get-CimInstance Win32_OperatingSystem; $cpu = @(Get-CimInstance Win32_Processor)[0]
$have = @((New-Object System.Drawing.Text.InstalledFontCollection).Families | ForEach-Object { $_.Name })
$wps = [ordered]@{}
foreach ($id in 'KWPS', 'KET', 'KWPP') {
    $clsid = (Get-ItemProperty "Registry::HKEY_CLASSES_ROOT\$id.Application\CLSID").'(default)'
    if (-not $clsid) { continue }
    foreach ($root in "Registry::HKEY_CLASSES_ROOT\CLSID\$clsid\LocalServer32", "Registry::HKEY_CLASSES_ROOT\WOW6432Node\CLSID\$clsid\LocalServer32") {
        $line = (Get-ItemProperty $root).'(default)'
        if ("$line" -match '^\s*"?(.+?\.exe)') { $wps[$id] = (Get-Item -LiteralPath $Matches[1]).VersionInfo.FileVersion; break }
    }
}
$ime = @(Get-Process | Where-Object { $_.ProcessName -match '^(UniKey|EVKey|OpenKey|GoTiengViet)' } | ForEach-Object { "$($_.ProcessName) $($_.MainModule.FileVersionInfo.ProductVersion)".Trim() })
[ordered]@{
    os        = "$($os.Caption) $($os.Version)"
    arch      = $os.OSArchitecture
    cpu       = $cpu.Name.Trim()
    cores     = $cpu.NumberOfCores
    ram_gb    = [math]::Round($os.TotalVisibleMemorySize / 1MB)
    dpi       = [int](Get-ItemProperty 'HKCU:\Control Panel\Desktop\WindowMetrics').AppliedDPI
    screens   = @([System.Windows.Forms.Screen]::AllScreens | ForEach-Object { "$($_.Bounds.Width)x$($_.Bounds.Height)" })
    culture   = (Get-Culture).Name
    ui        = (Get-UICulture).Name
    keyboards = @(Get-WinUserLanguageList | ForEach-Object { $_.InputMethodTips })
    timezone  = (Get-TimeZone).Id
    fonts     = [ordered]@{ count = $have.Count; missing = @('Times New Roman', 'Arial', 'Calibri', 'Cambria', 'Segoe UI' | Where-Object { $_ -notin $have }) }
    wps       = $wps
    ime       = $ime
    printers  = @(Get-Printer | ForEach-Object { $_.DriverName } | Sort-Object -Unique)
    online    = [bool](Get-NetConnectionProfile | Where-Object { $_.IPv4Connectivity -eq 'Internet' })
} | ConvertTo-Json -Depth 4 -Compress
