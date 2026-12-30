# -*- coding: utf-8 -*-
"""A7 #72 —— `watchdog.bat` 接线的**端到端喂靶**（预备件，不碰生产）。

    python scripts/_verify_watchdog_72.py

## 说明头（改前 / 改后 / 不变 / 两个 bug / 一条危害）

    改前 sha256  6fa6dbb1f8506a18f5565e171b16b6aba7c116877b6061ffaa1671bbfe0dfee9
                 (watchdog.bat, 88 行, 4091 B, 非 ASCII 0)
    改后 sha256  05ba9da1ddf55db643c40ca345e84fd20d08ecf3ff95875b8be49781522b5b5f
                 (scripts/_watchdog_bat_v2.bat.txt, 160 行, 7625 B, 非 ASCII 0)
    **逐字节相同的行数 = 84 / 88**（删 4 增 76；派生器见 `_patch_watchdog_72.py`）

## 本脚本守什么（每条断言都双向夹逼 —— 单向断言对「放松」方向失明）

    A  pace 报「没睡够」⇒ **必须停机**（rc=1，且 killer/server 都没动）
    B  budget 判 TRIP    ⇒ **必须在 taskkill 之前**停手（killer=0 且 server=0）
    C  budget 判 BACKOFF ⇒ **秒数从 stdout 传进去**（`pace 30`，不是硬编码）
                            ⭐ 同时是 A/B/D 的**反证**：killer 与 server 在这条里必须 ≥1，
                            否则「killer=0」是空满足（检测器根本没接线）
    D  budget 输出不可读 ⇒ **fail CLOSED**（不是静默降级成「没有预算」）
    F  :down 那条重启路径 ⇒ 同样吃预算（2 条重启路径都覆盖）
    E  已知坏版本（HEAD）⇒ 判据必须**变红**（`call :pace` 计数 = 0），且它的节拍
                            实测退化成 92 轮/6s（`timeout.exe` 丢失 stdin）
    G  「运行中编辑 .bat」的危害 —— **造一遍**而不是转述文档

## 两个在喂靶里抓到的真 bug（`_watchdog_bat_v2.bat.txt` 已修）

    (a) `exit /b 1` 只弹出 `call` 帧 ⇒ pace 失败分支**不停机**，调用方接着 `goto loop`。
        实测（上界 15s）：失败信息把整段上界都在刷屏，rc 停在 124。修 = `exit 1`。
    (b) `for /f ... in ('"%PYTHON%" ... budget')` 静默产出**空**（cmd 绞碎以引号开头的
        命令串，只吐「文件名、目录名或卷标语法不正确。」）⇒ budget 从未被调用 ⇒
        **每次重启都掉进 fail-closed ⇒ watchdog 每次重启后都退出**（比现状严重一个量级）。
        修 = `call "%PYTHON%" ...`（也是唯一在 python 路径含空格时存活的写法）。

## 安全边界（本脚本**只写 %TEMP%**）

    中和化 = 把「会伤到生产」的每一行换成无害的可观测替身：
        taskkill /F /PID %%P -> echo NEUT_TASKKILL %%P >> STACKLOG   （否则会杀真 web_server）
        py-spy dump          -> echo NEUT_PYSPY %%P >> STACKLOG
        -m src.web_server    -> <tmp>\\stub_server.py                （否则会起第二个真 server）
        wscript 自隐藏        -> echo NEUT_WSCRIPT
        LOCK/LOG/STACKLOG    -> %TEMP% 下
        PROBE/CTL            -> %TEMP%\\stub_agent.py                （否则会读/消耗真预算）
        cd /d <生产仓>        -> %TEMP%
    并断言中和后**不得残留**上述任一生产路径。判据：**脚本被打断在任意一点，
    生产仓的状态都是原状**（本脚本对生产仓只有 `read_text`）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROD_BAT = ROOT / "watchdog.bat"


def _new_txt() -> pathlib.Path:
    """预备件的路径。⚠ 两个候选都要认，因为 `.txt` 那一份**实测被删过**：
    `.gitignore:103` 是 `*.txt` ⇒ 它是 ignored 文件 ⇒ 任何 `git clean -X` 式清扫都会带走它。
    `.bat.prep` 不在忽略表里（`git check-ignore` 实测 TRACKED），且 `*.bat` 通配不命中它
    （`rglob("*.bat")` 要求以 `.bat` 结尾）⇒ 既durable 又不会被当成生产接线。"""
    for name in ("_watchdog_bat_v2.bat.prep", "_watchdog_bat_v2.bat.txt"):
        p = ROOT / "scripts" / name
        if p.is_file():
            return p
    raise SystemExit("预备件丢失：scripts/_watchdog_bat_v2.bat.{prep,txt} 都不在。"
                     "用 `python scripts/_patch_watchdog_72.py` 重新派生。")


NEW_TXT = _new_txt()
PROD_BAT = ROOT / "watchdog.bat"

EXPECT_BEFORE_SHA = "6fa6dbb1f8506a18f5565e171b16b6aba7c116877b6061ffaa1671bbfe0dfee9"
EXPECT_AFTER_SHA = "05ba9da1ddf55db643c40ca345e84fd20d08ecf3ff95875b8be49781522b5b5f"

PY = sys.executable

STUB_AGENT = r'''# -*- coding: utf-8 -*-
"""PROBE 与 CTL 的共用替身。角色判定与真调用方一致：
   `"%PYTHON%" "%PROBE%"`              -> argv[1:] == []            -> PROBE
   `"%PYTHON%" -X utf8 "%CTL%" pace N` -> argv[1] in pace/budget/.. -> CTL
