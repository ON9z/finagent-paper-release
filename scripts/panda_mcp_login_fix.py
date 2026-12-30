# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ MCP 授权启动器：⭐ 自动把 authorize 路径改对并打开浏览器。

## 为什么（⚠ 解决"手速"问题）
⛔ **`claude mcp login` 打印的授权 URL 用【根路径 `/authorize`】⇒ 404** ✓
⭐ **正确路径 = `/openapi/v1/oauth/authorize`**（⚠ 已实测 200）✓
⚠ **而 `state` / `code_challenge` 每次运行都不同**（⚠ PKCE 校验器在命令进程里）⇒
⭐ **所以必须【在命令还在等的时候】把路径改对** ⇒ ⚠ 人工抄写容易超时 ✓

## ⚠ 本器做什么
```
⭐ 启动 `claude mcp login panda-trade --no-browser`
⭐ 实时读它的 stdout，抓到授权 URL
⭐ ⭐ 把 `/authorize?` 改成 `/openapi/v1/oauth/authorize?`
⭐ ⭐ 用默认浏览器【自动打开】改好的 URL
⭐ 然后把终端交给用户（⚠ 授权码由用户粘回）
```
⚠ **⛔ 本器不读取、不打印、不转发任何 token / 授权码 / 密码** ✓
"""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys
import threading
import time
import webbrowser

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CLAUDE = r"C:/Users/<USER>\AppData\Roaming\npm\claude.cmd"
URL_RE = re.compile(r"https://www\.pandaaiquant\.com/\S*authorize\S*")
BAD = "https://www.pandaaiquant.com/authorize"
GOOD = "https://www.pandaaiquant.com/openapi/v1/oauth/authorize"


def fix(url: str) -> str:
    """⭐ 只改路径，⚠ 其余参数一字不动"""
    if url.startswith(BAD + "?") or url.startswith(BAD + "&"):
        return GOOD + url[len(BAD):]
    return url


def main() -> int:
    print("══════════════════════════════════════════════════════════════")
    print("MCP 授权启动器（⭐ 自动改 authorize 路径 + 打开浏览器）")
    print("══════════════════════════════════════════════════════════════")
    print("  ⚠ 只改路径：`/authorize` ⇒ `/openapi/v1/oauth/authorize`")
    print("  ⛔ 不读取/不打印 token、授权码、密码")
    print()
    p = subprocess.Popen([CLAUDE, "mcp", "login", "panda-trade", "--no-browser"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", bufsize=1)
    done = threading.Event()

    def pump() -> None:
        assert p.stdout is not None
        for line in p.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            m = URL_RE.search(line)
            if m and not done.is_set():
                done.set()
                raw = m.group(0).rstrip(".,;)")
                good = fix(raw)
                print()
                print("  ⭐ 抓到授权 URL，已把路径改对：")
                print("     %s" % good)
                print("  ⭐ 正在打开浏览器…")
                try:
                    ok = webbrowser.open(good)
                    print("     浏览器打开 = %s" % ("成功" if ok else "⚠ 失败（请手动粘贴上面的 URL）"))
                except Exception as e:                       # noqa: BLE001
                    print("     ⚠ 打开失败：%s" % str(e)[:60])
                print()
                print("  ⭐ 下一步：浏览器里【登录 / MFA / 点授权同意】")
                print("     ⚠ 若浏览器报「无法访问此网站」= 正常（回调只在命令进程里）")
                print("     ⇒ ⭐ 把地址栏那条 URL（含 code=）**粘回本终端**（⛔ 别发别人）")
                print()

    t = threading.Thread(target=pump, daemon=True)
    t.start()
    # ⭐ 把 stdin 交给用户（⚠ 授权码粘回这里）
    try:
        while p.poll() is None:
            line = sys.stdin.readline()
            if not line:
                break
            if p.stdin:
                p.stdin.write(line)
                p.stdin.flush()
    except KeyboardInterrupt:
        print("\n  ⚠ 已取消")
    t.join(timeout=5)
    rc = p.wait()
    print()
    print("  ── 退出码 %d ──" % rc)
    if rc == 0:
        print("  ⭐⭐ 授权成功 ⇒ 下一步跑：`claude mcp get panda-trade`")
    else:
        print("  ⛔ 未成功（⚠ 见上面的输出）")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
