# -*- coding: utf-8 -*-
# 清 Windows 文件缓存（standby list）—— 需要管理员。
#
# 为什么要提权：purge standby list 走 NtSetSystemInformation(SystemMemoryListInformation=0x50,
# command=4 MemoryPurgeStandbyList)，它要 SeProfileSingleProcessPrivilege ⇒ 非管理员调用一律
# 返回 0xC0000061 (STATUS_PRIVILEGE_NOT_HELD)。
#
# ⚠ 这是**一次性缓解**，不是解药：这些页是「读过的文件」留下的干净缓存页，
#   只要还有人去读那些大文件，Windows 就会再把它们填回来。真解药是不重复读那 30 GB。
#
# 用法（会弹 UAC）：
#   powershell -NoProfile -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','C:/Users/<USER>\finagent\scripts\_purge_standby_20261107.ps1'"

$ErrorActionPreference = 'Stop'

$src = @'
using System;
using System.Runtime.InteropServices;

public static class MemPurge {
    [StructLayout(LayoutKind.Sequential)]
    public struct TokPriv1Luid { public int Count; public long Luid; public int Attr; }

    [DllImport("kernel32.dll")]
    public static extern IntPtr GetCurrentProcess();
    [DllImport("advapi32.dll", SetLastError = true)]
    public static extern bool OpenProcessToken(IntPtr h, uint acc, out IntPtr tok);
    [DllImport("advapi32.dll", SetLastError = true)]
    public static extern bool LookupPrivilegeValue(string host, string name, out long luid);
    [DllImport("advapi32.dll", SetLastError = true)]
    public static extern bool AdjustTokenPrivileges(IntPtr tok, bool disall, ref TokPriv1Luid st, int len, IntPtr prev, IntPtr rlen);
    [DllImport("ntdll.dll")]
    public static extern uint NtSetSystemInformation(int InfoClass, ref int Info, int Length);

    public static bool Enable(string privilege) {
        IntPtr tok;
        if (!OpenProcessToken(GetCurrentProcess(), 0x0020 | 0x0008, out tok)) return false;
        TokPriv1Luid tp; tp.Count = 1; tp.Attr = 0x0002; tp.Luid = 0;
        if (!LookupPrivilegeValue(null, privilege, out tp.Luid)) return false;
        return AdjustTokenPrivileges(tok, false, ref tp, 0, IntPtr.Zero, IntPtr.Zero);
    }
}
'@

Add-Type -TypeDefinition $src -Language CSharp

$before = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024
"before: FreePhysicalMB = {0:N0}" -f $before

$ok = [MemPurge]::Enable('SeProfileSingleProcessPrivilege')
"SeProfileSingleProcessPrivilege = $ok"

# SystemMemoryListInformation = 80 (0x50) ; MemoryPurgeStandbyList = 4
$cmd = 4
$rc = [MemPurge]::NtSetSystemInformation(0x50, [ref]$cmd, 4)
"NTSTATUS = 0x{0:X8}  (0 = 成功)" -f $rc

Start-Sleep -Seconds 2
$after = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024
"after : FreePhysicalMB = {0:N0}  (delta = {1:+#,0;-#,0;0} MB)" -f $after, ($after - $before)
