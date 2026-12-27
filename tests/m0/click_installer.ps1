# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Bấm qua các trang của bộ cài như người chỉ chấp nhận giấy phép rồi bấm Next, để thử đúng các lựa chọn mặc định.

.DESCRIPTION
Chạy cùng lúc với installer_check.ps1, trên máy thử mà PowerShell có quyền quản trị (máy của GitHub). Trên máy
thường, bộ cài chạy với quyền cao hơn nên không bấm hộ được. Hiểu giao diện bộ cài tiếng Việt, tiếng Séc và tiếng Anh.
Mỗi trang được chụp lại và ghi vào cac-trang.txt; với danh sách lựa chọn thì ghi thêm mục nào đang được chọn.
-Pick DOCX: ở trang chọn loại tệp, chọn "chỉ những loại được chọn" rồi đánh dấu đúng loại đó. -StopAt 3: bấm Hủy ở trang thứ ba.
Mã thoát: 0 đã bấm tới Finish, 1 có hộp thông báo lạ, 2 hết giờ.
#>
param(
    [Parameter(Mandatory)][string]$Setup,
    [Parameter(Mandatory)][string]$Out,
    [int]$Timeout = 420,
    [string]$Pick = '',
    [int]$StopAt = 0
)
$ErrorActionPreference = 'Stop'
if ([Console]::IsOutputRedirected) { [Console]::OutputEncoding = [Text.Encoding]::UTF8 }
$Out = (New-Item -ItemType Directory -Force $Out).FullName
$name = [IO.Path]::GetFileNameWithoutExtension($Setup)
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies Accessibility -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public class Part { public IntPtr Handle; public string Class, Text; public bool Enabled; }
public static class Wizard {
    delegate bool Visit(IntPtr h, IntPtr p);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] static extern bool EnumWindows(Visit f, IntPtr p);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, Visit f, IntPtr p);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, EntryPoint = "SendMessageTimeoutW")] static extern IntPtr ReadText(IntPtr h, uint m, IntPtr w, StringBuilder l, uint flags, uint ms, out IntPtr r);
    [DllImport("user32.dll", EntryPoint = "SendMessageTimeoutW")] static extern IntPtr Ask(IntPtr h, uint m, IntPtr w, IntPtr l, uint flags, uint ms, out IntPtr r);
    [DllImport("user32.dll")] static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsWindowEnabled(IntPtr h);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("oleacc.dll")] static extern int AccessibleObjectFromWindow(IntPtr h, uint id, ref Guid iid, [MarshalAs(UnmanagedType.Interface)] out object o);

    static Part Look(IntPtr h) {
        var s = new StringBuilder(4096); IntPtr r;
        var p = new Part { Handle = h, Enabled = IsWindowEnabled(h) };
        GetClassNameW(h, s, 256); p.Class = s.ToString();
        s.Clear(); ReadText(h, 0x000D, (IntPtr)4000, s, 2, 1000, out r); p.Text = s.ToString();
        return p;
    }
    public static Part[] Top(int[] pids) {
        var found = new List<Part>();
        EnumWindows((h, x) => { uint pid; GetWindowThreadProcessId(h, out pid); if (IsWindowVisible(h) && Array.IndexOf(pids, (int)pid) >= 0) found.Add(Look(h)); return true; }, IntPtr.Zero);
        return found.ToArray();
    }
    public static Part[] Inside(IntPtr window) {
        var found = new List<Part>();
        EnumChildWindows(window, (h, x) => { if (IsWindowVisible(h)) found.Add(Look(h)); return true; }, IntPtr.Zero);
        return found.ToArray();
    }
    public static bool IsChecked(IntPtr h) { IntPtr r; Ask(h, 0x00F0, IntPtr.Zero, IntPtr.Zero, 2, 1000, out r); return r != IntPtr.Zero; }
    // Bấm chuột vào một mục của danh sách; danh sách của Inno Setup không có lệnh nào khác để chọn
    public static void ClickItem(IntPtr window, IntPtr list, int index) {
        SetForegroundWindow(window);
        IntPtr r = Marshal.AllocHGlobal(16), x;
        try {
            Ask(list, 0x0198, (IntPtr)index, r, 2, 1000, out x);
            int left = Marshal.ReadInt32(r, 0), top = Marshal.ReadInt32(r, 4), bottom = Marshal.ReadInt32(r, 12);
            IntPtr at = (IntPtr)(((top + bottom) / 2 << 16) | (left + 12));
            PostMessageW(list, 0x0201, (IntPtr)1, at); PostMessageW(list, 0x0202, IntPtr.Zero, at);
        } finally { Marshal.FreeHGlobal(r); }
    }
    public static void Click(IntPtr window, IntPtr button) { SetForegroundWindow(window); PostMessageW(button, 0x00F5, IntPtr.Zero, IntPtr.Zero); }
    // Các mục trong danh sách của Inno Setup, đọc qua cổng trợ năng vì danh sách này tự vẽ
    public static string[] Items(IntPtr h) {
        var iid = new Guid("618736e0-3c3d-11cf-810c-00aa00389b71"); object o;
        if (AccessibleObjectFromWindow(h, 0xFFFFFFFC, ref iid, out o) != 0 || o == null) return new string[0];
        var a = (Accessibility.IAccessible)o; var found = new List<string>();
        for (int i = 1; i <= a.accChildCount; i++) {
            int state = Convert.ToInt32(a.get_accState(i));
            found.Add(((state & 0x10) != 0 ? "[x] " : "[ ] ") + a.get_accName(i));
        }
        return found.ToArray();
    }
}
'@
function Save-Picture([IntPtr]$Handle, [string]$File) {
    $r = New-Object Wizard+RECT
    if (-not [Wizard]::GetWindowRect($Handle, [ref]$r) -or $r.Right -le $r.Left) { return }
    $b = New-Object System.Drawing.Bitmap ($r.Right - $r.Left), ($r.Bottom - $r.Top)
    $g = [System.Drawing.Graphics]::FromImage($b)
    try { $g.CopyFromScreen($r.Left, $r.Top, 0, 0, $b.Size); $b.Save($File, [System.Drawing.Imaging.ImageFormat]::Png) } catch { } finally { $g.Dispose(); $b.Dispose() }
}
$notes = New-Object System.Collections.ArrayList
function Write-Note([string]$Text) { Write-Host $Text; [void]$notes.Add($Text) }
function Exit-With([int]$Code) { [IO.File]::WriteAllLines((Join-Path $Out 'cac-trang.txt'), [string[]]$notes, (New-Object System.Text.UTF8Encoding $false)); exit $Code }

