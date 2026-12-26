# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Gõ bằng phím thật vào cửa sổ RaiivbovvOffice đang mở, để bộ gõ trên máy (UniKey, EVKey) tự ghép dấu.

.DESCRIPTION
Phím đi qua hàng đợi bàn phím của Windows như khi người dùng gõ, nên bộ gõ nhận và xử lý thật, khác với
typing_sim.mjs. Vì vậy cửa sổ thử phải nằm trên cùng trong lúc gõ. Script chờ máy rảnh vài giây rồi mới
đưa cửa sổ lên. Trước mỗi phím, nó kiểm tra cửa sổ trên cùng vẫn là cửa sổ đó và chuột chưa bị di chuyển;
nếu không thì dừng ngay, để không gõ nhầm chỗ khác.

Mỗi dòng của tệp phím là một câu, hết câu thì Enter. Ký hiệu ⌫ là phím xóa lùi.
-From: bắt đầu từ câu thứ mấy. -First: phím bấm trước tiên, để bộ gõ quên từ đang gõ dở.
Dòng cuối in ra là "XONG <số câu>" hoặc "DỪNG <câu dang dở> <lý do>".
Mã thoát: 0 gõ xong, 3 không đưa được cửa sổ lên trên, 4 dừng giữa chừng, 5 máy không lúc nào rảnh.

.EXAMPLE
tests\m0\real_keys.ps1 -App "C:\Program Files\RaiivbovvOffice\DesktopEditors" -Keys telex.txt -First Enter
#>
param(
    [Parameter(Mandatory)][string]$App,
    [Parameter(Mandatory)][string]$Keys,
    [int]$Delay = 12,
    [int]$From = 1,
    [ValidateSet('Enter', 'Escape', 'End')][string]$First = 'End',
    [double]$Idle = 3,
    [int]$Wait = 40
)
$ErrorActionPreference = 'Stop'
if ([Console]::IsOutputRedirected) { [Console]::OutputEncoding = [Text.Encoding]::UTF8 }
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Threading;
public static class RealKeys {
    [StructLayout(LayoutKind.Sequential)] struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Sequential)] struct KEYBDINPUT { public ushort vk, scan; public uint flags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Explicit)] struct UNION { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
    [StructLayout(LayoutKind.Sequential)] struct INPUT { public uint type; public UNION u; }
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
    [DllImport("user32.dll", SetLastError = true)] static extern uint SendInput(uint n, INPUT[] p, int size);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern short VkKeyScanW(char c);
    [DllImport("user32.dll")] static extern uint MapVirtualKeyW(uint code, uint type);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern bool GetCursorPos(out POINT p);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, IntPtr pid);
    [DllImport("user32.dll")] static extern bool AttachThreadInput(uint from, uint to, bool attach);
    [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
    [StructLayout(LayoutKind.Sequential)] struct LASTINPUT { public uint size, time; }
    [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref LASTINPUT p);
    [DllImport("kernel32.dll")] static extern uint GetTickCount();

    // Số giây từ lần cuối có người động vào chuột hoặc bàn phím
    public static double IdleSeconds() {
        var p = new LASTINPUT();
        p.size = (uint)Marshal.SizeOf(typeof(LASTINPUT));
        return GetLastInputInfo(ref p) ? unchecked(GetTickCount() - p.time) / 1000.0 : 0;
    }

    static IntPtr window;
    static POINT mouse;

    static void Key(ushort vk, bool up) {
        var p = new INPUT[1];
        p[0].type = 1;
        p[0].u.ki.vk = vk;
        p[0].u.ki.scan = (ushort)MapVirtualKeyW(vk, 0);
        p[0].u.ki.flags = up ? 2u : 0u;
        if (SendInput(1, p, Marshal.SizeOf(typeof(INPUT))) != 1) throw new InvalidOperationException("Windows không nhận phím, mã " + Marshal.GetLastWin32Error());
    }

    // Đưa cửa sổ lên trên cùng. Windows chỉ cho phép từ chương trình đang nhận phím, nên nối tạm vào luồng của nó.
    public static bool Activate(IntPtr h) {
        window = h;
        if (IsIconic(h)) ShowWindow(h, 9);
        for (int i = 0; i < 10 && GetForegroundWindow() != h; i++) {
            uint me = GetCurrentThreadId(), top = GetWindowThreadProcessId(GetForegroundWindow(), IntPtr.Zero);
            bool joined = top != 0 && top != me && AttachThreadInput(me, top, true);
            SetForegroundWindow(h);
            if (joined) AttachThreadInput(me, top, false);
            Thread.Sleep(150);
        }
        GetCursorPos(out mouse);
        return GetForegroundWindow() == h;
    }

    public static string Problem() {
        POINT now;
        if (GetForegroundWindow() != window) return "cửa sổ thử không còn ở trên cùng";
        if (GetCursorPos(out now) && Math.Abs(now.X - mouse.X) + Math.Abs(now.Y - mouse.Y) > 12) return "chuột vừa bị di chuyển";
        return null;
    }

    public static void Press(ushort vk) { Key(vk, false); Key(vk, true); }

    // Gõ một câu, trả về lý do dừng nếu có
    public static string Type(string text, int delay) {
        foreach (char c in text) {
            string problem = Problem();
            if (problem != null) return problem;
            if (c == '\u232B') Press(8);
            else {
                short k = VkKeyScanW(c);
                if (k == -1 || (k >> 8 & 6) != 0) return "bàn phím hiện tại không có phím '" + c + "'";
                bool shift = (k >> 8 & 1) != 0;
                if (shift) Key(0x10, false);
                Press((ushort)(k & 0xFF));
                if (shift) Key(0x10, true);
            }
            Thread.Sleep(delay);
        }
        return null;
    }
}
'@
$exe = Join-Path (Resolve-Path -LiteralPath $App).Path 'editors.exe'
$p = @(Get-Process editors -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe -and $_.MainWindowHandle -ne 0 })
if ($p.Count -ne 1) { "Cần đúng một cửa sổ của $exe, đang có $($p.Count)"; exit 3 }
$lines = @([IO.File]::ReadAllLines((Resolve-Path -LiteralPath $Keys).Path) | Where-Object { $_ })
$start = Get-Date
while ([RealKeys]::IdleSeconds() -lt $Idle) {
    if (((Get-Date) - $start).TotalSeconds -gt $Wait) { "DỪNG $From máy đang có người dùng"; exit 5 }
    Start-Sleep -Milliseconds 100
}
if (-not [RealKeys]::Activate($p[0].MainWindowHandle)) { "DỪNG $From không đưa được cửa sổ lên trên cùng"; exit 3 }
Start-Sleep -Milliseconds 300
[RealKeys]::Press(@{ Enter = 13; Escape = 27; End = 35 }[$First])
Start-Sleep -Milliseconds 120
for ($n = $From; $n -le $lines.Count; $n++) {
    $problem = [RealKeys]::Type($lines[$n - 1], $Delay)
    if (-not $problem) { $problem = [RealKeys]::Problem() }
    if ($problem) { "DỪNG $n $problem"; exit 4 }
    [RealKeys]::Press(13)
    Start-Sleep -Milliseconds 80
}
"XONG $($lines.Count)"
exit 0
