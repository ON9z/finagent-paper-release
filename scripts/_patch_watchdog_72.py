# -*- coding: utf-8 -*-
"""A7 #72 —— 从**当前生产** `watchdog.bat` 派生接线后的版本（预备件）。

## 说明头（改前 / 改后 / 不变）

    改前 sha256  6fa6dbb1f8506a18f5565e171b16b6aba7c116877b6061ffaa1671bbfe0dfee9
                 (watchdog.bat, 88 行, 4091 B, 非 ASCII 0, HEAD == 工作区)
    改后 sha256  05ba9da1ddf55db643c40ca345e84fd20d08ecf3ff95875b8be49781522b5b5f
                 (_watchdog_bat_v2.bat.txt, 160 行, 7625 B, 非 ASCII 0)
    **逐字节相同的行数 = 84 / 88**（SequenceMatcher 的 equal 行数；删 4 行、增 76 行）
    改动的 8 个 opcode 位置（before 行号 -> after 行号）：
        insert  17:17 -> 17:18      （新增 set CTL）
        insert  50:50 -> 51:52      （:down 新增 call :prestart）
        replace 51:52 -> 53:54      （timeout 10  -> call :pace 10）
        insert  65:65 -> 67:70      （:killrestart 新增 call :prestart + 2 行注释）
        replace 81:82 -> 86:87      （timeout 3   -> call :pace 3）
        replace 83:84 -> 88:89      （timeout 10  -> call :pace 10）
        replace 86:87 -> 91:92      （timeout 60  -> call :pace 60）
        insert  88:88 -> 93:160     （尾部 handler + 子程序）

    ⚠ 本文件**默认只写预备件**（`scripts/_watchdog_bat_v2.bat.txt`），⛔ 不动 `watchdog.bat`。
       要真正落地必须显式 `--apply`，而 `--apply` 自带「watchdog 在跑就拒绝」的闸门
       （理由见 `docs/fix-plan-guardian.md` §4「部署机制（强制）」：改 watchdog.bat 前必须
       先停 watchdog —— cmd.exe 按字节偏移重读 .bat，边跑边改会跳进垃圾；该危害已实测复现，
       见同目录 `_verify_watchdog_72.py` 的说明头）。

## 本补丁干的两件事（⚠ 不是"一比一替换"）

    1. `pace` —— 4 处 `%SystemRoot%\\System32\\timeout.exe /t N /nobreak >nul`
       换成 `call :pace N`。`timeout.exe` 在没有控制台 stdin 时**实测 0.253s 秒退 / rc=1**
       （请求 60s），而调用方无法从它的返回值区分「睡了」与「秒退」。`pace` 会**量**睡眠时长，
       没睡够返回 1 ⇒ 停机（`goto pacefail`），这是修掉热转的那一半。
    2. `budget` —— `:prestart` 在**每一次 `start /min` 之前**问一次重启预算
       （ALLOW / BACKOFF <sec> / TRIP）。#72 的真实持久缺陷是**重启没有预算**：任何节拍失效
       都退化成热重启，而热重启正是 #76（双 web_server ⇒ 重复下单）的弹药。
       ⚠ **`:down` 与 `:killrestart` 是两条独立的重启路径，两条都接了** —— 只接一条就是
       准则 [17] 的「半个修复」。

## 两个在喂靶里抓到的真 bug（本补丁已修，别再犯）

    (a) **`exit /b 1` 在 `call` 帧里只弹出那一帧。**
        `:pacefail`/`:trip`/`:budgetfail` 是从 `call :prestart` / `call :pace` 的帧里
        `goto` 进去的，`exit /b` 只弹帧 ⇒ 调用方接着 `goto loop` ⇒ **热循环原样回来**。
        实测（上界 15s）：pace 失败分支**把整段上界都在刷屏**，rc 停在 124 而不是停机。
        修 = `exit 1`（终止整个批，实测 rc 变 1、只打一行）。

    (b) **`for /f ... in ('"%PYTHON%" -X utf8 "%CTL%" budget')` 静默产出【空】。**
        cmd 会绞碎以引号开头的命令串，只吐 `文件名、目录名或卷标语法不正确。` ⇒ budget **从未被调用**
        ⇒ 每一次重启都掉进 `:budgetfail`（fail-closed）⇒ **watchdog 每次重启后都退出** ——
        比现状严重一个量级（§199：改坏 = 夜里没人监督）。三种写法实测：
            写法                                   路径无空格   路径有空格
            '%PYTHON% -X utf8 "%CTL%" budget'        OK          FAIL（'C:\\...\\Temp\\wd' 不是内部或外部命令）
            '"%PYTHON%" -X utf8 "%CTL%" budget'      FAIL        FAIL
            'call "%PYTHON%" -X utf8 "%CTL%" budget' OK          OK        <== 采用
        判据 = **命令串的首个 token 不能是引号**，且 exe 路径必须保持带引号（空格安全）。

## 用法

    python scripts/_patch_watchdog_72.py                  # 只写预备件（默认，安全）
    python scripts/_patch_watchdog_72.py --out <path>     # 写到别处
    python scripts/_patch_watchdog_72.py --apply          # ⚠ 真正覆盖 watchdog.bat（有闸门）

## ⚠ 关于预备件路径：`.txt` 那一份**实测被删过**（2026-09-24 16:0x）

    `.gitignore:103` 是 `*.txt` ⇒ `_watchdog_bat_v2.bat.txt` 是 **ignored** 文件
    （`git status` 里是 `!!`，不是 `??`）⇒ 任何 `git clean -X` 式清扫都会带走它。
    实测：该文件在 16:0x 还在（已 sha256 + `check-ignore` 确认），16:1x 再查已**不存在**，
    而同一目录下两个 `.py` 都在 ⇒ 只可能是被「忽略文件」清扫带走（谁跑的**未核**；
    仓里 grep 不到 `git clean`，本会话有 ~40 个 agent 共用这棵树）。
    ⇒ **判据 = 产物必须落在【不被 ignore】的路径上**，否则「已落盘」只是看着像：
      `python scripts/_patch_watchdog_72.py` 可**逐字节**重新派生（已 `cmp` 验证），
      所以**真正的耐久产物是本派生器**，不是那一份 .txt。

    ⇒ 故同时留两份同字节的预备件：
        scripts/_watchdog_bat_v2.bat.txt    ← leader 点名的路径（ignored，易被清扫）
        scripts/_watchdog_bat_v2.bat.prep   ← durable（`git check-ignore` 实测 TRACKED）
    两份**都不是** `*.bat`（`rglob("*.bat")` 不命中）⇒ 不会被当成生产接线。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "watchdog.bat"
DEFAULT_OUT = ROOT / "scripts" / "_watchdog_bat_v2.bat.txt"

# ── 期望值（落盘时实测；用作自证，不符就拒绝输出）──
EXPECT_APPLIED_SHA256 = "05ba9da1ddf55db643c40ca345e84fd20d08ecf3ff95875b8be49781522b5b5f"


def TIMEOUT(sec: str) -> str:
    return "%SystemRoot%\\System32\\timeout.exe /t " + sec + " /nobreak >nul\n"


START = 'start /min "" "%PYTHON%" -m src.web_server\n'

R1_OLD = "set PROBE=C:/Users/<USER>\\finagent\\scripts\\watchdog_probe.py\n"
R1_NEW = R1_OLD + "set CTL=C:/Users/<USER>\\finagent\\scripts\\watchdog_ctl.py\n"

R2_OLD = ('echo [%date% %time:~0,5%] Server DOWN - restarting...>> "%LOG%"\n'
          + START + TIMEOUT("10") + "goto wait\n")
R2_NEW = ('echo [%date% %time:~0,5%] Server DOWN - restarting...>> "%LOG%"\n'
          + "call :prestart\n" + START + "call :pace 10\n" + "goto wait\n")

R3_OLD = (":killrestart\n"
          "REM ASCII ONLY -- see the NOTE at the top of this file. "
          "Non-ASCII here corrupts parsing.\n")
R3_NEW = (":killrestart\n"
          "REM Budget FIRST, then kill-listeners, then start "
          "(docs/fix-plan-guardian.md section 3):\n"
          "REM on TRIP we exit WITHOUT killing -- a degraded but running server "
          "beats none.\n"
          "call :prestart\n"
          "REM ASCII ONLY -- see the NOTE at the top of this file. "
          "Non-ASCII here corrupts parsing.\n")

R4_OLD = (TIMEOUT("3") + START + TIMEOUT("10") + "\n:wait\n"
          + TIMEOUT("60") + "goto loop\n")
R4_NEW = ("call :pace 3\n" + START + "call :pace 10\n" + "\n:wait\n"
          + "call :pace 60\n" + "goto loop\n")

TAIL = """
REM ======== A7 #72: paced tick + restart budget (scripts/watchdog_ctl.py) ========
REM NOTE: the three stop handlers below use `exit 1`, NOT `exit /b 1`. They are
REM   reached from inside the call frames of :prestart / :pace, and `exit /b` only
REM   pops the call frame -- the caller then falls through to `goto loop` and the
REM   hot loop comes straight back. Measured in the harness: with `exit /b 1` the
REM   pace-failure branch printed for the whole 15s bound instead of stopping.
REM Why: `timeout.exe /t N /nobreak` returns rc=1 IMMEDIATELY when it has no console
REM   input handle, and the caller CANNOT tell that apart from a real sleep. A dead tick
REM   therefore degenerates into a hot restart loop -- and a hot restart is exactly the
REM   ammunition for #76 (two web_server instances => duplicate orders). The persistent
REM   defect is that restarts had NO budget at all; watchdog_ctl.py is that budget, and
REM   until now nothing called it.
REM :pace N   sleeps N seconds and MEASURES the sleep. rc=1 => it did not really sleep
REM           (<80%) => stop the watchdog instead of spinning. A tick that merely "looks
REM           slept" is the one failure we cannot see from the caller side.
REM :prestart asks the restart budget before every start. Verdicts (exactly one
REM           machine-readable stdout line; thresholds live in watchdog_ctl.py, not here):
REM             ALLOW         -> start now
REM             BACKOFF <sec> -> sleep <sec> (measured), then start
REM             TRIP          -> exit; a human runs `watchdog_ctl.py reset`
REM           Unreadable or empty output falls through to :budgetfail (fail CLOSED): an
REM           unparseable budget must never silently degrade into "no budget".