$end = (Get-Date).AddSeconds($Timeout)
$last = ''; $page = 0; $started = $false; $finished = $false; $canceled = $false
while ((Get-Date) -lt $end) {
    Start-Sleep -Milliseconds 400
    $ids = [int[]]@(Get-Process | Where-Object { $_.ProcessName -like "$name*" } | ForEach-Object { $_.Id })
    if (-not $ids.Count) { if ($started) { if ($finished -or $canceled) { Exit-With 0 }; Write-Note 'Bộ cài tắt trước khi tới trang cuối'; Exit-With 1 }; continue }
    $started = $true
    $windows = @([Wizard]::Top($ids))
    $box = @($windows | Where-Object { $_.Class -eq '#32770' })[0]
    if ($box -and $canceled) {
        $yes = @([Wizard]::Inside($box.Handle) | Where-Object { $_.Text.Replace('&', '') -match '^(Yes|Có|Ano)$' })[0]
        if ($yes) { Write-Note "      bấm: $($yes.Text.Replace('&', ''))"; [Wizard]::Click($box.Handle, $yes.Handle); Start-Sleep 1 }
        continue
    }
    if ($box) {
        Save-Picture $box.Handle (Join-Path $Out 'hop-thong-bao.png')
        Write-Note "Hộp thông báo: $($box.Text) | $((@([Wizard]::Inside($box.Handle)) | ForEach-Object { $_.Text }) -join ' | ')"
        Exit-With 1
    }
    $w = @($windows | Where-Object { $_.Class -in 'TSelectLanguageForm', 'TWizardForm' })[0]
    if (-not $w) { continue }
    $parts = @([Wizard]::Inside($w.Handle))
    $accept = @($parts | Where-Object { $_.Class -eq 'TNewRadioButton' -and $_.Text.Replace('&', '') -match 'I accept|Tôi chấp nhận|^Souhlas' })[0]
    if ($accept -and -not [Wizard]::IsChecked($accept.Handle)) { [Wizard]::Click($w.Handle, $accept.Handle); Write-Note "      chọn: $($accept.Text)"; continue }
    $next = @($parts | Where-Object { $_.Class -eq 'TNewButton' -and $_.Enabled -and $_.Text.Replace('&', '') -match '^(Next|Install|Finish|OK|Tiếp theo|Cài đặt|Hoàn thành|Další|Instalovat|Dokončit)\b' })[0]
    if (-not $next) { continue }
    $list = @($parts | Where-Object { $_.Class -eq 'TNewCheckListBox' })[0]
    if ($Pick -and $list) {
        $items = @([Wizard]::Items($list.Handle)); $want = -1
        for ($i = 3; $i -lt $items.Count; $i++) { if ($items[$i].Substring(4) -eq $Pick) { $want = $i } }
        if ($want -ge 0 -and $items[2].StartsWith('[ ]')) { [Wizard]::ClickItem($w.Handle, $list.Handle, 2); continue }
        if ($want -ge 0 -and $items[$want].StartsWith('[ ]')) { [Wizard]::ClickItem($w.Handle, $list.Handle, $want); continue }
    }
    $texts = @($parts | Where-Object { $_.Class -eq 'TNewStaticText' -and $_.Text } | ForEach-Object { ($_.Text -replace '\s+', ' ').Trim() })
    $now = ($texts -join '|') + $next.Text
    if ($now -eq $last) { continue }
    $last = $now; $page++
    Save-Picture $w.Handle (Join-Path $Out ('trang-{0:00}.png' -f $page))
    Write-Note ("Trang {0}: {1}" -f $page, (($texts | Select-Object -First 2) -join ' - '))
    foreach ($list in @($parts | Where-Object { $_.Class -eq 'TNewCheckListBox' })) { [Wizard]::Items($list.Handle) | Select-Object -First 6 | ForEach-Object { Write-Note "      $_" } }
    if ($StopAt -and $page -eq $StopAt) {
        $stop = @($parts | Where-Object { $_.Class -eq 'TNewButton' -and $_.Enabled -and $_.Text.Replace('&', '') -match '^(Cancel|Hủy|Storno|Zrušit)' })[0]
        if ($stop) { $canceled = $true; Write-Note "      bấm: $($stop.Text.Replace('&', ''))"; [Wizard]::Click($w.Handle, $stop.Handle); continue }
    }
    if ($next.Text.Replace('&', '') -match '^(Finish|Hoàn thành|Dokončit)') { $finished = $true }
    Write-Note "      bấm: $($next.Text.Replace('&', ''))"
    [Wizard]::Click($w.Handle, $next.Handle)
}
Write-Note 'Hết giờ'
Exit-With 2