"""
import json, os, pathlib, sys, time
cfg = json.loads(pathlib.Path(os.environ["WDSTUB_CFG"]).read_text())
log = pathlib.Path(os.environ["WDSTUB_LOG"])

def note(msg):
    with open(log, "a", encoding="utf-8") as f:
        f.write(msg + "\n"); f.flush()

role = ("CTL" if len(sys.argv) > 1
        and sys.argv[1] in ("pace", "budget", "status", "reset") else "PROBE")
note("ROLE=%s ARGV=%s" % (role, sys.argv[1:]))
if role == "PROBE":
    rc = int(cfg["probe_rc"]); note("  PROBE_RETURNING rc=%d" % rc); sys.exit(rc)
cmd = sys.argv[1]
if cmd == "budget":
    if cfg.get("budget_line"):
        print(cfg["budget_line"])
    rc = int(cfg.get("budget_rc", 0)); note("  BUDGET_RETURNING rc=%d" % rc); sys.exit(rc)
if cmd == "pace":
    time.sleep(float(sys.argv[2]) * float(cfg.get("pace_scale", 0.0)))
    rc = int(cfg.get("pace_rc", 0)); note("  PACE_RETURNING rc=%d" % rc); sys.exit(rc)
sys.exit(0)
'''

STUB_SERVER = ('import os\n'
               'open(os.environ["WDSTUB_LOG"], "a", encoding="utf-8").write('
               '"ROLE=SERVER_STUB LAUNCHED\\n")\n')

# (label, old, new)。taskkill 的中和化**刻意不用 >nul** —— 否则那行自己的证据被吞掉，
# 「输出里没有 NEUT_TASKKILL」会**恒真**（空满足判据）。
NEUTRALIZE = [
    ("wscript", 'wscript.exe "%~dp0watchdog_hidden.vbs"', "echo NEUT_WSCRIPT"),
    ("LOCK", "set LOCK=C:/Users/<USER>\\finagent\\.watchdog.lock",
     "set LOCK=__WORK__\\.fxtest.lock"),
    ("LOG", "set LOG=C:/Users/<USER>\\finagent\\watchdog.log", "set LOG=__WORK__\\fx.log"),
    ("STACKLOG", "set STACKLOG=C:/Users/<USER>\\finagent\\logs\\watchdog_stacks.log",
     "set STACKLOG=__WORK__\\fx_stacks.log"),
    ("PROBE", "set PROBE=C:/Users/<USER>\\finagent\\scripts\\watchdog_probe.py",
     "set PROBE=__WORK__\\stub_agent.py"),
    ("CTL", "set CTL=C:/Users/<USER>\\finagent\\scripts\\watchdog_ctl.py",
     "set CTL=__WORK__\\stub_agent.py"),
    ("pyspy", '"%PYSPY%" dump --pid %%P', 'echo NEUT_PYSPY %%P'),
    ("taskkill", "taskkill /F /PID %%P >nul 2>&1", 'echo NEUT_TASKKILL %%P >> "%STACKLOG%"'),
    ("server", "-m src.web_server", '"__WORK__\\stub_server.py"'),
    ("cd", "cd /d C:/Users/<USER>\\finagent", "cd /d __WORK__"),
]
# ⚠ 判据必须落在**调用形态**上，不能落在裸词上 —— 否则注释里的 `py-spy` /
#   `timeout.exe` 会让它假红（同一个「grep 命中 != 代码存在」的坑，本文件 [0] 那条
#   断言就是这个意思）。
#   `"%PYSPY%"` 本身**不能**进这个表 —— 中和化只换掉了 `dump --pid` 那一半，
#   `if exist "%PYSPY%"` 是无害的存在性判断，会留在原地。
FORBIDDEN = ["finagent\\watchdog.log", "finagent\\.watchdog.lock", "finagent\\scripts",
             "-m src.web_server", "taskkill /F", "wscript.exe", "dump --pid"]


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def neutralize(text: str, work: str) -> str:
    for label, old, new in NEUTRALIZE:
        if old not in text:
            continue                       # 坏版本没有 set CTL ⇒ 允许缺席
        text = text.replace(old, new.replace("__WORK__", work))
    bad = [b for b in FORBIDDEN if b in text]
    if bad:
        raise SystemExit("FIXTURE ABORT: 中和后仍残留生产路径 %r" % bad)
    return text


def bad_version_text() -> str:
    r = subprocess.run(["git", "-C", str(ROOT), "show", "HEAD:watchdog.bat"],
                       capture_output=True, text=True, encoding="ascii")
    if r.returncode != 0 or not r.stdout:
        raise SystemExit("拿不到 HEAD:watchdog.bat（git rc=%d）—— 不静默跳过" % r.returncode)
    return r.stdout


class Case:
    def __init__(self, cfg: dict, bound: float = 12.0):
        self.cfg, self.bound, self.out, self.rc = cfg, bound, "", None


def run_case(work: str, fx_bat: str, cfg: dict, bound: float) -> tuple:
    """跑一个 fixture，返回 (rc, stdout, stub_log, stacklog)。rc=None 表示到点仍在跑。"""
    cfgp = pathlib.Path(work) / "stub_cfg.json"
    cfgp.write_text(json.dumps(cfg), encoding="utf-8")
    log = pathlib.Path(work) / "stub_log.txt"
    stacks = pathlib.Path(work) / "fx_stacks.log"
    lock = pathlib.Path(work) / ".fxtest.lock"
    for p in (log, stacks, lock):
        p.unlink(missing_ok=True)          # 单实例守卫会看锁的新鲜度，必须清
    env = dict(**{k: v for k, v in __import__("os").environ.items()},
               WDSTUB_CFG=str(cfgp), WDSTUB_LOG=str(log))
    p = subprocess.Popen(["cmd", "/c", fx_bat, "__hidden__"], cwd=work, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    rc = None
    try:
        out = p.communicate(timeout=bound)[0]
        rc = p.returncode
    except subprocess.TimeoutExpired:
        p.kill()
        out = p.communicate()[0]
    return (rc, out.decode("gbk", errors="replace"),
            log.read_text(encoding="utf-8") if log.exists() else "",
            stacks.read_text(encoding="utf-8", errors="replace") if stacks.exists() else "")


def main() -> int:
    # 本机 console 是 GBK（项目已知坑）：不 reconfigure ⇒ 打印 ⇒/⭐/⛔ 直接
    # UnicodeEncodeError 崩掉，而崩溃点会在断言跑到一半时出现。
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:                                       # noqa: BLE001
            pass

    results = []

    def check(name: str, ok: bool, detail: str) -> None:
        results.append((name, ok, detail))
        print("  [%s] %-46s %s" % ("PASS" if ok else "FAIL", name, detail))

    # ── 0. 预备件自身的静态判据（先证明「改后」这一侧是绿的）──
    print("\n[0] 预备件静态判据")
    new_text = NEW_TXT.read_text(encoding="ascii")
    check("改后 sha256 == 说明头记录", sha(new_text) == EXPECT_AFTER_SHA, sha(new_text)[:16])
    prod = PROD_BAT.read_text(encoding="ascii")
    check("改前 sha256 == 说明头记录（生产未被改）", sha(prod) == EXPECT_BEFORE_SHA, sha(prod)[:16])
    check("⚠ grep `timeout.exe` 会假红（注释里有这个词）",
          new_text.count("timeout.exe") >= 1 and
          new_text.count("%SystemRoot%\\System32\\timeout.exe") == 0,
          "裸 grep=%d / 调用点=%d" % (new_text.count("timeout.exe"),
                                     new_text.count("%SystemRoot%\\System32\\timeout.exe")))
    check("call :pace = 5 且 call :prestart = 2",
          new_text.count("call :pace") == 5 and new_text.count("call :prestart") == 2,
          "pace=%d prestart=%d" % (new_text.count("call :pace"),
                                   new_text.count("call :prestart")))
    bad_text = bad_version_text()
    check("已知坏版本上同一条判据**变红**",
          bad_text.count("%SystemRoot%\\System32\\timeout.exe") == 4
          and bad_text.count("call :pace") == 0 and bad_text.count("call :prestart") == 0,
          "坏版本 timeout 调用点=4 pace=0 prestart=0")

    work = tempfile.mkdtemp(prefix="wd72_verify_")
    try:
        pathlib.Path(work, "stub_agent.py").write_text(STUB_AGENT, encoding="utf-8")
        pathlib.Path(work, "stub_server.py").write_text(STUB_SERVER, encoding="utf-8")
        good = neutralize(new_text, work)
        pathlib.Path(work, "fx_new.bat").write_text(good, encoding="ascii")
        pathlib.Path(work, "fx_bad.bat").write_text(neutralize(bad_text, work), encoding="ascii")
        pathlib.Path(work, "fx_down.bat").write_text(
            good.replace('":8888.*LISTENING"', '":ZZZNEVERMATCH"'), encoding="ascii")

        def roll(label, fx, cfg, bound=12.0):
            rc, out, log, stacks = run_case(work, str(pathlib.Path(work, fx)), cfg, bound)
            kills = stacks.count("NEUT_TASKKILL")
            launched = log.count("SERVER_STUB")
            paces = re.findall(r"ARGV=\['pace', '(\d+)'\]", log)
            return dict(rc=rc, out=out, log=log, kills=kills, launched=launched, paces=paces)

        print("\n[A] pace 报没睡够 ⇒ 必须停机（不是热转）")
        r = roll("A", "fx_new.bat", {"probe_rc": 0, "pace_rc": 1,
                                    "budget_line": "ALLOW", "budget_rc": 0})
        check("rc == 1（停机）", r["rc"] == 1, "rc=%s" % r["rc"])
        check("恰好打了 1 行 pace FAILED", r["out"].count("pace FAILED") == 1,
              "行数=%d" % r["out"].count("pace FAILED"))
        check("没杀进程、没起服务", r["kills"] == 0 and r["launched"] == 0,
              "kills=%d launched=%d" % (r["kills"], r["launched"]))

        print("\n[B] budget 判 TRIP ⇒ 必须在 taskkill 之前停手")
        r = roll("B", "fx_new.bat", {"probe_rc": 1, "pace_rc": 0,
                                    "budget_line": "TRIP", "budget_rc": 11})
        check("rc == 1", r["rc"] == 1, "rc=%s" % r["rc"])
        check("打了 TRIP 且 budget 只被问 1 次",
              "budget TRIP" in r["out"] and r["log"].count("ROLE=CTL") == 1,
              "CTL 调用=%d" % r["log"].count("ROLE=CTL"))
        check("⭐ TRIP 时**没杀也没起**（预算在 kill 之前）",
              r["kills"] == 0 and r["launched"] == 0,
              "kills=%d launched=%d" % (r["kills"], r["launched"]))

        print("\n[C] budget 判 BACKOFF ⇒ 秒数从 stdout 传进去（同时反证 B/D 的 0 不是空满足）")
        r = roll("C", "fx_new.bat", {"probe_rc": 1, "pace_rc": 0,
                                    "budget_line": "BACKOFF 30", "budget_rc": 10,
                                    "pace_scale": 0.05}, bound=6.0)
        check("退避秒数来自 stdout（出现 pace 30）", "30" in r["paces"], "paces=%s" % r["paces"])
        check("⭐ 反证：killer 与 server 在这条里**确实会**≥1",
              r["kills"] >= 1 and r["launched"] >= 1,
              "kills=%d launched=%d" % (r["kills"], r["launched"]))
        check("完整重启链 pace 30 -> pace 3 -> server -> pace 10",
              r["paces"][:3] == ["30", "3", "10"] and "60" in r["paces"],
              "paces=%s" % r["paces"])

        print("\n[D] budget 输出不可读 ⇒ fail CLOSED（不是静默变成「没有预算」）")
        r = roll("D", "fx_new.bat", {"probe_rc": 1, "pace_rc": 0,
                                    "budget_line": "", "budget_rc": 1})
        check("rc == 1 且打了 fail-closed", r["rc"] == 1 and "budget unreadable" in r["out"],
              "rc=%s" % r["rc"])
        check("没杀也没起", r["kills"] == 0 and r["launched"] == 0,
              "kills=%d launched=%d" % (r["kills"], r["launched"]))

        print("\n[F] :down 那条重启路径也吃预算（2 条路径都覆盖）")
        r = roll("F", "fx_down.bat", {"probe_rc": 0, "pace_rc": 0,
                                     "budget_line": "ALLOW", "budget_rc": 0,
                                     "pace_scale": 0.05}, bound=6.0)
        check("走了 :down（Server DOWN 出现）", "Server DOWN" in r["out"],
              "DOWN 行数=%d" % r["out"].count("Server DOWN"))
        check(":down 里 budget 被问过 + pace 10 + server 起来",
              r["log"].count("ROLE=CTL") >= 1 and "10" in r["paces"] and r["launched"] >= 1,
              "CTL=%d paces=%s launched=%d" % (r["log"].count("ROLE=CTL"),
                                               r["paces"], r["launched"]))
        check(":down 不杀进程（它本来就没有 kill）", r["kills"] == 0, "kills=%d" % r["kills"])

        print("\n[E] 已知坏版本的节拍实测退化（timeout.exe 丢失 stdin）")
        r = roll("E", "fx_bad.bat", {"probe_rc": 0, "pace_rc": 0,
                                    "budget_line": "ALLOW", "budget_rc": 0}, bound=6.0)
        probes = r["log"].count("ROLE=PROBE")
        check("坏版本 6s 内 probe 轮数 >> 1（健康节拍应为 0~1）", probes >= 20,
              "probe=%d 次/6s" % probes)
        check("坏版本没输出任何新分支的痕迹（它没有这些分支）",
              "pace FAILED" not in r["out"] and "budget" not in r["out"],
              "out 行数=%d" % len(r["out"].splitlines()))

        print("\n[G] 「运行中编辑 .bat」的危害 —— 造一遍（双向：不编辑必须不出现）")
        # ⚠ 判据取**类别**不取字面值：我第一次写成 `"xxxxxxxxxxxxxx" in out`（14 个 x），
        #   而 cmd 实际执行的是 `'xxxx'`（4 个 x 的片段）⇒ **假阴性**，3/3 次都判成「没复现」。
        #   类别 = 「cmd 报『不是内部或外部命令』，且那一行里有我插入的 x」。
        loop_src = ("@echo off\n"
                    "REM padpadpadpadpadpadpadpadpadpadpadpadpadpad 01\n"
                    "REM padpadpadpadpadpadpadpadpadpadpadpadpadpad 02\n"
                    "REM padpadpadpadpadpadpadpadpadpadpadpadpadpad 03\n"
                    ":loop\n"
                    "echo TICK_A\n"
                    "ping -n 2 127.0.0.1 >nul\n"
                    "goto loop\n"
                    ":traps\n"
                    "echo POISON_EXECUTED\n")
        pad = "".join("REM inserted pad %02d xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\n" % i
                      for i in range(1, 41))
        err = re.compile(r"不是内部或外部命令|is not recognized")

        def leaked_fragments(text):
            return [ln.strip() for ln in text.splitlines()
                    if err.search(ln) and "x" in ln]

        for label, do_edit in (("编辑", True), ("不编辑", False)):
            p = pathlib.Path(work, "haz_%s.bat" % ("y" if do_edit else "n"))
            p.write_text(loop_src, encoding="ascii")
            proc = subprocess.Popen(["cmd", "/c", str(p)], cwd=work,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            time.sleep(4)
            if do_edit:
                p.write_text(loop_src.replace(":loop", pad + ":loop", 1), encoding="ascii")
            time.sleep(6)
            proc.kill()
            out = proc.communicate()[0].decode("gbk", errors="replace")
            frags = leaked_fragments(out)
            if do_edit:
                check("运行中编辑 ⇒ cmd.exe 执行了新字节里的字面片段", bool(frags),
                      "实执行的片段=%r" % (frags[:2] or "无"))
            else:
                check("⭐ 反证：不编辑时同一条判据**不出现**", not frags,
                      "命中=%r" % (frags[:2] or "无"))

        print("\n" + "=" * 72)
        failed = [n for n, ok, _ in results if not ok]
        print("共 %d 条断言：PASS %d / FAIL %d" % (len(results), len(results) - len(failed),
                                                 len(failed)))
        if failed:
            for n in failed:
                print("  FAIL: %s" % n)
            return 1
        print("全部通过。⚠ 本脚本**只验证控制流**；真实 `watchdog_ctl.py budget` 的"
              "判决阶梯由 tests/test_watchdog_budget.py 覆盖。")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