:prestart
set "_DEC="
set "_BSEC="
REM NOTE: the command string below MUST start with a token that is not a quote.
REM   `for /f ... in ('"prog" args')` makes cmd strip the outer quotes and then choke
REM   ("The filename, directory name, or volume label syntax is incorrect"), so the
REM   budget line never arrives and EVERY restart would hit :budgetfail. Measured in
REM   the harness. Leaving %PYTHON% unquoted also works but breaks if the path ever
REM   contains a space (measured). `call "prog" args` is the form that survives both.
for /f "tokens=1,2" %%A in ('call "%PYTHON%" -X utf8 "%CTL%" budget') do (
    set "_DEC=%%A"
    set "_BSEC=%%B"
)
if "%_DEC%"=="ALLOW" goto :eof
if "%_DEC%"=="BACKOFF" goto budget_backoff
if "%_DEC%"=="TRIP" goto trip
goto budgetfail

:budget_backoff
REM Seconds come from watchdog_ctl's BACKOFF_LADDER -- do not hardcode 30/60 in here.
call :pace %_BSEC%
goto :eof

:pace
"%PYTHON%" -X utf8 "%CTL%" pace %1
if errorlevel 1 goto pacefail
goto :eof

:trip
echo [%date% %time:~0,5%] Watchdog restart budget TRIP - exiting, human review needed
echo [%date% %time:~0,5%] Watchdog restart budget TRIP - exiting, human review needed>> "%LOG%"
echo [%date% %time:~0,5%] To recover: watchdog_ctl.py reset>> "%LOG%"
exit 1

