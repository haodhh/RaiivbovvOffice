# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Mở tệp PDF bằng bộ đọc có sẵn của Windows và vẽ trang đầu ra PNG, để kiểm tra độc lập.
#>
param([Parameter(Mandatory)][string]$Path, [string]$Png = '')
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$tasks = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
$asOp = ($tasks | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$asAct = ($tasks | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0]
function Wait-Op($Op, $Type) { $k = $asOp.MakeGenericMethod($Type).Invoke($null, @($Op)); try { [void]$k.Wait(-1) } catch { throw $k.Exception.InnerException }; $k.Result }
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime]
$name = Split-Path -Leaf $Path
try {
    $f = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync((Resolve-Path $Path).Path)) ([Windows.Storage.StorageFile])
    $d = Wait-Op ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($f)) ([Windows.Data.Pdf.PdfDocument])
    if ($Png) {
        $m = New-Object System.IO.MemoryStream
        $s = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($m)
        $k = $asAct.Invoke($null, @($d.GetPage(0).RenderToStreamAsync($s))); [void]$k.Wait(-1)
        [IO.File]::WriteAllBytes($Png, $m.ToArray())
    }
    "OK   $name | $($d.PageCount) trang"
} catch { "LOI  $name | $($_.Exception.Message) (0x$('{0:X8}' -f $_.Exception.HResult))"; exit 1 }
