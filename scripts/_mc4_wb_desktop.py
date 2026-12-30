# -*- coding: utf-8 -*-
"""WorkBuddy 桌面应用（非浏览器）窗口/截图/剪贴板/键鼠辅助；默认只读。
用法:
  python -X utf8 scripts/_mc4_wb_desktop.py --selftest
  python -X utf8 scripts/_mc4_wb_desktop.py --recon logs/tmp/_mc4/_wb_desktop_recon.png
"""
from __future__ import annotations
import argparse, ctypes, ctypes.wintypes as wt, pathlib, subprocess, sys, time, tempfile, os
from PIL import ImageGrab

try:
    ctypes.windll.user32.SetProcessDPIAware()
except Exception:
    pass
user32 = ctypes.windll.user32
TITLE_KEY = "WorkBuddy"


def _proc_exe(pid):
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not h: return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value
    finally:
        k32.CloseHandle(h)
    return ""


def find_window(title_key=TITLE_KEY):
    res = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            pid = wt.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            exe = _proc_exe(pid.value)
            is_wb = ("WorkBuddy-app.exe" in exe) and (title_key.lower() in buf.value.lower() or buf.value.strip() == "WorkBuddy")
            if is_wb:
                rect = wt.RECT(); user32.GetWindowRect(hwnd, ctypes.byref(rect))
                res.append({"hwnd": int(hwnd), "title": buf.value, "pid": int(pid.value),
                            "exe": exe, "rect": [rect.left, rect.top, rect.right, rect.bottom]})
        return True
    user32.EnumWindows(cb, 0)
    return res


def rect_of(hwnd):
    r = wt.RECT(); user32.GetWindowRect(hwnd, ctypes.byref(r))
    return [r.left, r.top, r.right, r.bottom]


def activate(hwnd):
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.3)


def screenshot(hwnd, path):
    activate(hwnd)
    l, t, r, b = rect_of(hwnd)
    img = ImageGrab.grab(bbox=(l, t, r, b))
    path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path, img.size, [l, t, r, b]


def clip_get():
    tmp = pathlib.Path(tempfile.gettempdir()) / "wb_clip_get.txt"
    cmd = "[IO.File]::WriteAllText('%s', (Get-Clipboard -Raw), (New-Object System.Text.UTF8Encoding($false)))" % str(tmp).replace("'", "''")
    subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, timeout=30)
    try:
        return tmp.read_text(encoding="utf-8")
    except Exception:
        return ""


def clip_set(text):
    tmp = pathlib.Path(tempfile.gettempdir()) / "wb_clip_set.txt"
    tmp.write_text(text, encoding="utf-8")
    cmd = "Get-Content -Raw -Encoding UTF8 '%s' | Set-Clipboard" % str(tmp).replace("'", "''")
    subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, timeout=30)


def click(x, y):
    user32.SetCursorPos(int(x), int(y)); time.sleep(0.1)
    user32.mouse_event(2, 0, 0, 0, 0); time.sleep(0.05)
    user32.mouse_event(4, 0, 0, 0, 0); time.sleep(0.1)


def key(vk, up=True):
    user32.keybd_event(vk, 0, 0, 0); time.sleep(0.05)
    if up:
        user32.keybd_event(vk, 0, 2, 0); time.sleep(0.05)


def paste_ctrl_v():
    # Ctrl down, V, Ctrl up
    user32.keybd_event(0x11, 0, 0, 0); time.sleep(0.05)
    user32.keybd_event(0x56, 0, 0, 0); time.sleep(0.05)
    user32.keybd_event(0x56, 0, 2, 0); time.sleep(0.05)
    user32.keybd_event(0x11, 0, 2, 0); time.sleep(0.05)


def press_enter():
    key(0x0D)


def selftest():
    ws = find_window()
    if not ws:
        print("WB_DESKTOP_SELFTEST FAIL no window"); return 1
    w = ws[0]
    ok = w["rect"][2] > w["rect"][0] and w["rect"][3] > w["rect"][1]
    # clipboard read must not crash (do not alter)
    c = clip_get()
    print("WB_DESKTOP_SELFTEST", "PASS" if ok else "FAIL", {"window": w, "clip_chars": len(c)})
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--recon", default="")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if a.recon:
        ws = find_window()
        if not ws:
            print("NO_WB_WINDOW"); return 1
        w = ws[0]
        path, size, rect = screenshot(w["hwnd"], a.recon)
        print("WB_RECON", {"window": w, "size": size, "rect": rect, "saved": str(path)})
        return 0
    print("nothing to do; use --selftest/--recon"); return 0


if __name__ == "__main__":
    raise SystemExit(main())
