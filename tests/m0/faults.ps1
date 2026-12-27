# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Gây sự cố có kiểm soát lúc ứng dụng đang lưu, chỉ trên tệp và tiến trình của lượt thử.

.DESCRIPTION
Đọc từng lệnh JSON trên một dòng, trả lời một dòng JSON.
    {"do":"hold","file":"...","lock":"read"}    giữ tệp, không cho đổi tên; lock khóa thêm 64 byte ở giữa để lệnh ghi thất bại,
                                                "all" không cho cả đọc lẫn ghi, "read" vẫn cho đọc. Báo lỗi nếu tệp vẫn đổi tên
                                                hoặc ghi được: khi đó không có sự cố nào cả
    {"do":"free"}                                nhả mọi tệp đang giữ
    {"do":"converter","ms":8000,"after":20}     tắt bộ chuyển x2t khi nó đã chạy được 20 mili giây; chờ nó trong 8000 mili giây
    {"do":"crash","ms":120}                     tắt ngang mọi tiến trình của ứng dụng sau ngần ấy mili giây, như mất điện
    {"do":"crash","when":"temp","file":"..."}   như trên, vào đúng lúc tệp tạm vừa hiện ra cạnh tài liệu: bản mới chưa vào chỗ
    {"do":"crash","when":"swap","file":"..."}   vào đúng lúc tệp tạm vừa biến mất: bản mới vừa vào chỗ
    {"do":"wait"}                                chờ lệnh converter hoặc crash xong: killed là số tiến trình đã thật sự bị tắt, at là lúc
                                                tắt tính bằng mili giây (từ khi bộ chuyển chạy, hoặc từ khi ra lệnh), seen là đã thấy điều đang chờ,
                                                time là lúc tắt theo đồng hồ máy, mili giây từ 1970, cùng thước với Date.now() của trình thử
    {"do":"disk","image":"...","mount":"...","mb":24}    tạo và gắn một ổ đĩa ảo vào thư mục mount (cần quyền quản trị)
    {"do":"detach","image":"..."}               rút ổ đó ra ngay
    {"do":"attach","image":"..."}               cắm lại
