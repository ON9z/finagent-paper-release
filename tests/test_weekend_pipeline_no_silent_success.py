# -*- coding: utf-8 -*-
r"""`weekend_pipeline.py` 的两处**静默失败**（账本 `117`）。

## 为什么有它

`weekend_pipeline.py` 的 `:5` 自己声明：**「每步独立 try/except + 写日志」**。
⚠ 而实测有两处**违反它自己的规矩**：

1. **`step_restart_web_server` 的 `taskkill`** —— ⛔ **不查 `returncode`，却无条件** `log("killed …")`。
   ⇒ ⭐ **假成功报告**：日志声称重启成功，而 web_server **仍在跑旧模型**。
   ⚠ 本仓有先例：`taskkill /F /PID` 曾被中间件绞成 `F:/` ⇒ **杀进程根本没发生**
   （那一次只能靠**事后复查进程表**才发现，⛔ 命令的返回里看不出来）。
2. **`is_trading_day` 的 `except Exception: pass`** —— ⭐ **回退本身是设计如此**
   （docstring `:52` 逐字「失败回退 weekday<5」），⛔ **但"静默"不是** ——
   「日历取不到 ⇒ 判据降级」这件事在日志里**完全不可见**，而这条流水线的守卫恰恰是
   「**交易日不许跑**」。

## ⭐ 本文件的自证（准则 10）

`test_predicates_reject_the_known_bad_old_source` 把**改动前的原文**喂给同一批判据 ⇒
⛔ **必须判坏**。⇒ 证明下面那些断言**不是恒真**的。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys
from datetime import date

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SRC = _ROOT / "weekend_pipeline.py"


class _FakeStdout:
    """`weekend_pipeline` 在模块顶层做 `sys.stdout.reconfigure(...)`。

    ⚠ pytest 捕获下 `sys.stdout` **没有** `reconfigure` ⇒ 直接 exec 会 AttributeError。
    """

    def reconfigure(self, **_kw):
        pass

    def write(self, *_a):
        pass

    def flush(self):
        pass


def _load():
    """按路径加载该脚本（⚠ 它在仓库根、不是包）。

    ⚠ 该模块的 `main()` 在 `if __name__ == "__main__"` 之后 ⇒ **import 不会跑流水线**。
    """
    spec = importlib.util.spec_from_file_location("wp_under_test", _SRC)
    m = importlib.util.module_from_spec(spec)
    sys.modules["wp_under_test"] = m
    real = sys.stdout
    try:
        sys.stdout = _FakeStdout()
        spec.loader.exec_module(m)
    finally:
        sys.stdout = real
    return m


class _R:
    def __init__(self, rc: int, out: str = "", err: str = ""):
        self.returncode, self.stdout, self.stderr = rc, out, err


class _FakeSP:
    """`netstat` 报一个 LISTENING 的 8888；`taskkill` 按 `taskkill_rc` 返回。"""

    taskkill_rc = 128
    taskkill_err = 'ERROR: The process "12345" not found.'

    @classmethod
    def run(cls, cmd, **_kw):
        if cmd[0] == "netstat":
            return _R(0, "  TCP    0.0.0.0:8888    0.0.0.0:0    LISTENING    12345\n")
        if cmd[0] == "taskkill":
            return _R(cls.taskkill_rc, "", cls.taskkill_err)
        return _R(0)


# ── ① ⛔ taskkill 失败 ⇒ 不许报成功（量「它真的出现在输出里了吗」）───────────
def test_taskkill_failure_is_not_reported_as_success(monkeypatch):
    wp = _load()
    logs: list[str] = []
    monkeypatch.setattr(wp, "log", logs.append)
    monkeypatch.setattr(wp, "subprocess", _FakeSP)
    _FakeSP.taskkill_rc = 128

    wp.step_restart_web_server()
    joined = "\n".join(logs)

    assert "taskkill 失败" in joined, "⛔ taskkill 失败**没有被报告**（静默）"
    assert "killed web_server PID" not in joined, (
        "⛔⛔ **明明没杀掉，却报了 `killed web_server PID`** = 假成功报告\n"
        "    日志如下：\n    " + joined)
    assert "没有任何进程被杀" in joined, "⛔ 没杀成时该明说「web_server 仍在跑旧模型」"


# ── ② ✅ 杀成了 ⇒ 照常报 killed（⛔ 别把修复做成"永远不报"）──────────────────
def test_taskkill_success_still_reports_killed(monkeypatch):
    """⭐ **双向**：只做 ① 会让「永远不报 killed」也通过 ⇒ 这条钉住成功分支。"""
    wp = _load()
    logs: list[str] = []
    monkeypatch.setattr(wp, "log", logs.append)
    monkeypatch.setattr(wp, "subprocess", _FakeSP)
    _FakeSP.taskkill_rc = 0

    wp.step_restart_web_server()
    joined = "\n".join(logs)

    assert "killed web_server PID" in joined, "⛔ 杀成功了却不报（把修复做过头了）"
    assert "taskkill 失败" not in joined, "⛔ 成功了却报失败"


# ── ③ ⭐ 交易日回退必须留痕（静默降级）────────────────────────────────────
def test_trading_day_fallback_is_logged(monkeypatch):
    wp = _load()
    logs: list[str] = []
    monkeypatch.setattr(wp, "log", logs.append)
    # ⚠ sys.modules 里放 None ⇒ `from X import Y` 抛 ImportError（干净地模拟"取不到日历"）
    monkeypatch.setitem(sys.modules, "src.data.sources.sina_client", None)

    got = wp.is_trading_day()
    joined = "\n".join(logs)

    assert "回退 weekday<5" in joined, (
        "⛔ **静默降级**：日历取不到时没有留下任何日志\n"
        "    ⚠ 而这条流水线的守卫恰恰是「交易日不许跑」⇒ 判据降级必须可见")
    assert got == (date.today().weekday() < 5), "⚠ 回退的返回值变了（不止加日志）"


# ── ④ ⭐⭐ 自证：把**改动前的原文**喂给同一批判据 ⇒ 必须判坏（准则 10）─────────
_OLD_TASKKILL = '''
        for pid in pids:
            subprocess.run(["taskkill", "/F", "/PID", pid],
                           capture_output=True, text=True,
                           errors="replace")
        log(f"STEP 2: killed web_server PID {pids}, watchdog auto-restarts within ~60s")
'''

_OLD_FALLBACK = '''def is_trading_day() -> bool:
    """交易日判断: 优先 Sina 交易日历, 失败回退 weekday<5 (周六日=非交易日)."""
    try:
        from src.data.sources.sina_client import SinaClient
        sc = SinaClient(cache_enabled=True)
        cal = sc.get_trade_calendar()
        today = str(date.today())
        if cal is not None and len(cal) > 0:
            return today in set(cal.iloc[:, 0].astype(str))
    except Exception:
        pass
    return date.today().weekday() < 5
'''


def _taskkill_checks_rc(src: str) -> bool:
    """判据：`taskkill` 的返回值**被接住**，且 `killed` 那句**在条件内**。"""
    return ("r = subprocess.run([\"taskkill\"" in src
             or "r = subprocess.run(['taskkill'" in src) and "r.returncode" in src


def _fallback_logs(src: str) -> bool:
    """判据：**`is_trading_day` 这个函数内**的 `except Exception` 分支里有 `log(`。

    ⚠⚠ **必须限定在那个函数内** —— ⛔ 拿"全文件第一个 `except Exception`"当判据会**量错对象**：
    本文件 `log()` 自己就有一个 `except Exception: pass`，而**那个是对的**
    （⭐ 写日志失败绝不能把整条流水线带崩）。
    ⭐ 我第一版就是这么写的（全文 find），**被本测试当场抓住** —— 「量的是我的探针，不是对象」。
    """
    i = src.find("def is_trading_day(")
    if i < 0:
        return False
    j = src.find("\ndef ", i + 1)
    body = src[i:(j if j > 0 else len(src))]
    k = body.find("except Exception")
    if k < 0:
        return False
    return "log(" in body[k:k + 400]


def test_predicates_reject_the_known_bad_old_source():
    """⭐ **自证**：证明上面两条判据**不是恒真**的。"""
    assert not _taskkill_checks_rc(_OLD_TASKKILL), "⚠ 判据①对已知坏的旧版**没判坏**"
    assert not _fallback_logs(_OLD_FALLBACK), "⚠ 判据②对已知坏的旧版**没判坏**"

    now = _SRC.read_text(encoding="utf-8")
    assert _taskkill_checks_rc(now), "⛔ 现码未通过判据①"
    assert _fallback_logs(now), "⛔ 现码未通过判据②"


# ── ⑤ ⚠ 边界：`netstat`/`taskkill` 必须带 timeout（⛔ 挂死不许传染整条流水线）──
def test_short_commands_have_timeouts():
    """⚠ `_run`/backfill 的重训**故意不加**（可能合法长跑，猜值会杀掉健康的重训）；
    但 `netstat`/`taskkill` 是**确定性短命令** ⇒ 必须有上界。

    ⚠⚠ **2026-09-29 订正这条断言（⚠ 它在基线 `6effcbb` 就已经是假阳性）**：
    原写法是「`_run` 段里**不许出现子串 `timeout=`**」，⚠ 而 `_run` 里**合法地**有两处：
      · `p.wait(timeout=WATCH_POLL_SEC)` —— ⭐ 那是**轮询间隔**（它的唯一用途是刷新心跳），
        ⛔ **不是**给重训设上界（⚠ 超时后走 `except`、**只告警不杀**）；
      · `th.join(timeout=5)` —— **线程 join 的上界**，⛔ 与被跑的命令无关。
    ⇒ ⭐ **判据的作用域错了**：它想禁的是「**给被跑的命令设上界**」，
      而下嘴的地方是「**这个函数里出现这个子串**」（[[work-style-criterion-scope-from-modifier]]）✓

    ⭐ 改法（[[work-style-fixing-test-can-hide-defect]] 的处方：**保意图 + 改措辞 + 加【反向】断言**）：
      ① **保意图**：`Popen`/`communicate`/`subprocess.run` **都不许**带 `timeout=`
         —— ⭐ 那才是「给命令设上界」的三种写法；
      ② **改措辞**：⛔ 不再禁子串，只看上面三种调用的形状；
      ③ ⭐ **加反向断言**：`p.wait(timeout=WATCH_POLL_SEC)` **必须在**
         ⇒ ⛔ 从而「为了讨好这条测试而把轮询删掉」也会红（⭐ 那个轮询正是账本 `117` 要的**可见性**）。
    """
    src = _SRC.read_text(encoding="utf-8")
    assert '"netstat", "-ano"' in src
    assert "timeout=60" in src, "⛔ netstat 没有 timeout"
    assert "timeout=30" in src, "⛔ taskkill 没有 timeout"

    i = src.find("def _run(")
    seg = src[i:src.find("\ndef ", i + 1)]
    # ① 保意图：三种「给命令设上界」的写法，`_run` 里都不许有
    for call in ("Popen(", ".communicate(", "subprocess.run("):
        k = seg.find(call)
        while k != -1:
            tail = seg[k:seg.find(")", k) + 1]
            assert "timeout=" not in tail, (
                "⛔ `_run` 里给 `%s` 加了 timeout ⇒ 猜的值会杀掉合法长跑的 retrain_models.py（片段：%r）"
                % (call.rstrip("("), tail[:120]))
            k = seg.find(call, k + 1)
    # ③ 反向：轮询必须在（⛔ 删掉它来讨好本测试也会红）
    assert "p.wait(timeout=WATCH_POLL_SEC)" in seg, (
        "⛔ `_run` 的【轮询】不见了 —— ⚠ 它唯一的作用是刷新心跳（账本 `117` 要的可见性），"
        "⛔ 不是上界；删掉它 = 长跑又变成静默")
