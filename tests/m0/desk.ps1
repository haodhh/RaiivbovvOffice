# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Mở và điều khiển cửa sổ của bản đang thử, kể cả trên một màn hình ẩn để không làm phiền người đang dùng máy.

.DESCRIPTION
Đọc từng lệnh JSON trên một dòng của đầu vào, trả lời bằng một dòng JSON. Với -Name, mọi chương trình được mở trên
một desktop riêng của Windows: cửa sổ không hiện ra, không giành bàn phím và không thấy cửa sổ của người dùng.
Không có -Name thì dùng màn hình bình thường. Chỉ đụng tới cửa sổ của các chương trình nằm trong -Folder.
    {"do":"run","exe":"...","args":["..."],"cwd":"..."}   mở chương trình, trả về pid
    {"do":"shell","file":"...","class":"..."}             mở tệp như bấm đúp trong Explorer, bằng loại tệp đã đăng ký
    {"do":"windows"}                                        các cửa sổ đang hiện
    {"do":"dialogs"}                                        chữ trong các hộp thông báo đang chờ trả lời
    {"do":"answer","text":"..."}                            bấm nút mang chữ này trong hộp thông báo
    {"do":"file","file":"..."}                              điền đường dẫn vào hộp Mở hoặc Lưu đang chờ rồi bấm nút chính
    {"do":"shot","handle":123,"file":"..."}                 chụp một cửa sổ Windows ra PNG, kể cả trên màn hình ẩn
    {"do":"size","w":1024,"h":768}                          đổi cỡ cửa sổ chính, w = 0 là phóng to hết màn hình
    {"do":"close"}                                          bấm nút X của mọi cửa sổ chính
    {"do":"count"}                                          số tiến trình còn chạy
#>
param([Parameter(Mandatory)][string]$Folder, [string]$Name = '')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Console]::InputEncoding = New-Object Text.UTF8Encoding $false
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
public class Win { public long Handle; public int Pid; public string Class, Title; public int X, Y, W, H; public bool Owned; }
public static class Desk {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct STARTUPINFO { public int cb; public string reserved, desktop, title; public int x, y, xs, ys, xc, yc, fill, flags; public short show, cb2; public IntPtr r2, i, o, e; }
    [StructLayout(LayoutKind.Sequential)] struct PROCESS_INFORMATION { public IntPtr process, thread; public int pid, tid; }
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct SHELLEXECUTEINFO { public int cb; public uint mask; public IntPtr hwnd; public string verb, file, args, dir; public int show; public IntPtr inst, idList; public string cls; public IntPtr key; public uint hot; public IntPtr icon, process; }
    [DllImport("shell32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool ShellExecuteExW(ref SHELLEXECUTEINFO i);
    delegate bool Visit(IntPtr h, IntPtr p);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr CreateDesktopW(string name, IntPtr dev, IntPtr mode, int flags, uint access, IntPtr sa);
    [DllImport("user32.dll", SetLastError = true)] static extern bool SetThreadDesktop(IntPtr h);
    [DllImport("user32.dll")] static extern bool EnumWindows(Visit f, IntPtr p);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint cmd);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int hh, uint flags);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll")] static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out int pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool CreateProcessW(string app, StringBuilder cmd, IntPtr pa, IntPtr ta, bool inherit, uint flags, IntPtr env, string dir, ref STARTUPINFO si, out PROCESS_INFORMATION pi);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, Visit f, IntPtr p);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, EntryPoint = "SendMessageTimeoutW")] static extern IntPtr ReadText(IntPtr h, uint m, IntPtr w, StringBuilder l, uint flags, uint ms, out IntPtr r);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, EntryPoint = "SendMessageTimeoutW")] static extern IntPtr Select(IntPtr h, uint m, IntPtr w, IntPtr l, uint flags, uint ms, out IntPtr r);
    static IntPtr desk = IntPtr.Zero;
    static string name;