#>
param([Parameter(Mandatory)][string]$Folder)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Console]::InputEncoding = New-Object Text.UTF8Encoding $false
Add-Type -TypeDefinition @'
using System;
using System.Diagnostics;
using System.Threading;
public static class Fault {
    [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)] struct Overlapped { public IntPtr a, b; public uint low, high; public IntPtr e; }
    [System.Runtime.InteropServices.DllImport("kernel32.dll", SetLastError = true)] static extern bool LockFileEx(IntPtr file, uint flags, uint reserved, uint low, uint high, ref Overlapped at);
    // Tệp đang giữ mà vẫn đổi tên hay ghi đè được thì lượt thử này không có sự cố nào
    public static string Slack(string path) {
        try { System.IO.File.Move(path, path + ".thu"); System.IO.File.Move(path + ".thu", path); return "vẫn đổi tên được tệp đang giữ"; } catch (System.IO.IOException) { } catch (UnauthorizedAccessException) { }
        try { using (var f = new System.IO.FileStream(path, System.IO.FileMode.Open, System.IO.FileAccess.ReadWrite, System.IO.FileShare.ReadWrite | System.IO.FileShare.Delete)) {
            f.Position = f.Length / 2; int b; try { b = f.ReadByte(); } catch (System.IO.IOException) { b = 0; } f.Position = f.Length / 2; f.WriteByte((byte)b); f.Flush(true); return "vẫn ghi được vào đoạn đang khóa"; } } catch (System.IO.IOException) { } catch (UnauthorizedAccessException) { }
        return "";
    }
    public static bool Lock(System.IO.FileStream f, bool all) { var at = new Overlapped { low = (uint)(f.Length / 2) }; return LockFileEx(f.SafeFileHandle.DangerousGetHandle(), all ? 3u : 1u, 0, 64, 0, ref at); }
    // Rút và cắm ổ đĩa thử thẳng qua Windows: diskpart có lần làm xong việc rồi mới tự hỏng, và mỗi lần gọi mất cả giây
    [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)] struct DiskType { public uint device; public Guid vendor; }
    [System.Runtime.InteropServices.DllImport("virtdisk.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)] static extern uint OpenVirtualDisk(ref DiskType type, string path, uint access, uint flags, IntPtr parameters, out IntPtr handle);
    [System.Runtime.InteropServices.DllImport("virtdisk.dll")] static extern uint AttachVirtualDisk(IntPtr handle, IntPtr security, uint flags, uint provider, IntPtr parameters, IntPtr overlapped);
    [System.Runtime.InteropServices.DllImport("virtdisk.dll")] static extern uint DetachVirtualDisk(IntPtr handle, uint flags, uint provider);
    [System.Runtime.InteropServices.DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
    public static uint Plug(string image, bool plugIn) {
        var type = new DiskType { device = 2, vendor = new Guid("EC984AEC-A0F9-47e9-901F-71415A66345B") }; IntPtr disk;
        uint error = OpenVirtualDisk(ref type, image, 0x000E0000, 0, IntPtr.Zero, out disk);
        if (error != 0) return error;
        error = plugIn ? AttachVirtualDisk(disk, IntPtr.Zero, 4, 0, IntPtr.Zero, IntPtr.Zero) : DetachVirtualDisk(disk, 0, 0);
        CloseHandle(disk);
        return error;
    }
    static Thread worker; static int killed; static double at; static bool seen; static long time;
    public static double At { get { return Math.Round(at, 1); } } public static bool Seen { get { return seen; } } public static long Time { get { return time; } }
    static long Clock() { return (long)(DateTime.UtcNow - new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalMilliseconds; }
    static bool Ours(Process p, string root) { try { return p.MainModule.FileName.StartsWith(root, StringComparison.OrdinalIgnoreCase); } catch { return false; } }
    [System.Runtime.InteropServices.DllImport("kernel32.dll", SetLastError = true)] static extern IntPtr OpenProcess(uint access, bool inherit, int id);
    [System.Runtime.InteropServices.DllImport("kernel32.dll", SetLastError = true)] static extern bool TerminateProcess(IntPtr process, uint code);
    [System.Runtime.InteropServices.DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr handle, uint ms);
    [System.Runtime.InteropServices.DllImport("kernel32.dll")] static extern bool GetExitCodeProcess(IntPtr process, out uint code);
    // Tắt bằng một mã riêng rồi hỏi lại mã thoát: tiến trình tự xong trước đó thì mang mã của nó, và lượt đó không phải là sự cố
    const uint Mine = 0xDEAD;
    static bool Stop(int id) {
        IntPtr p = OpenProcess(0x0001 | 0x00100000 | 0x1000, false, id);     // tắt, chờ, hỏi mã thoát
        if (p == IntPtr.Zero) return false;
        uint code; TerminateProcess(p, Mine); WaitForSingleObject(p, 5000);
        bool done = GetExitCodeProcess(p, out code) && code == Mine; CloseHandle(p); return done;
    }
    public static void Converter(string root, int ms, int after) {
        killed = 0; at = 0; seen = false;
        worker = new Thread(() => {
            var w = Stopwatch.StartNew(); var tried = new System.Collections.Generic.HashSet<int>();
            while (killed == 0 && w.ElapsedMilliseconds < ms) {
                foreach (var p in Process.GetProcessesByName("x2t")) if (!tried.Contains(p.Id) && Ours(p, root)) {
                    tried.Add(p.Id); seen = true; DateTime begun; try { begun = p.StartTime; } catch { continue; }
                    while ((DateTime.Now - begun).TotalMilliseconds < after) { try { if (p.HasExited) break; } catch { break; } Thread.Sleep(1); }
                    var age = (DateTime.Now - begun).TotalMilliseconds; time = Clock(); if (Stop(p.Id)) { killed++; at = age; }
                }
                Thread.Sleep(1);
            }
        });
        worker.Priority = ThreadPriority.Highest; worker.Start();
    }
    public static void Crash(string root, int ms, string when, string file) {
        killed = 0; at = 0; seen = false;
        worker = new Thread(() => {
            var all = new System.Collections.Generic.List<Process>();
            foreach (var name in new[] { "editors", "editors_helper", "DesktopEditors" }) foreach (var p in Process.GetProcessesByName(name)) if (Ours(p, root)) all.Add(p);
            var w = Stopwatch.StartNew();
            if (string.IsNullOrEmpty(when)) { while (w.ElapsedMilliseconds < ms) Thread.Sleep(1); seen = true; }
            else {
                var folder = System.IO.Path.GetDirectoryName(file); Func<bool> temp = () => System.IO.Directory.GetFiles(folder, "~rbv*.tmp").Length > 0;
                while (w.ElapsedMilliseconds < 15000 && !temp()) { }
                seen = w.ElapsedMilliseconds < 15000;
                if (when == "swap") while (w.ElapsedMilliseconds < 15000 && temp()) { }
            }
            at = w.Elapsed.TotalMilliseconds; time = Clock();
            foreach (var p in all) if (Stop(p.Id)) killed++;
            foreach (var p in Process.GetProcessesByName("x2t")) if (Ours(p, root)) Stop(p.Id);
        });
        worker.Priority = ThreadPriority.Highest; worker.Start();
    }
    public static int Wait() { if (worker != null) worker.Join(); worker = null; return killed; }
}
'@
$root = (Resolve-Path -LiteralPath $Folder).Path.TrimEnd('\') + '\'
$held = New-Object System.Collections.ArrayList
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
function Invoke-Disk([string[]]$Lines) {
    if (-not $admin) { throw 'cần quyền quản trị' }
    $script = [IO.Path]::GetTempFileName()
    [IO.File]::WriteAllLines($script, $Lines)
    $said = & diskpart /s $script | Out-String
    $code = $LASTEXITCODE
    Remove-Item -LiteralPath $script
    if ($code) { throw "diskpart $code`: $($said.Trim().Split("`n")[-1])" }
}
[Console]::Out.WriteLine('{"ready":true}')
while ($null -ne ($line = [Console]::In.ReadLine())) {
    if (-not $line.Trim()) { continue }
    try {
        $c = $line | ConvertFrom-Json
        $answer = @{ ok = $true }
        switch ($c.do) {
            'hold' { $f = [IO.File]::Open($c.file, 'Open', 'Read', 'ReadWrite'); [void]$held.Add($f); if ($c.lock -and -not [Fault]::Lock($f, $c.lock -eq 'all')) { throw 'không khóa được đoạn giữa tệp' }; if ($why = [Fault]::Slack($c.file)) { throw $why } }
            'free' { foreach ($f in $held) { $f.Dispose() }; $held.Clear() }
            'converter' { [Fault]::Converter($root, [int]$c.ms, [int]$c.after) }
            'crash' { [Fault]::Crash($root, [int]$c.ms, [string]$c.when, [string]$c.file) }
            'wait' { $n = [Fault]::Wait(); $answer = @{ killed = $n; at = [Fault]::At; seen = [Fault]::Seen; time = [Fault]::Time } }
            'disk' { [void](New-Item -ItemType Directory -Force $c.mount); Invoke-Disk "create vdisk file=`"$($c.image)`" maximum=$([int]$c.mb) type=fixed", "select vdisk file=`"$($c.image)`"", 'attach vdisk', 'create partition primary', 'format fs=ntfs quick', "assign mount=`"$($c.mount)`"" }
            'detach' { if ($e = [Fault]::Plug($c.image, $false)) { throw "không rút được ổ đĩa thử, lỗi $e" } }
            'attach' { if ($e = [Fault]::Plug($c.image, $true)) { throw "không cắm được ổ đĩa thử, lỗi $e" } }
            default { $answer = @{ error = "không có lệnh $($c.do)" } }
        }
    } catch { $answer = @{ error = "$($_.Exception.Message)".Split("`n")[0].Trim() } }
    [Console]::Out.WriteLine(($answer | ConvertTo-Json -Compress))
}
foreach ($f in $held) { $f.Dispose() }
