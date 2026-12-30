# -*- coding: utf-8 -*-
"""账本 `77` + `#199` —— 从**当前生产** `watchdog.bat` 派生接线后的版本（预备件）。

## 说明头（改前 / 改后 / 不变）

本派生器**纯函数式**地作用在当时的 `watchdog.bat` 上：6 处**锚点**（每处必须恰好命中 1
次，否则 ABORT）+ 一组**落盘自证**（调用点计数 / 非 ASCII）。`--apply` 自带闸门。

    [1] `set DUMPER=...watchdog_pyspy_dump.py`   —— 新增（`#199` 的 helper）
    [2] 主循环派发：插 `if "%errorlevel%"=="13" goto post_market_skip`
        （⚠ 在 `if errorlevel 2` **之前** —— 见下「顺序」与「为什么 13 不是 3」）
    [3] `:down` / `:frozen` / `:hang` **三条进程外重启路各加一句**
        `call :post_market_guard` + `if not errorlevel 1 goto post_market_skip`
        （⚠ 账本 `77` 的修法逐字点名**三处**；本条落成三处）
    [4] `:killrestart` 的 `"%PYSPY%" dump --pid %%P >> "%STACKLOG%" 2>&1`
        ⇒ `call "%PYTHON%" -X utf8 "%DUMPER%" %%P "%STACKLOG%"`（真超时上界）
    [5] `:killrestart` 末尾补 `goto wait`，其后插入 `:post_market_skip` 处理器
    [6] 新增子程序 `:post_market_guard`（放在 `:pace` 前）

## ⛔⛔ 为什么盘后码是 **13** 而不是 3，而且必须**精确比较**（2026-10-06 实测，别改回去）

    cmd.exe **自己**会用小的非零码表示「命令没能跑起来」。同机实测（喂已知坏输入）：
        "C:\\no\\such\\python.exe" x.py   （父目录不存在） ⇒ ERRORLEVEL = **3**
        "C:\\nope.exe" / 裸未知命令                        ⇒ ERRORLEVEL = **9009**
    ⇒ 若盘后码取 3，则「**解释器没了**」与「**盘后窗口**」退出码**同为 3**
      ⇒ .bat 把**解释器缺失**读成盘后 ⇒ **看守者永久静默、不再重启**，而它每一秒都
        看起来在工作（准则 13/18 那一类）。⇒ 取 **13**（cmd 启动失败集之外）。
    ⇒ 且**必须** `if "%errorlevel%"=="13"`（精确）：
      `if errorlevel 13` 的语义是 **`rc >= 13`** ⇒ **9009 会命中** ⇒ 同一个洞原样回来。

## 为什么 [2] 的**顺序**也是正确性

    probe 码: 0=ok  1=frozen  2=hang  13=post_market
    `if errorlevel N` 判 **`errorlevel >= N`** ⇒ 若 `if errorlevel 2` 写在前面,
    rc=13 会先命中 2（13>=2）⇒ 盘后照样走 `:hang` ⇒ 重启。
    ⇒ 唯一正确写法 = **从大到小**：先 13、再 2、再 1。
    等价地：**任何 `>= N` 的测试，都不能排在「精确等于」的测试前面**。
    这条已喂靶：`logs/tmp/_feedtarget_bat.py` 在**路径改写的副本**上跑真 probe，
    逐码断言，并带一条【顺序写错】的反向对照（证明这道判据真的会红）。

## 为什么 `:down` 那一处**必须**有，而另两处是「保险」

    `:frozen`/`:hang` **只**能从主循环的 `if errorlevel 1/2` 到达，而 probe 在
    `post_market_active` 时**先**返回 13 ⇒ 那两条在盘后**结构性不可达**
    ⇒ 那里的 guard 平时**不执行**（⚠ 这是**保险**，不是承重件；保险丝是 [2] 的 13）。
    `:down` 是**例外**：它由 `netstat` 驱动（`if %errorlevel% neq 0 goto down`），
    **不经过 probe** ⇒ 盘后窗口里 netstat 抖动一下就会 kill+restart
    ⇒ 实测 4 次窗口内重启里 **3 次**是这条路（`Server DOWN`）⇒ 它才是承重的那处。
    ⭐ 三处都写，是因为账本 `77` 的修法**逐字点名三处**；⛔ 但别把 `:frozen`/`:hang`
    那两句误读成承重件 —— 真承重的是 [2] 的 13（判据已写进本文件与
    `watchdog_probe.py` 的 docstring）。

## 落地（⚠ 强制：改 watchdog.bat 前必须先停 watchdog）

    python -X utf8 scripts/_patch_watchdog_77_199.py            # 只写预备件（默认，安全）
    python -X utf8 scripts/_patch_watchdog_77_199.py --apply    # ⚠ 真覆盖（有闸门）

    ⚠ `--apply` 的闸门**照抄** `_patch_watchdog_72.py`：watchdog 在跑就拒绝（rc=2）。
      理由（那里逐字）: `docs/fix-plan-guardian.md` §4「部署机制（强制）」—— cmd.exe
      **按字节偏移重读 .bat**，边跑边改会跳进垃圾；该危害已实测复现。
    ⚠ 2026-10-06 实测：本机 **PID 11660**（`cmd.exe /c ...watchdog.bat __hidden__`）在跑
      ⇒ `--apply` 会**如实拒绝**（rc=2）。**本派生器不绕开它**（准则 [15]：⛔ 不拆那条路径）。

## ⚠ 产物路径（照抄 `_patch_watchdog_72.py` 的教训，别只写一份）

    `.gitignore:114` 是 `*.txt` ⇒ `scripts/_watchdog_bat_v3.bat.txt` **是 ignored**
    （实测被 `git clean -X` 式清扫带走过一次）⇒ 同时写一份 `.prep`（不匹配任何 ignore 规则）。
    两份都**不是** `*.bat`（`rglob("*.bat")` 不命中）⇒ 不会被当成生产接线。
    ⭐ **真正的耐久产物是本派生器**（可逐字节重新派生两份 .txt/.prep）。

## ⚠⚠ 标签可达性：LF-only 的 .bat 会**丢掉**某些 `goto` 目标（2026-10-06 实测，新发现）

    `watchdog.bat` 是 **LF-only**（实测 `160 LF / 0 CRLF`）。本机实测：cmd.exe 读
    LF-only 的 .bat 时，**label 的字节偏移落在某个 6 字节窗口里就无法被 `goto` 找到**
    ⇒ 报「系统找不到批处理标签」并**中止整个 .bat**。

    喂靶（`logs/tmp/` 里的一次性脚本，判据可复跑）：
        扫 label 偏移 59..2599（2541 个位置 × 2 种行宽网格）：
            LF  : **30/2541 失败**，窗口 = 偏移 ≡ 25..30 (mod 512)，**行宽 21B 与 37B 结果逐字相同**
                  ⇒ 只取决于**标签的字节偏移**，与行内容/行宽无关
            CRLF: **0/2541 失败**（同一形状、同一起止 ⇒ 换行符就是那个变量）
    ⭐ 这不是理论风险：本派生器的**路径改写副本**(`logs/tmp/_feedtarget_dispatch.bat`, LF)
      真的丢了 `:do_nointerp`（偏移 834）—— 而把那一行**往后挪 8 字节**就恢复了
      ⇒ 同一文件里「差 1 个字节就可达 / 不可达」。

    ⇒ **本派生器因此带一道判据**（`label_reachability`，见下）：把产出**逐字节等长中性化**
      后，对每一个 `goto`/`call :` 目标真的喂一遍 `goto <目标>`，断言 cmd **没有**报
      「找不到批处理标签」。⚠ **长度等长**是关键 —— 被测的就是字节偏移，改长度=换被试对象。
      ⭐ 已知坏样本必须能红：`--check logs/tmp/_feedtarget_dispatch.bat` 必须报 LOST。

    ⚠ 为什么**不**改成 CRLF 一了百了：本仓 `core.autocrlf=true` 且 `git ls-files --eol`
      显示 `watchdog.bat` 是 `w/lf` ⇒ 写 CRLF 进工作区，`git add` 会归一成 LF 进索引，
      下次 checkout 又变回来（`autocrlf=true` 时 checkout 转 CRLF）⇒ **落盘形态会被 git 悄悄改**
      ⇒ 不能把正确性押在换行符上。✅ 判据留在**可达性**上，与换行符无关。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "watchdog.bat"
OUT_TXT = ROOT / "scripts" / "_watchdog_bat_v3.bat.txt"
OUT_PREP = ROOT / "scripts" / "_watchdog_bat_v3.bat.prep"

DUMPER = r"C:/Users/<USER>\finagent\scripts\watchdog_pyspy_dump.py"
START = 'start /min "" "%PYTHON%" -m src.web_server\n'
ECHO_PM = ('echo [%date% %time:~0,5%] post_market active - skipping restart this tick\n'
           'echo [%date% %time:~0,5%] post_market active - skipping restart this tick>> "%LOG%"\n')
# 三条进程外重启路共用的一对句子（⛔ 一个字都别改，CHECKS 按字面数它）
GUARD_CALL = "call :post_market_guard\n"
GUARD_TEST = "if not errorlevel 1 goto post_market_skip\n"

REPL = [
    # [1] new DUMPER var
    (r"set CTL=C:/Users/<USER>\finagent\scripts\watchdog_ctl.py",
     r"set CTL=C:/Users/<USER>\finagent\scripts\watchdog_ctl.py" + "\n"
     r"set DUMPER=" + DUMPER),

    # [2] dispatch: rc=13 (post-market) tested FIRST, and by EXACT match
    ("REM Port up: probe daemon liveness. exit 0=ok 1=frozen 2=hang.\n"
     '"%PYTHON%" "%PROBE%"\n'
     "if errorlevel 2 goto hang\n"
     "if errorlevel 1 goto frozen\n"
     "goto wait",
     "REM Port up: probe daemon liveness. exit 0=ok 1=frozen 2=hang 13=post_market.\n"
     "REM   EXACT match, and the code is 13, ON PURPOSE: cmd.exe itself returns 3\n"
     "REM   for \"path not found\" and 9009 for \"command not found\" (both measured),\n"
     "REM   so a code of 3 would make a MISSING INTERPRETER look like the post-market\n"
     "REM   window and the watchdog would silently stop restarting. Keep it exact:\n"
     "REM   `if errorlevel 13` means rc >= 13, which 9009 would also satisfy.\n"
     "REM   It must also stay the FIRST test -- `if errorlevel 2` would match 13.\n"
     '"%PYTHON%" "%PROBE%"\n'
     'if "%errorlevel%"=="13" goto post_market_skip\n'
     "if errorlevel 2 goto hang\n"
     "if errorlevel 1 goto frozen\n"
     "goto wait"),

    # [3a] :frozen  (belt-and-braces; the probe's rc=13 is the load-bearing gate)
    (":frozen\n"
     'echo [%date% %time:~0,5%] Daemon FROZEN (stale last_tick) - killing and restarting web_server...\n'
     'echo [%date% %time:~0,5%] Daemon FROZEN (stale last_tick) - killing and restarting web_server...>> "%LOG%"\n'
     "goto killrestart",
     ":frozen\n"
     "REM Belt-and-braces (accounting 77): the rc=13 test above already keeps this\n"
     "REM   path out of the post-market window; this guard survives a later edit of\n"
     "REM   that mapping. Same at :hang. Ask liveness BEFORE killing anything.\n"
     + GUARD_CALL + GUARD_TEST +
     'echo [%date% %time:~0,5%] Daemon FROZEN (stale last_tick) - killing and restarting web_server...\n'
     'echo [%date% %time:~0,5%] Daemon FROZEN (stale last_tick) - killing and restarting web_server...>> "%LOG%"\n'
     "goto killrestart"),

    # [3b] :hang
    (":hang\n"
     'echo [%date% %time:~0,5%] Web server HUNG (liveness timeout) - killing and restarting...\n'
     'echo [%date% %time:~0,5%] Web server HUNG (liveness timeout) - killing and restarting...>> "%LOG%"\n'
     "goto killrestart",
     ":hang\n"
     "REM Belt-and-braces (accounting 77) -- see :frozen above. NOTE: a probe that\n"
     "REM   cannot reach the server also returns 1 here, which fails OPEN to restart.\n"
     + GUARD_CALL + GUARD_TEST +
     'echo [%date% %time:~0,5%] Web server HUNG (liveness timeout) - killing and restarting...\n'
     'echo [%date% %time:~0,5%] Web server HUNG (liveness timeout) - killing and restarting...>> "%LOG%"\n'
     "goto killrestart"),

    # [3c] :down -- netstat-driven, does NOT pass the probe => this one is load-bearing
    (":down\n"
     'echo [%date% %time:~0,5%] Server DOWN - restarting...\n'
     'echo [%date% %time:~0,5%] Server DOWN - restarting...>> "%LOG%"\n'
     "call :prestart\n" + START + "call :pace 10\ngoto wait",
     ":down\n"
     "REM Port 8888 is not listening -- but a transient netstat miss can happen while the\n"
     "REM   server is UP and running the post-market pipeline (3 of the 4 measured in-window\n"
     "REM   restarts were \"Server DOWN\"). THIS path is netstat-driven, so it does NOT pass\n"
     "REM   the probe: ask liveness here. If the post-market window is active, skip this\n"
     "REM   tick -- a kill+restart would collide with the pipeline writing to the DB\n"
     "REM   (database is locked). If the server is really down the probe cannot answer;\n"
     "REM   :post_market_guard then returns 1 and we restart as before (fail open).\n"
     + GUARD_CALL + GUARD_TEST +
     'echo [%date% %time:~0,5%] Server DOWN - restarting...\n'
     'echo [%date% %time:~0,5%] Server DOWN - restarting...>> "%LOG%"\n'
     "call :prestart\n" + START + "call :pace 10\ngoto wait"),

    # [4] py-spy dump under a REAL timeout bound (#199)
    ('    if exist "%PYSPY%" "%PYSPY%" dump --pid %%P >> "%STACKLOG%" 2>&1',
     "    REM py-spy runs under a REAL timeout (scripts/watchdog_pyspy_dump.py, backlog 199):\n"
     "    REM   --nonblocking is NOT a give-up bound, so a blocking dump would stall the\n"
     "    REM   heartbeat loop and a 2nd watchdog would spawn. The helper bounds it.\n"
     '    if exist "%PYSPY%" call "%PYTHON%" -X utf8 "%DUMPER%" %%P "%STACKLOG%"'),

    # [5] end :killrestart explicitly; add :post_market_skip before :wait
    ("call :pace 3\n" + START + "call :pace 10\n\n:wait\ncall :pace 60\ngoto loop",
     "call :pace 3\n" + START + "call :pace 10\ngoto wait\n"
     "\n"
     ":post_market_skip\n"
     "REM The post-market pipeline is running and writing to the DB -- do NOT\n"
     "REM   kill+restart now. Re-check next tick; the heartbeat keeps refreshing here,\n"
     "REM   so no sibling watchdog will spawn.\n"
     + ECHO_PM + "goto wait\n"
     "\n"
     ":wait\ncall :pace 60\ngoto loop"),

    # [6] :post_market_guard subroutine, inserted before :pace
    (":pace\n" '"%PYTHON%" -X utf8 "%CTL%" pace %1',
     ":post_market_guard\n"
     "REM Ask /api/liveness whether the post-market window is active.\n"
     "REM   rc 0 = active (caller must SKIP the restart), 1 = not/unknown (proceed).\n"
     "REM   \"unknown\" fails OPEN toward restart -- a down server must be restarted.\n"
     "REM   NOTE: a DIFFERENT exit-code domain from the probe's 0/1/2/13.\n"
     '"%PYTHON%" -X utf8 "%PROBE%" --post-market\n'
     "if errorlevel 1 exit /b 1\n"
     "exit /b 0\n"
     "\n"
     ":pace\n" '"%PYTHON%" -X utf8 "%CTL%" pace %1'),
]

# 落盘自证：调用点计数（⛔ 只 grep 注释会假绿 —— 见 _patch_watchdog_72.py:208）
CHECKS = [
    ('if "%errorlevel%"=="13" goto post_market_skip', 1, "rc=13 精确派发"),
    ("if errorlevel 13", 0, "⛔ >= 形式的 13 测试（9009 会命中；必须为 0）"),
    ("if errorlevel 2 goto hang", 1, "rc=2 派发"),
    ("if errorlevel 1 goto frozen", 1, "rc=1 派发"),
    ("call :post_market_guard", 3, "guard 调用点 = 三条进程外重启路"),
    ("if not errorlevel 1 goto post_market_skip", 3, "guard 判定 = 3"),
    (':down_kill', 0, "⛔ 不该存在的旧标签"),
    ('if exist "%PYSPY%" call "%PYTHON%" -X utf8 "%DUMPER%"', 1, "py-spy 走 helper"),
    ('"%PYSPY%" dump --pid', 0, "裸 py-spy dump 调用点（必须为 0）"),
    ("\n:post_market_guard\n", 1, "guard 标签定义（行首，⛔ 不受注释里的同名串干扰）"),
    (":post_market_skip", 1, "skip 标签（⛔ `goto post_market_skip` 无冒号，不算）"),
    ("call :pace", 5, "call :pace 次数（与 #72 落地面一致）"),
    ("start /min", 2, "start /min 次数（= 2 条重启路径）"),
]


def code_only(text: str) -> str:
    """把 `REM ...` 行整行换成空行, **保留行结构**。

    ⚠ 为什么必须这样: 计数自证若跑在全文上, 会命中**注释里的同名串**
    （实测: `if errorlevel 13` 写进了注释, 于是「不该存在」这条假红）——
    这就是本仓记过的「**grep 命中 ≠ 代码存在**」。判据必须落在**代码行**上。
    """
    return "\n".join("" if ln.lstrip().startswith("REM") else ln
                     for ln in text.split("\n"))


# ---------------------------------------------------------------------------
# 标签可达性判据（修的是上面 §标签 实测出来的 cmd.exe 缺陷）
# ---------------------------------------------------------------------------

# 中性化后**仍逐字保留**的 token（其余整行换成 `REM` + 空格, ⚠ 长度必须逐字节不变）
_SAFE_TOKENS = ("rem", "echo", "set", "setlocal", "endlocal", "exit")

# ⚠⚠ 别凭记忆写这句！2026-10-06 实伤：我写成「找不到批处理标签」，而 cmd 的真正措辞是
#    `系统找不到【指定的】批处理标签 - <名字>` ⇒ 子串判据**恒假** ⇒ 判据对已知坏样本**报绿**。
#    ⇒ 只锚**最具区分度的那一段**（`批处理标签`），⛔ 不抄整句。
_LABEL_ERR = "批处理标签"


def sanitize_keep_length(text: str) -> str:
    """按**长度不变**的方式把每一行中性化，只留下线性的无害命令。

    ⚠ 长度必须逐字节不变：被测的**就是字节偏移**，长度一动就等于换了个被试对象。
    ⚠ 带 `>` `|` `&` 的行一律中性化 —— `echo ... >> "%LOG%"` 这种行首是安全 token
      但**会写日志**，中性化的目的就是「跑它但不产生副作用」。
    """
    out = []
    for ln in text.split("\n"):
        head = ln.lstrip()
        tok = head.split(" ")[0].split("\t")[0].lower()
        ok = ((not head) or head[0] in "@:" or tok in _SAFE_TOKENS) \
            and not any(c in ln for c in ">|&")
        out.append(ln if ok else _neutralize(ln))
    return "\n".join(out)


def _split_cr(ln: str):
    """把行尾的 `\\r` 摘出来 —— 补空格时**补在 `\\r` 前面**，否则会把 CRLF 改成 LF。"""
    if ln.endswith("\r"):
        return ln[:-1], "\r"
    return ln, ""


def _neutralize(ln: str) -> str:
    core, tail = _split_cr(ln)
    if len(core) < 3:
        return ln                                    # 太短，装不下 `REM`；这些行本来就无害
    return ("REM" + " " * (len(core) - 3)) + tail


def goto_sites(text: str):
    """静态跳转**位点**：{目标: [(行号, 动词, 有无冒号)...]}；动态目标单独归还，⛔ 不静默丢。

    ⚠ 必须连**动词与冒号**一起记住：`goto :eof` 是 cmd 的**内建**（永远可达，不做标签搜索），
      而 `goto eof`（无冒号）是去**找一个真标签** `:eof`。
      2026-10-06 实伤：注入时统一写成 `goto <L>`（自己补的逻辑丢了冒号）⇒ 十几处
      `:eof` 全被误报 LOST ⇒ 判据的假阳性同样会让人去修**没坏的地方**。
    """
    sites, dynamic = {}, {}
    for i, ln in enumerate(text.split("\n")):
        s = ln.strip()
        if s.lower().startswith("rem"):
            continue
        for m in re.finditer(r"(?i)\b(goto|call)\s+(:?)([A-Za-z0-9_]+)", s):
            verb, colon, name = m.group(1).lower(), m.group(2), m.group(3).lower()
            sites.setdefault(name, []).append((i, verb, colon))
        if re.search(r"(?i)\b(?:goto|call)\s+:?[%!]", s):
            dynamic[i] = s[:60]
    return sites, dynamic


def label_reachability(text: str, tmpdir: pathlib.Path, timeout: float = 20.0):
    """把**每一个跳转位点**真的喂给 cmd 一遍：`goto <L>` 能不能被找到。

    ⚠⚠ **必须就地注入**（用 `goto L` 覆写**原来那一行**，等长补空格）：
      2026-10-06 实测 —— 我把探针 inject 到文件**开头**时，已知坏样本
      (`logs/tmp/_feedtarget_dispatch.bat` 的 `:do_nointerp`) 竟然**报可达**（假绿）。
      真缺陷只在**原来那个位点**上复现 ⇒ 「同一个 `goto` 换个位置」= 换了个被试对象。

    判据形状（单向可判）：**唯一**会打印「找不到批处理标签」的原因就是 goto 失败
      ⇒ 没看见那句话 = 可达。
    ⚠ 超时记「可达」：失败是**立刻**报的（实测 <0.1s），跑到超时说明它已经跳进去了。
    ⚠ 语义取**默认拒绝**：一个目标若有多个跳转位点，**每个位点都必须可达**才算过。
    """
    san = sanitize_keep_length(text)
    lines = san.split("\n")
    sites, dynamic = goto_sites(text)
    tmpdir.mkdir(parents=True, exist_ok=True)
    results = []
    for label in sorted(sites):
        bad_sites, skipped = [], []
        for i, verb, colon in sites[label]:
            inject = "%s %s%s" % (verb, colon, label)
            if len(lines[i]) < len(inject):              # 该行装不下, 换不了
                skipped.append(i)
                continue
            core, tail = _split_cr(lines[i])
            probe = list(lines)
            probe[i] = inject.ljust(len(core)) + tail
            p = tmpdir / ("_lblprobe_%s_%d.bat" % (label, i))
            p.write_bytes("\n".join(probe).encode("ascii"))
            try:
                r = subprocess.run(["cmd", "/c", str(p)], capture_output=True, text=True,
                                   encoding="gbk", errors="replace", timeout=timeout)
                if _LABEL_ERR in (r.stderr or ""):
                    bad_sites.append("行%d" % (i + 1))
            except subprocess.TimeoutExpired:
                pass                                     # 已跳进去 ⇒ 可达
        if bad_sites:
            results.append((label, False, "位点不可达: " + ",".join(bad_sites)))
        elif skipped:
            results.append((label, None, "行 %s 装不下 goto（未判）"
                            % ",".join(str(j + 1) for j in skipped)))
        else:
            results.append((label, True,
                            "%d 个位点全可达" % len(sites[label])))
    return results, ["行%d: %s" % (i + 1, s) for i, s in sorted(dynamic.items())]


def build(src_text: str) -> str:
    """6 处替换，**每处恰好命中 1 次**；再跑计数自证；最后强制 ASCII。"""
    out = src_text
    for i, (old, new) in enumerate(REPL, 1):
        n = out.count(old)
        if n != 1:
            raise SystemExit("PATCH ABORT: [%d] 锚点命中 %d 次（必须恰好 1）\n  %r"
                             % (i, n, old[:70]))
        out = out.replace(old, new, 1)
    code = code_only(out)
    for needle, want, label in CHECKS:
        got = code.count(needle)
        if got != want:
            raise SystemExit("PATCH ABORT: %s = %d，期望 %d  (%r)"
                             % (label, got, want, needle))
    out.encode("ascii", errors="strict")     # 非 ASCII 直接抛（.bat 的硬约束）
    return out


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def atomic_write_bytes(target, data: bytes) -> None:
    """原子覆写：写 `<target>.tmp<pid>` → fsync → os.replace。

    ⚠ tmp 名必须恰好是 `.tmp<pid>` —— `src/utils/atomic_state.cleanup_stale_tmps`
    只认 `re.search(r"\\.tmp(\\d+)$", f)`（见 `_patch_watchdog_72.py:239-246` 的实测）。
    ⚠ `--apply` 覆写的 `watchdog.bat` 正被 cmd.exe 按字节偏移重读 ⇒ ⛔ 绝不能原地截断写。
    """
    target = pathlib.Path(target)
    tmp = target.with_name("%s.tmp%d" % (target.name, os.getpid()))
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def watchdog_running() -> list:
    """命令行含 `watchdog.bat` 的 cmd.exe/wscript.exe（判据取**命令行**，⛔ 不取心跳新鲜度）。"""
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


def report_labels(text: str, tmpdir=None) -> int:
    """跑标签可达性判据并打印；rc=0 全可达 / 3 有 LOST / 4 有未判。"""
    tmpdir = tmpdir or (ROOT / "logs" / "tmp")
    res, dyn = label_reachability(text, tmpdir)
    lost = [x for x in res if x[1] is False]
    unk = [x for x in res if x[1] is None]
    for label, ok, why in res:
        print("   %-8s %s %s" % ("LOST" if ok is False else ("?" if ok is None else "ok"),
                                 label, why))
    for d in dyn:
        print("   (dynamic, 未判) %s" % d)
    print("   标签 %d 个：可达 %d / LOST %d / 未判 %d"
          % (len(res), len(res) - len(lost) - len(unk), len(lost), len(unk)))
    if lost:
        print("⛔ 有标签不可达 ⇒ cmd.exe 跳到那里会报「找不到批处理标签」并**中止整个 .bat**。")
        return 3
    if unk:
        return 4
    return 0


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:                                       # noqa: BLE001
            pass

    ap = argparse.ArgumentParser(description="账本 77 + #199 watchdog.bat 接线预备件派生器")
    ap.add_argument("--out", default=str(OUT_TXT))
    ap.add_argument("--apply", action="store_true",
                    help="⚠ 真正覆盖 watchdog.bat（默认拒绝：watchdog 在跑就停手）")
    ap.add_argument("--check", metavar="BAT",
                    help="只跑标签可达性判据（对任意 .bat；已知坏样本必须报 LOST）")
    a = ap.parse_args()

    tmpdir = ROOT / "logs" / "tmp"
    if a.check:
        # ⚠ 必须**按字节读**：`read_text` 会把 CRLF 归一成 LF ⇒ 偏移全变 ⇒ 判的是另一个文件
        return report_labels(pathlib.Path(a.check).read_bytes().decode("ascii", "replace"))

    src_text = SRC.read_text(encoding="ascii")
    out_text = build(src_text)
    print("改前 sha256 %s  (%d 行, %d B)" % (sha256(src_text), src_text.count("\n"), len(src_text)))
    print("改后 sha256 %s  (%d 行, %d B)" % (sha256(out_text), out_text.count("\n"), len(out_text)))

    # ⚠ 判据：产出里每个 goto/call 目标都必须真的可达（LF-only 的 .bat 会丢标签，见文件头）
    print("标签可达性判据（真喂 cmd；已知坏样本 --check 那条必须报 LOST）:")
    rc = report_labels(out_text, tmpdir)
    if rc:
        print("⛔ 拒绝落盘（rc=%d）：先把不可达的标签修好，否则这次改动会引入一个"
              "「每次重启都静默中止」的缺陷。" % rc)
        return rc

    if a.apply:
        running = watchdog_running()
        if running:
            print("⛔ 拒绝 --apply：检测到 watchdog 正在运行：")
            for ln in running:
                print("     PID/CreatedAt: %s" % ln)
            print("   理由: docs/fix-plan-guardian.md §4「部署机制（强制）」—— 改 watchdog.bat"
                  " 前必须先停 watchdog（cmd.exe 按字节偏移重读 .bat，边跑边改会跳进垃圾）。")
            print("   本闸门与 _patch_watchdog_72.py 同款，⛔ 不绕开。")
            return 2
        try:
            atomic_write_bytes(SRC, out_text.encode("ascii"))
        except OSError as e:
            print("⛔ 拒绝 --apply：原子改名失败（目标很可能正被别的进程持有）")
            print("   底层错误: %s: %s" % (type(e).__name__, e))
            print("   副作用: 已在异常路径回收 tmp；watchdog.bat 未变。")
            return 4
        print("✅ 已覆盖 %s（回退 = git checkout -- watchdog.bat）" % SRC)
        return 0

    for p in (pathlib.Path(a.out), OUT_PREP):
        atomic_write_bytes(p, out_text.encode("ascii"))
        print("已写预备件: %s" % p)
    print("（未加 --apply ⇒ watchdog.bat 未被触碰，符合默认拒绝）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
