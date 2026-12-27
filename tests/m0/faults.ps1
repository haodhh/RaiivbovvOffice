# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Gây sự cố có kiểm soát lúc ứng dụng đang lưu, chỉ trên tệp và tiến trình của lượt thử.

.DESCRIPTION
Đọc từng lệnh JSON trên một dòng, trả lời một dòng JSON.
    {"do":"hold","file":"...","lock":"read"}    giữ tệp, không cho đổi tên; lock khóa thêm 64 byte ở giữa để lệnh ghi thất bại,
                                                "all" không cho cả đọc lẫn ghi, "read" vẫn cho đọc
    {"do":"free"}                                nhả mọi tệp đang giữ
    {"do":"converter","ms":8000}                tắt bộ chuyển x2t ngay khi nó chạy, trong ngần ấy mili giây
    {"do":"crash","ms":120}                     tắt ngang mọi tiến trình của ứng dụng sau ngần ấy mili giây, như mất điện
    {"do":"wait"}                                chờ lệnh converter hoặc crash xong, trả về số tiến trình đã tắt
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
    static Thread worker; static int killed;
    static bool Ours(Process p, string root) { try { return p.MainModule.FileName.StartsWith(root, StringComparison.OrdinalIgnoreCase); } catch { return false; } }
    public static void Converter(string root, int ms) {
        killed = 0;
        worker = new Thread(() => { var w = Stopwatch.StartNew(); while (killed == 0 && w.ElapsedMilliseconds < ms) { foreach (var p in Process.GetProcessesByName("x2t")) if (Ours(p, root)) { try { p.Kill(); killed++; } catch { } } Thread.Sleep(1); } });
        worker.Priority = ThreadPriority.Highest; worker.Start();
    }
    public static void Crash(string root, int ms) {
        killed = 0;
        worker = new Thread(() => {
            var all = new System.Collections.Generic.List<Process>();
            foreach (var name in new[] { "editors", "editors_helper", "DesktopEditors" }) foreach (var p in Process.GetProcessesByName(name)) if (Ours(p, root)) all.Add(p);
            var w = Stopwatch.StartNew(); while (w.ElapsedMilliseconds < ms) Thread.Sleep(1);
            foreach (var p in Process.GetProcessesByName("x2t")) if (Ours(p, root)) all.Add(p);
            foreach (var p in all) { try { p.Kill(); killed++; } catch { } }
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
            'hold' { $f = [IO.File]::Open($c.file, 'Open', 'Read', 'ReadWrite'); [void]$held.Add($f); if ($c.lock -and -not [Fault]::Lock($f, $c.lock -eq 'all')) { throw 'không khóa được đoạn giữa tệp' } }
            'free' { foreach ($f in $held) { $f.Dispose() }; $held.Clear() }
            'converter' { [Fault]::Converter($root, [int]$c.ms) }
            'crash' { [Fault]::Crash($root, [int]$c.ms) }
            'wait' { $answer = @{ killed = [Fault]::Wait() } }
            'disk' { [void](New-Item -ItemType Directory -Force $c.mount); Invoke-Disk "create vdisk file=`"$($c.image)`" maximum=$([int]$c.mb) type=fixed", "select vdisk file=`"$($c.image)`"", 'attach vdisk', 'create partition primary', 'format fs=ntfs quick', "assign mount=`"$($c.mount)`"" }
            'detach' { if ($e = [Fault]::Plug($c.image, $false)) { throw "không rút được ổ đĩa thử, lỗi $e" } }
            'attach' { if ($e = [Fault]::Plug($c.image, $true)) { throw "không cắm được ổ đĩa thử, lỗi $e" } }
            default { $answer = @{ error = "không có lệnh $($c.do)" } }
        }
    } catch { $answer = @{ error = "$($_.Exception.Message)".Split("`n")[0].Trim() } }
    [Console]::Out.WriteLine(($answer | ConvertTo-Json -Compress))
}
foreach ($f in $held) { $f.Dispose() }