    public static void Open(string n) {
        name = n;
        desk = CreateDesktopW(n, IntPtr.Zero, IntPtr.Zero, 0, 0x10000000, IntPtr.Zero);
        if (desk == IntPtr.Zero) throw new Win32Exception();
    }
    // Cửa sổ và thông điệp chỉ thấy được từ một luồng nằm trên cùng desktop
    static T On<T>(Func<T> f) {
        if (desk == IntPtr.Zero) return f();
        T result = default(T); Exception error = null;
        var t = new Thread(() => { try { if (!SetThreadDesktop(desk)) throw new Win32Exception(); result = f(); } catch (Exception e) { error = e; } });
        t.Start(); t.Join();
        if (error != null) throw error;
        return result;
    }
    static string Quote(string a) {
        if (a.Length > 0 && a.IndexOfAny(" \t\"".ToCharArray()) < 0) return a;
        var s = new StringBuilder("\""); int slashes = 0;
        foreach (char c in a) {
            if (c == '\\') { slashes++; continue; }
            s.Append('\\', c == '"' ? slashes * 2 + 1 : slashes); slashes = 0; s.Append(c);
        }
        return s.Append('\\', slashes * 2).Append('"').ToString();
    }
    public static int Run(string exe, string[] args, string cwd) {
        var line = new StringBuilder(Quote(exe));
        foreach (var a in args) line.Append(' ').Append(Quote(a));
        var si = new STARTUPINFO(); si.cb = Marshal.SizeOf(typeof(STARTUPINFO));
        if (desk != IntPtr.Zero) si.desktop = "WinSta0\\" + name;
        PROCESS_INFORMATION pi;
        if (!CreateProcessW(exe, line, IntPtr.Zero, IntPtr.Zero, false, 0, IntPtr.Zero, string.IsNullOrEmpty(cwd) ? null : cwd, ref si, out pi)) throw new Win32Exception();
        CloseHandle(pi.thread); CloseHandle(pi.process);
        return pi.pid;
    }
    // Explorer chọn chương trình theo loại tệp và đặt thư mục hiện hành là thư mục của tài liệu
    public static bool Shell(string file, string cls) {
        var i = new SHELLEXECUTEINFO(); i.cb = Marshal.SizeOf(typeof(SHELLEXECUTEINFO));
        i.mask = 0x400 | (string.IsNullOrEmpty(cls) ? 0u : 1u); i.verb = "open"; i.file = file; i.dir = System.IO.Path.GetDirectoryName(file); i.show = 1; i.cls = cls;
        if (!ShellExecuteExW(ref i)) throw new Win32Exception();
        return true;
    }
    public static Win[] Windows(int[] pids) {
        return On(() => {
            var found = new List<Win>();
            EnumWindows((h, p) => {
                int pid; GetWindowThreadProcessId(h, out pid);
                if (IsWindowVisible(h) && Array.IndexOf(pids, pid) >= 0) {
                    var t = new StringBuilder(512); var c = new StringBuilder(256); RECT r;
                    GetWindowTextW(h, t, 512); GetClassNameW(h, c, 256); GetWindowRect(h, out r);
                    found.Add(new Win { Handle = (long)h, Pid = pid, Class = c.ToString(), Title = t.ToString(), X = r.L, Y = r.T, W = r.R - r.L, H = r.B - r.T, Owned = GetWindow(h, 4) != IntPtr.Zero });
                }
                return true;
            }, IntPtr.Zero);
            return found.ToArray();
        });
    }
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
    public static bool Shot(long h, string file) {
        return On(() => {
            RECT r; GetWindowRect((IntPtr)h, out r);
            using (var b = new System.Drawing.Bitmap(Math.Max(1, r.R - r.L), Math.Max(1, r.B - r.T))) using (var g = System.Drawing.Graphics.FromImage(b)) {
                IntPtr dc = g.GetHdc(); bool ok = PrintWindow((IntPtr)h, dc, 2); g.ReleaseHdc(dc);
                b.Save(file, System.Drawing.Imaging.ImageFormat.Png); return ok;
            }
        });
    }
    static string TextOf(IntPtr h) { var s = new StringBuilder(2048); IntPtr r; ReadText(h, 0x000D, (IntPtr)2000, s, 2, 1000, out r); return s.ToString(); }
    public static string[] Texts(long h) {
        return On(() => { var found = new List<string>(); EnumChildWindows((IntPtr)h, (c, p) => { if (IsWindowVisible(c)) { var t = TextOf(c); if (t.Length > 0) found.Add(t); } return true; }, IntPtr.Zero); return found.ToArray(); });
    }
    public static bool Press(long h, string text) {
        return On(() => { bool done = false; EnumChildWindows((IntPtr)h, (c, p) => { if (!done && TextOf(c).Replace("&", "") == text) { PostMessageW(c, 0x00F5, IntPtr.Zero, IntPtr.Zero); done = true; } return !done; }, IntPtr.Zero); return done; });
    }
    [DllImport("user32.dll")] static extern int GetDlgCtrlID(IntPtr h);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, EntryPoint = "SendMessageTimeoutW")] static extern IntPtr WriteText(IntPtr h, uint m, IntPtr w, string l, uint flags, uint ms, out IntPtr r);
    // Ô tên tệp có mã 1001 ở hộp Lưu và 1148 ở hộp Mở; nút chính luôn có mã 1
    static void FileBox(long h, out IntPtr edit, out IntPtr ok) {
        IntPtr e = IntPtr.Zero, b = IntPtr.Zero;
        EnumChildWindows((IntPtr)h, (c, p) => {
            var s = new StringBuilder(64); GetClassNameW(c, s, 64); int id = GetDlgCtrlID(c);
            if (s.ToString() == "Edit" && IsWindowVisible(c) && (id == 1001 || id == 1148)) e = c;
            if (s.ToString() == "Button" && id == 1) b = c;
            return true;
        }, IntPtr.Zero);
        edit = e; ok = b;
    }
    // Tên đang nằm trong ô tên tệp, rỗng nếu đây không phải hộp Mở hay Lưu. Windows giấu đuôi tệp thì tên không có đuôi
    public static string FileName(long h) { return On(() => { IntPtr edit, ok; FileBox(h, out edit, out ok); return edit == IntPtr.Zero ? "" : TextOf(edit); }); }
    public static bool PickFile(long h, string file) {
        return On(() => {
            IntPtr edit, ok, r;
            FileBox(h, out edit, out ok);
            if (edit == IntPtr.Zero || ok == IntPtr.Zero) return false;
            // Hộp vừa hiện còn tự điền tên của nó sau đó một lúc: chỉ bấm khi chữ đã đứng yên
            for (int i = 0; i < 12; i++) {
                // Thay chữ như người dùng bôi đen rồi gõ (EM_REPLACESEL), để hộp biết là tên đã đổi; đặt chữ thẳng thì có đời Windows vẫn dùng tên cũ
                if (TextOf(edit) != file) { Select(edit, 0x00B1, IntPtr.Zero, (IntPtr)(-1), 2, 2000, out r); WriteText(edit, 0x00C2, (IntPtr)1, file, 2, 5000, out r); }
                System.Threading.Thread.Sleep(250);
                if (TextOf(edit) != file) continue;
                System.Threading.Thread.Sleep(250);
                if (TextOf(edit) == file) return PostMessageW(ok, 0x00F5, IntPtr.Zero, IntPtr.Zero);
            }
            return false;
        });
    }
    public static bool Close(long h) { return On(() => PostMessageW((IntPtr)h, 0x0010, IntPtr.Zero, IntPtr.Zero)); }
    public static bool Size(long h, int w, int hh) {
        return On(() => { if (w == 0) return ShowWindow((IntPtr)h, 3); ShowWindow((IntPtr)h, 9); return SetWindowPos((IntPtr)h, IntPtr.Zero, 0, 0, w, hh, 0x14); });
    }
}
'@
if ($Name) { [Desk]::Open($Name) }
$root = (Resolve-Path -LiteralPath $Folder).Path.TrimEnd('\') + '\'
function Get-Ours { @(Get-CimInstance Win32_Process -Property ProcessId, ExecutablePath | Where-Object { "$($_.ExecutablePath)".Replace('/', '\').StartsWith($root, 'OrdinalIgnoreCase') } | ForEach-Object { [int]$_.ProcessId }) }
function Get-Dialogs { @([Desk]::Windows([int[]]@(Get-Ours)) | Where-Object { $_.Class -eq '#32770' }) }
function Get-Main { @([Desk]::Windows([int[]]@(Get-Ours)) | Where-Object { -not $_.Owned -and $_.W -gt 300 -and $_.H -gt 200 }) }
[Console]::Out.WriteLine('{"ready":true}')
while ($null -ne ($line = [Console]::In.ReadLine())) {
    if (-not $line.Trim()) { continue }
    try {
        $c = $line | ConvertFrom-Json
        $answer = switch ($c.do) {
            'run' { @{ pid = [Desk]::Run($c.exe, [string[]]@($c.args), "$($c.cwd)") } }
            'shell' { @{ opened = [Desk]::Shell($c.file, "$($c.class)") } }
            'windows' { @{ windows = @([Desk]::Windows([int[]]@(Get-Ours)) | ForEach-Object { @{ handle = $_.Handle; pid = $_.Pid; class = $_.Class; title = $_.Title; x = $_.X; y = $_.Y; w = $_.W; h = $_.H; owned = $_.Owned } }) } }
            'dialogs' { @{ dialogs = @(Get-Dialogs | ForEach-Object { @{ handle = $_.Handle; title = $_.Title.Trim(); name = [Desk]::FileName($_.Handle); texts = @([Desk]::Texts($_.Handle)) } }) } }
            'answer' { @{ pressed = [bool]@(Get-Dialogs | Where-Object { [Desk]::Press($_.Handle, $c.text) }).Count } }
            'file' { @{ picked = [bool]@(Get-Dialogs | Where-Object { [Desk]::PickFile($_.Handle, $c.file) }).Count } }
            'shot' { @{ saved = [Desk]::Shot([long]$c.handle, $c.file) } }
            # Hộp thông báo của Windows tự vẽ chữ, nên chỉ đọc được qua đường dành cho trình đọc màn hình. Chỉ dùng trên màn hình đang hiện
            'read' { Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes; $e = [Windows.Automation.AutomationElement]::FromHandle([IntPtr][long]$c.handle); @{ text = @($e.FindAll('Descendants', [Windows.Automation.Condition]::TrueCondition) | ForEach-Object { $_.Current.Name } | Where-Object { $_ }) -join "`n" } }
            'size' { $m = @(Get-Main); foreach ($w in $m) { [void][Desk]::Size($w.Handle, [int]$c.w, [int]$c.h) }; @{ sized = $m.Count } }
            'close' { $m = @(Get-Main); foreach ($w in $m) { [void][Desk]::Close($w.Handle) }; @{ asked = $m.Count } }
            'count' { @{ count = @(Get-Ours).Count } }
            default { @{ error = "không có lệnh $($c.do)" } }
        }
    } catch { $answer = @{ error = "$($_.Exception.Message)" } }
    [Console]::Out.WriteLine(($answer | ConvertTo-Json -Depth 4 -Compress))
}
