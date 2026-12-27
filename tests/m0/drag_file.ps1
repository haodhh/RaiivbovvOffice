# SPDX-License-Identifier: AGPL-3.0-only
<#
.SYNOPSIS
Kéo một hay nhiều tệp thật từ một cửa sổ khác rồi thả vào một điểm trên màn hình, bằng chuột và phép kéo thả của Windows.

.DESCRIPTION
CDP chỉ gửi được sự kiện kéo thả vào trang web, còn ứng dụng lấy danh sách tệp ở phép kéo thả của Windows. Kịch bản mở một ô vuông nhỏ, bấm giữ
chuột trên đó, kéo tới điểm đã cho rồi thả. Nó chiếm con chuột vài giây, nên chỉ chạy trên máy thử có màn hình đang hiện.
-List là tệp UTF-8 ghi mỗi dòng một đường dẫn, kéo cùng lúc như khi chọn nhiều tệp trong Explorer. -FirstX, -FirstY: bấm vào chỗ này trước khi kéo.
In ra tác dụng mà nơi nhận trả về: Copy, Link, Move, hoặc None khi nơi đó không nhận.
#>
param([Parameter(Mandatory)][string]$List, [Parameter(Mandatory)][int]$X, [Parameter(Mandatory)][int]$Y, [int]$FirstX = -1, [int]$FirstY = -1)
$ErrorActionPreference = 'Stop'
Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing -TypeDefinition @'
using System;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
public static class DragFile {
    [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] static extern void mouse_event(uint flags, int dx, int dy, uint data, IntPtr extra);
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    static void Glide(int x1, int y1, int x2, int y2) { for (int i = 1; i <= 40; i++) { SetCursorPos(x1 + (x2 - x1) * i / 40, y1 + (y2 - y1) * i / 40); Thread.Sleep(15); } }
    public static string Run(string[] files, int x, int y, int firstX, int firstY) {
        SetProcessDPIAware();
        if (firstX >= 0) { Glide(firstX + 60, firstY + 60, firstX, firstY); mouse_event(0x0002, 0, 0, 0, IntPtr.Zero); Thread.Sleep(80); mouse_event(0x0004, 0, 0, 0, IntPtr.Zero); Thread.Sleep(900); }
        string result = "không bấm được vào ô kéo";
        var work = new Thread(() => {
            var box = new Form { FormBorderStyle = FormBorderStyle.None, TopMost = true, ShowInTaskbar = false, StartPosition = FormStartPosition.Manual, Location = new Point(4, 4), Size = new Size(48, 48), BackColor = Color.SteelBlue };
            box.MouseDown += (s, e) => {
                result = box.DoDragDrop(new DataObject(DataFormats.FileDrop, files), DragDropEffects.Copy | DragDropEffects.Move | DragDropEffects.Link).ToString();
                box.Close();
            };
            box.Shown += (s, e) => new Thread(() => {
                Thread.Sleep(500);
                Glide(200, 200, 28, 28);
                mouse_event(0x0002, 0, 0, 0, IntPtr.Zero);
                Thread.Sleep(300);
                Glide(28, 28, x, y);
                for (int i = 0; i < 12; i++) { SetCursorPos(x + i % 3, y + i % 2); Thread.Sleep(60); }
                mouse_event(0x0004, 0, 0, 0, IntPtr.Zero);
                Thread.Sleep(5000);
                try { box.BeginInvoke((Action)box.Close); } catch (InvalidOperationException) { }
            }) { IsBackground = true }.Start();
            Application.Run(box);
        });
        work.SetApartmentState(ApartmentState.STA);
        work.Start();
        return work.Join(20000) ? result : "kéo thả không kết thúc sau 20 giây";
    }
}
'@
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
$files = [string[]]@([IO.File]::ReadAllLines($List, [Text.Encoding]::UTF8) | Where-Object { $_ } | ForEach-Object { (Resolve-Path -LiteralPath $_).ProviderPath })
[DragFile]::Run($files, $X, $Y, $FirstX, $FirstY)