:pacefail
echo [%date% %time:~0,5%] Watchdog pace FAILED - tick did not really sleep, exiting to avoid hot-loop
echo [%date% %time:~0,5%] Watchdog pace FAILED - tick did not really sleep, exiting to avoid hot-loop>> "%LOG%"
exit 1

:budgetfail
echo [%date% %time:~0,5%] Watchdog budget unreadable - refusing to restart (fail closed)
echo [%date% %time:~0,5%] Watchdog budget unreadable - refusing to restart (fail closed)>> "%LOG%"
exit 1
"""


def build(src_text: str) -> str:
    """把 4 处替换 + 尾部子程序作用到 `src_text`。**要求每处恰好命中 1 次**，否则拒绝。"""
    out = src_text
    for name, old, new in (("R1", R1_OLD, R1_NEW), ("R2", R2_OLD, R2_NEW),
                           ("R3", R3_OLD, R3_NEW), ("R4", R4_OLD, R4_NEW)):
        n = out.count(old)
        if n != 1:
            raise SystemExit("PATCH ABORT: %s 命中 %d 次（必须恰好 1 次）" % (name, n))
        out = out.replace(old, new, 1)
    out = out.replace(R4_NEW, R4_NEW + TAIL, 1)

    # 自证：调用点计数 + 非 ASCII。⚠ 只 grep `timeout.exe` 会假红 —— 新版本的注释里
    # 有这个词（grep 命中 != 代码存在）。判据必须落在**调用路径**上。
    checks = [
        (out.count("%SystemRoot%\\System32\\timeout.exe"), 0, "timeout.exe 调用点"),
        (out.count("call :pace"), 5, "call :pace 次数"),
        (out.count("call :prestart"), 2, "call :prestart 次数（= 2 条重启路径）"),
        (out.count('for /f "tokens=1,2" %%A in (\'call "%PYTHON%"'), 1, "budget 的 for /f 写法"),
        (out.count("start /min"), 2, "start /min 次数（应与 prestart 数一致）"),
    ]
    for got, want, label in checks:
        if got != want:
            raise SystemExit("PATCH ABORT: %s = %d，期望 %d" % (label, got, want))
    out.encode("ascii", errors="strict")     # 非 ASCII 直接抛
    return out


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def atomic_write_bytes(target, data: bytes) -> None:
    """原子覆写 `target`：写 `<target>.tmp<pid>` → flush + `os.fsync` → `os.replace`。

    判据 = 本函数被打断在**任意一点**，`target` 要么是旧内容、要么是新内容，**不存在中间态**：
    `os.replace` 是同一卷上的原子改名，在此之前它**从不**写到 `target` 上；中途失败只留下
    一个 tmp 垃圾，被 `except` 清掉（硬杀进程时 tmp 会残留，但 target 仍完好）。

    ⚠ 为什么必须这样写：`--apply` 覆写的 `watchdog.bat` **正被 cmd.exe 按字节偏移重读**
    （本文件说明头 §21-25）。原地 `write_bytes` 先截断再写 ⇒ 任何中断（超时/被移后台/被杀）
    都留下**半写的 .bat**，下一次重读就跳进错位行 —— 比"没落地"坏得多。

    ⚠ **tmp 名必须恰好是 `.tmp<pid>`**（`⛔ 不是 `.tmp-<pid>-<ts>`，也不是 `.tmp`）：
    本仓已有的回收器 `src/utils/atomic_state.cleanup_stale_tmps` 只认
    `re.search(r"\\.tmp(\\d+)$", f)` —— **`.tmp` 后必须紧跟数字并到串尾**，
    且「后缀不是 pid 的 ⇒ ⛔ 不碰」是**它钉住的默认拒绝**（`tests/test_atomic_state.py:212`）。
    ⇒ 名字带 `-`/`-<ts>` 的 tmp 对那个回收器是**不存在**的：硬杀残留会**无人可回收**地累积
    （准则 13：守卫每一秒都看起来在工作，却漏掉它结构上认不出的每一个对象）。
    实测：同名陈旧 tmp 三形态喂 `cleanup_stale_tmps(min_age_seconds=3600)` ⇒
    只有 `.tmp<pid>` 被回收，`.tmp-<pid>-<ts>` 与 `.tmp<pid>-<ts>` 都留存。
    ⚠ 代价：同一进程内两次并发写会共用同一 tmp 名。本处是**单线程一次性**调用
    （`--apply`），且派生结果**确定性**（同源同字节）⇒ 无丢失更新语义，见下。
    ⚠ 顺带记：本函数**不**加跨进程锁。`--apply` 的闸门已要求 watchdog 已停；两个并发
    `--apply` 的产物**逐字节相同**（`build()` 是纯函数）⇒ 后写覆盖先写是**无害**的，
    锁要防的「丢失更新」在这里**不存在** ⇒ 加锁只会在仓根多留一个 `watchdog.bat.lock`。
    """
    target = pathlib.Path(target)
    tmp = target.with_name("%s.tmp%d" % (target.name, os.getpid()))
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())        # 落到盘再改名：断电/杀进程后不留空文件
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def watchdog_running() -> list:
    """返回命令行含 watchdog.bat 的 cmd.exe 进程（PID, 启动时间）。判据取**命令行**，
    不取「心跳新鲜度」那种代理量（准则 [16]）。"""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='cmd.exe' or Name='wscript.exe'\" | "
          "Where-Object { $_.CommandLine -like '*watchdog.bat*' } | "
          "ForEach-Object { \"$($_.ProcessId) $($_.CreationDate)\" }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, timeout=60,
                           encoding="utf-8", errors="replace")
    except Exception as e:                                      # noqa: BLE001
        return ["<查不出来: %s>" % e]
    return [ln for ln in (r.stdout or "").splitlines() if ln.strip()]


def main() -> int:
    # 本机 console 是 GBK（项目已知坑）：不 reconfigure ⇒ 打印 ⇒/⛔ 之类符号直接
    # UnicodeEncodeError 崩掉。附带好处 = 决策还没做就崩，看起来像「跑过了」。
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:                                       # noqa: BLE001
            pass

    ap = argparse.ArgumentParser(description="A7 #72 watchdog.bat 接线预备件派生器")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--apply", action="store_true",
                    help="⚠ 真正覆盖 watchdog.bat（默认拒绝：watchdog 在跑就停手）")
    a = ap.parse_args()

    src_text = SRC.read_text(encoding="ascii")
    before = sha256(src_text)
    out_text = build(src_text)
    after = sha256(out_text)

    print("改前 sha256 %s  (%d 行, %d B)" % (before, src_text.count("\n"), len(src_text)))
    print("改后 sha256 %s  (%d 行, %d B)" % (after, out_text.count("\n"), len(out_text)))
    if before != "6fa6dbb1f8506a18f5565e171b16b6aba7c116877b6061ffaa1671bbfe0dfee9":
        print("⚠ 改前 sha256 与说明头记录不符 —— 生产文件已变，落地前请重跑验证")

    # ── --apply 的闸门：先查，**再写**（顺序反了就会"写完才被拒"）──
    if a.apply:
        running = watchdog_running()
        if running:
            print("⛔ 拒绝 --apply：检测到 watchdog 正在运行：")
            for ln in running:
                print("     PID/CreatedAt: %s" % ln)
            print("   理由: docs/fix-plan-guardian.md §4「部署机制（强制）」—— 改 watchdog.bat 前"
                  "必须先停 watchdog（cmd.exe 按字节偏移重读 .bat，边跑边改会跳进垃圾）。")
            print("   该危害已实测复现：见 scripts/_verify_watchdog_72.py 说明头。")
            return 2
        if after != EXPECT_APPLIED_SHA256:
            print("⛔ 拒绝 --apply：改后 sha256 与 EXPECT_APPLIED_SHA256 不符（内容漂了）")
            return 3
        try:
            atomic_write_bytes(SRC, out_text.encode("ascii"))
        except OSError as e:
            # ⚠ 2026-09-25 加（独立分片实测）：目标被别的进程【持有】时 `os.replace` 会
            #   PermissionError[WinError 5]，而**旧写法（原地截断覆写）在同一条件下会成功**
            #   ⇒ 这是【fail-closed】，方向正确（被持有正是 cmd.exe 跑着的形态）；
            #   但原来它是一条**裸 traceback + rc=1**，与其它拒绝路径（中文说明 + rc=2/3）不一致
            #   ⇒ 补上 handler，让「为什么没写」可读，并给它一个**独立的退出码**。
            print("⛔ 拒绝 --apply：原子改名失败（目标很可能正被别的进程持有）")
            print("   底层错误: %s: %s" % (type(e).__name__, e))
            print("   判据: os.replace 在目标被持有时会失败；原地覆写在同条件下【会成功】")
            print("         ⇒ 本闸门是 fail-closed。请先停持有者（见 docs/fix-plan-guardian.md §4）。")
            print("   副作用: 已在异常路径回收 tmp；watchdog.bat 未变。")
            return 4
        print("✅ 已覆盖 %s（回退 = git checkout -- watchdog.bat）" % SRC)
        return 0

    target = pathlib.Path(a.out)
    # ⚠ 2026-09-25 改（独立分片指出）：这条路径原来用的是**非原子**的 `write_bytes`
    #   （open(mode="wb") 先截断）⇒ 被打断会留下**半写的 `.prep`**。
    #   而本文件说明头（:70-72）自述 `.prep` 是**耐久产物**、可逐字节重新派生
    #   ⇒ 让「耐久产物」自己不是原子写的，是**半个修复**（准则 17）。复用同一个函数，零新增机制。
    atomic_write_bytes(target, out_text.encode("ascii"))
    print("已写预备件: %s" % target)
    print("（未加 --apply ⇒ watchdog.bat 未被触碰，符合默认拒绝）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
