"""A16 主症状: 「handler 跑了但 0 产出」不许报 `status:"ok"`（2026-09-23）。

## 被测的到底是什么

`scheduler._dispatch` 改前是一条**无条件**的路径：

    try:
        self.on_event(ev, desc)
        self._mark(ev, ts, "ok")      # ← handler 只要不抛异常就记 ok
    except Exception:
        self._mark(ev, ts, "failed", ...)

**实测活样本（09-23）**：`{"itick_daily": {"status":"ok","ts":"09:20:18","error":""}}`，
而当日实际落库 **0 条**。链路：两批 klines 全 401 → 被 `itick_daily.increment()`
内部的 `except: continue` 吞掉 → 返回 `{}` → `total=0` 被 print 出来 → handler
**正常 return** → 记 `ok`。「ok」的定义是「跑完了」，这里**跑了但什么都没产出**
⇒ 状态字段**主动误导**。

## 本文件锁死四件事

1. `judge_outcome` 的四条判据（未声明 / 显式 no-count / 0 / >0）**各自**的方向；
2. **默认拒绝**：handler 不声明产出数 ⇒ 状态**不能**是 ok（这是主判据）；
3. s**真·自证**（准则 10）：把**旧代码的形状**实现成一个本地函数，喂**同一个**输入，
   断言它**真的会报 ok** ⇒ 证明我拿来当「坏样本」的输入**确实是坏的**，
   而新通路在同一输入上**必须红**（双向夹逼，准则 05）。
4. **半个修复防线**（准则 17）：`scheduler.py` 里 `self.on_event(...)` 调用点
   **只允许有一个**，且必须在 `_run_handler_and_mark` 里 —— 启动补跑与主循环
   两处各自 `_mark("ok")` 正是改前的形状，只修一处 = 半个修复。

⚠ 另有一道**结构闸**：`web_server.on_schedule_event` 的**每一个**分支末尾都必须
`return {"produced": ...}` —— 否则将来加事件的人会**自动继承**一个假的 ok。
"""

from __future__ import annotations

import ast
import json
import pathlib as P
import threading

import pytest

from src.agent import scheduler as SCH
from src.agent.scheduler import OUTCOME_NO_COUNT, TradingScheduler, judge_outcome

ROOT = P.Path(__file__).resolve().parent.parent
WEB = ROOT / "src" / "web_server.py"
SCHED = ROOT / "src" / "agent" / "scheduler.py"
DISPATCH_FUNC = "on_schedule_event"


# ═══════════════════ 1. judge_outcome 的四条判据 ═══════════════════

@pytest.mark.parametrize("outcome, expect", [
    # ---- 默认拒绝方向: 不声明 ⇒ **不能**是 ok ----
    (None, "unverified"),
    ("", "unverified"),
    ({}, "unverified"),
    (0, "unverified"),
    ({"target": "x"}, "unverified"),          # 有 dict 但**没有** produced 键
    # ---- 显式 no-count: 必须带 note, 否则等于没声明 ----
    ({"produced": OUTCOME_NO_COUNT, "target": "x"}, "unverified"),
    ({"produced": OUTCOME_NO_COUNT, "target": "x", "note": "  "}, "unverified"),
    ({"produced": OUTCOME_NO_COUNT, "target": "x", "note": "见某表"}, "ok"),
    # ---- 类型闸: bool 是 int 的子类, `True > 0` 会被静默当成 1 条 ----
    ({"produced": True}, "unverified"),
    ({"produced": False}, "unverified"),
    ({"produced": "3"}, "unverified"),
    ({"produced": 3.0}, "unverified"),
    ({"produced": -1}, "unverified"),
    # ---- 真正的产出判据 ----
    ({"produced": 0, "target": "itick_daily"}, "empty"),
    ({"produced": 1, "target": "itick_daily"}, "ok"),
    ({"produced": 4210, "target": "stock_daily"}, "ok"),
])
def test_judge_outcome_arms(outcome, expect) -> None:
    status, _err, _note = judge_outcome(outcome)
    assert status == expect, f"{outcome!r} → {status!r}, 期望 {expect!r}"


def test_only_zero_and_positive_int_produce_ok() -> None:
    """**主判据**（A16 的正题）：ok 的**唯一**来源是「明确声明且 >0」或「显式 no-count」。

    这条是**方向 B**（准则 05）：上面那张表断言的是「哪些输入 → 哪个状态」；
    这条反过来断言「ok 的**输入集合**恰好是这两个」——只在表里加一行 `(X, "ok")`
    是不够的，因为「放松」方向（把某个东西也判成 ok）不会被那张表发现。
    """
    ok_inputs = []
    for cand in [None, {}, {"produced": 0}, {"produced": 1},
                 {"produced": OUTCOME_NO_COUNT, "note": "n"},
                 {"produced": OUTCOME_NO_COUNT}, {"produced": "1"},
                 {"produced": True}, {"produced": -1}]:
        if judge_outcome(cand)[0] == "ok":
            ok_inputs.append(cand)
    assert ok_inputs == [{"produced": 1},
                         {"produced": OUTCOME_NO_COUNT, "note": "n"}], (
        f"ok 的输入集合被放宽了: {ok_inputs!r} —— 每多一个就多一条『主动误导』的口子")


def test_zero_output_error_text_names_the_target() -> None:
    """`empty` 的 `error` 必须**点名**产出目标 —— 否则运维只知道『不 ok』，不知道去看哪。"""
    _s, err, _n = judge_outcome({"produced": 0, "target": "itick_daily 落库行数"})
    assert "0 产出" in err and "itick_daily 落库行数" in err, err


def test_unverified_error_text_tells_how_to_fix() -> None:
    """默认拒绝**必须**自带修法 —— 否则它只是把「假绿」换成「看不懂的黄」。"""
    _s, err, _n = judge_outcome(None)
    assert "produced" in err and "return" in err, err


# ═══════════════ 2. 已知坏样本自证（准则 10）═══════════════

def _old_dispatch_mark(on_event, ev: str, ts: str) -> dict:
    """**改前** `_dispatch` 的形状，原样复刻（只为自证，不参与生产）。

    ⚠ 复刻的是「handler 不抛异常 ⇒ 记 ok」这一条，与旧代码逐字同义。
    """
    try:
        on_event(ev, "")
        return {"status": "ok", "error": ""}
    except Exception as e:  # noqa: BLE001
        return {"status": "failed", "error": str(e)}


#: 09-23 的**真实坏样本**：`itick_daily` 两批 klines 全 401 → increment() 返回 {}。
#: 旧 handler 的形状 = 算出 total=0、打印、**正常 return**（什么都不声明）。
def _itick_daily_before_the_fix() -> None:
    """改前 handler 的**形状**：算出 0 条，print 出来，然后正常返回（无声明）。"""
    res = {}                      # ← increment() 内部吞掉两次 401 后的真实返回值
    total = sum(res.values())     # = 0
    assert total == 0             # 前提：这个样本确实是「0 产出」
    print(f"  [Scheduler] itick全球行情增量: {total} 条")   # 旧代码把 0 打印了，然后…
    return None                   # …返回 None ⇒ 旧路径记 ok


def test_KNOWN_BAD_sample_would_have_been_ok_under_the_old_code() -> None:
    """**自证的一半**：证明我拿来当坏样本的输入**真的是坏的**。

    ⚠ 若这条不成立（旧代码在这个输入上也不会报 ok），那下面那条「新的会红」
      就**什么都没证明** —— 它只是在测一个本来就红的输入。
    """
    got = _old_dispatch_mark(lambda ev, desc: _itick_daily_before_the_fix(), "itick_daily",
                             "2026-09-23")
    assert got["status"] == "ok", (
        f"旧形状在这个输入上是 {got['status']!r} ⇒ 坏样本没构造出来（自证空转）")


@pytest.mark.parametrize("name, on_event", [
    # ① 旧 handler 的形状：0 条 + 不声明
    ("itick_daily(旧形状, 无声明)", lambda ev, d: _itick_daily_before_the_fix()),
    # ② 新 handler 的形状但上游仍失败：声明了，数出来是 0
    ("itick_daily(新形状, produced=0)", lambda ev, d: {"produced": 0, "target": "itick_daily"}),
    # ③ handler 悄悄吞掉异常后什么都不返回（最阴的一种）
    ("任意事件(吞异常后 return None)", lambda ev, d: None),
])
def test_THIS_GATE_goes_red_on_known_bad_samples(tmp_path, monkeypatch, name, on_event) -> None:
    """**自证的另一半**（准则 10）：同一批坏样本喂**新通路**，必须**不是 ok**。

    ⚠ 断言是 `!= "ok"` 而**不是** `== "empty"`: 我在断言「状态字段不再主动误导」
      这件事，不是在锁死某一个具体取值（那会让这条测试对无关重构过敏）。
      ⚠ 但**必须**钉死「不许 ok」—— 这正是 A16 的正题。
    """
    monkeypatch.setattr(SCH, "_STATE_FILE", str(tmp_path / "sched_state.json"))
    s = TradingScheduler()
    s._save_state = lambda: None            # 只测判定，不落盘（tmp 也只是双保险）
    s.on_event = on_event
    status = s._run_handler_and_mark("itick_daily", "itick全球行情增量", "2026-09-23")
    assert status != "ok", f"{name} 仍被判 ok ⇒ A16 没修好"
    assert s._last_status["itick_daily"]["status"] == status
    assert s._last_status["itick_daily"]["status"] != "ok"


# ═══════════════ 3. 端到端：状态真的落盘 + 真的可查 ═══════════════

def _fresh_scheduler(tmp_path, monkeypatch) -> TradingScheduler:
    """真的走 `__init__`（读盘路径也要覆盖），但状态文件指向 tmp。"""
    monkeypatch.setattr(SCH, "_STATE_FILE", str(tmp_path / "sched_state.json"))
    return TradingScheduler()


def test_status_lands_on_disk_and_carries_the_note(tmp_path, monkeypatch) -> None:
    """`_mark` 的 `note` 要能回答「这个 ok 是**凭什么**给的」，且真的写进了磁盘。"""
    s = _fresh_scheduler(tmp_path, monkeypatch)
    s.on_event = lambda ev, d: {"produced": 4210, "target": "stock_daily 当日行数"}
    s._run_handler_and_mark("post_market", "收盘全流程", "2026-09-23")
    rec = json.loads((tmp_path / "sched_state.json").read_text(encoding="utf-8"))
    got = rec["_status"]["post_market"]
    assert got["status"] == "ok", got
    assert got["note"] == "stock_daily 当日行数 4210", got
    assert got["date"] == "2026-09-23"


def test_get_status_exposes_empty_and_unverified(tmp_path, monkeypatch) -> None:
    """0 产出 / 未声明**必须可见** —— 否则只是从「假绿」变成「看不见」。

    ⚠ 为什么**不并进** `failed_today`: 那会扣 /api/health 分并告警，而「0 产出」
      在幂等采集器上是正常的 ⇒ 每天误报空枪 = 把告警训成噪音。故**另列**。
    """
    s = _fresh_scheduler(tmp_path, monkeypatch)
    today = str(SCH.date.today())
    s.on_event = lambda ev, d: {"produced": 0, "target": "itick_daily"}
    s._run_handler_and_mark("itick_daily", "", today)
    s.on_event = lambda ev, d: None                      # 未声明
    s._run_handler_and_mark("evening", "", today)

    st = s.get_status()
    assert "itick_daily" in st["empty_today"], st["empty_today"]
    assert "evening" in st["unverified_today"], st["unverified_today"]
    # 反向: 两者都**不许**落进 failed_today / stuck_today(告警等级不混)
    assert st["failed_today"] == [], st["failed_today"]
    assert st["stuck_today"] == [], st["stuck_today"]
    assert st["events_status"]["itick_daily"]["status"] == "empty"
    assert st["events_status"]["evening"]["status"] == "unverified"


def test_handler_that_raises_is_still_failed(tmp_path, monkeypatch) -> None:
    """**不因这条改动而放松**：抛异常仍然是 failed（改前行为，必须保住）。"""
    s = _fresh_scheduler(tmp_path, monkeypatch)

    def _boom(ev, d):
        raise RuntimeError("数据库锁死")

    s.on_event = _boom
    assert s._run_handler_and_mark("zzshare_semantic", "", "2026-09-23") == "failed"
    assert "数据库锁死" in s._last_status["zzshare_semantic"]["error"]


# ═══════════ 4. 端到端: 走**真实**的 `_tick` → 独立线程 `_dispatch` ═══════════
#
# ⚠ 上面第 3 节直接调 `_run_handler_and_mark` —— 那只证明「这个函数对」，
#   **不证明它接在该接的地方**（准则 09: 接线 ≠ 生效；`work-style-wired-but-never-seen`）。
#   本节驱动真正的调度入口：`_tick` 里那个在**独立线程**上跑 handler 的 `_dispatch`
#   闭包 —— 也就是生产上每日真正走的那条路。

#: 固定的「周三 23:59」—— 固定时刻 ⇒ 测试与真实日历/星期无关
#: （同 `test_stuck_events.py` 的 `_NOW` 手法，那里吃过 `datetime.now()` 的亏）。
_TICK_NOW_DATE = "2026-09-23"


def _prod_fingerprint(p: P.Path):
    """生产文件的「没被动过」指纹。抽成纯函数是**为了可喂靶**（准则 10）。"""
    return (p.stat().st_mtime_ns, p.stat().st_size) if p.exists() else None


def test_prod_fingerprint_detects_a_touched_file(tmp_path) -> None:
    """**生产文件哨兵的自证**：指纹在文件被改后**必须**变。

    ⚠ 不喂这一靶的话，那个 `assert _after == _before` 有可能是**恒真**的
      （比如两边都取 `None`、或函数写成常量）⇒ 守卫看起来在工作，实际全瞎。
    """
    f = tmp_path / "x.json"
    assert _prod_fingerprint(f) is None          # 不存在 → None（这条也要在靶里）
    f.write_text("a", encoding="utf-8")
    fp1 = _prod_fingerprint(f)
    assert fp1 is not None
    f.write_text("a" * 500, encoding="utf-8")
    assert _prod_fingerprint(f) != fp1, "文件被改了但指纹没变 ⇒ 哨兵恒真"


def test_prod_sentinel_points_at_the_real_state_file(tmp_path, monkeypatch) -> None:
    """哨兵**必须**盯着真文件，不许盯 tmp —— 否则它「看着在工作」但守的是空气。"""
    real = SCH._STATE_FILE
    assert "FinAgentData" in real, f"`_STATE_FILE` 已不是生产路径了: {real}"
    assert str(tmp_path) not in real


@pytest.fixture
def ticking(tmp_path, monkeypatch):
    """把 `_tick` 需要的外部依赖全部钉死：状态文件 / 网络时间 / 日历 / SCHEDULE。

    ⚠⚠ **生产文件哨兵**（09-23 实测差点踩上，不是假想）：
      本 fixture 把 `scheduler._STATE_FILE` 指向 tmp，**但这只是 monkeypatch** ——
      它在测试结束时**回滚**。而 `_tick` 派出去的 handler 跑在**独立线程**上，
      如果测试在那一刻还没等线程收工，`_save_state()` 里 `os.replace(tmp, _STATE_FILE)`
      读到的就是**回滚后**的生产路径 ⇒ **测试会去写 `<EXCLUDED_DATA_ROOT>\\...` 的
      真实调度状态**。实测撞上时的形状：`[WinError 17] 无法将文件移到不同的磁盘驱动器:
      ...pytest-322\\...\\sched_state.json.tmp31812 -> <EXCLUDED_DATA_ROOT>\\database\\scheduler_state.json`。
      **它这次没改成生产文件，纯属因为跨盘 replace 失败** —— 不是机制挡住的。
      ⇒ 两道防护：① 下面 `_join_dispatch` 必须等线程**真的收工**（不是只看状态）；
                 ② 这个 finalizer 断言生产文件的 mtime/size **一字未动**。
      （教训来源：`work-style-self-proof-must-not-touch-prod`）
    """
    _prod = P.Path(SCH._STATE_FILE)          # 在 patch 之前记下**真实**路径
    assert str(tmp_path) not in str(_prod), (
        f"哨兵盯错了对象: {_prod} 已经是一个 tmp 路径 ⇒ 它守的是空气")
    _before = _prod_fingerprint(_prod)

    monkeypatch.setattr(SCH, "_STATE_FILE", str(tmp_path / "sched_state.json"))
    dt = SCH.datetime.fromisoformat(_TICK_NOW_DATE + " 23:59:00")
    assert dt.weekday() < 5, f"{_TICK_NOW_DATE} 不是工作日 ⇒ 这个固定时刻要换"
    monkeypatch.setattr(SCH, "get_network_time", lambda: dt)
    # 只留一个事件，且它的时刻(00:00)必然已过 ⇒ 本轮必触发
    monkeypatch.setattr(SCH, "SCHEDULE",
                        [("itick_daily", SCH.time(0, 0), "itick全球行情增量")])
    s = TradingScheduler()
    s._first_tick = False
    s._is_trading_day = lambda d: True      # 实例属性遮蔽方法, 不走网络
    yield s, dt

    _after = _prod_fingerprint(_prod)
    assert _after == _before, (
        f"⚠⚠ 测试动了**生产**调度状态文件 {_prod}（before={_before} after={_after}）——"
        "自证/回归测试绝不允许碰生产文件")


def _join_dispatch(ev: str, timeout: float = 5.0) -> None:
    """等 `_tick` 派出去的那个 `sched-<event>` 线程**真的结束**。

    ⚠ 为什么不是「轮询 `_last_status` 直到不是 running」：`_mark` 是
      **先写内存状态、再 `_save_state()` 落盘** ⇒ 轮询会在**落盘还没做完**时就返回，
      于是测试函数返回 → fixture 回滚 `_STATE_FILE` → 而线程还在 `_save_state` 里
      ⇒ `os.replace` 的目标变成生产路径。**判据不能建立在线程时序上**（第一次写就中招）。
    """
    deadline = SCH.time_module.monotonic() + timeout
    while SCH.time_module.monotonic() < deadline:
        alive = [t for t in threading.enumerate() if t.name == f"sched-{ev}"]
        if not alive:
            return
        alive[0].join(timeout=timeout)
        if not alive[0].is_alive():
            return
    raise AssertionError(f"sched-{ev} 线程在 {timeout}s 内没有结束")


def _wait_not_running(s: TradingScheduler, ev: str, timeout: float = 5.0) -> dict:
    """等派发线程收工，再返回**最终**的状态记录。"""
    _join_dispatch(ev, timeout)
    rec = s._last_status.get(ev) or {}
    assert rec.get("status") != "running", f"线程结束了但状态仍卡在 running: {rec!r}"
    return rec


def test_tick_dispatched_thread_reports_empty_not_ok(ticking) -> None:
    """**端到端主判据**：走真实 `_tick`，handler 声明 0 产出 ⇒ 线程结束时状态是 `empty`。

    ⚠ 这就是 A16 活样本的形状（itick_daily: 0 条 + 两次 401）。
      改前这条路上 `_dispatch` 无条件写 `ok`。
    """
    s, dt = ticking
    s.on_event = lambda ev, d: {"produced": 0, "target": "itick_daily 落库行数"}
    s._tick()
    # 先确认「真的被派发了」—— 否则下面的断言可能**空满足**。
    # ⚠ 用 `_last_run`(在派发**之前**、由 `_tick` 同步写入) 而不是
    #   `_last_status == "running"`: 后者有**竞态** —— handler 是个纯函数、
    #   线程可能在断言执行前就把 running 推成了 empty(实测第一次写就撞上,
    #   断言报 `'empty' == 'running'`)。**判据不能建立在线程时序上。**
    assert s._last_run.get("itick_daily") == _TICK_NOW_DATE, \
        "事件没有被 _tick 触发 ⇒ 这条端到端什么都没测到"
    rec = _wait_not_running(s, "itick_daily")
    assert rec["status"] == "empty", rec
    assert rec["date"] == _TICK_NOW_DATE
    assert "itick_daily 落库行数" in rec["error"], rec


def test_tick_dispatched_thread_reports_ok_with_note(ticking) -> None:
    """反方向：真产出 > 0 时**仍然**是 `ok`（不因本条把正常路径改红）。"""
    s, _dt = ticking
    s.on_event = lambda ev, d: {"produced": 4210, "target": "itick_daily 落库行数"}
    s._tick()
    rec = _wait_not_running(s, "itick_daily")
    assert rec["status"] == "ok", rec
    assert rec["note"] == "itick_daily 落库行数 4210", rec


def test_tick_dispatched_thread_reports_unverified_when_undeclared(ticking) -> None:
    """端到端默认拒绝：handler 不声明 ⇒ 线程结束时状态是 `unverified`（不是 ok）。"""
    s, _dt = ticking
    s.on_event = lambda ev, d: None         # 旧 handler 的形状
    s._tick()
    rec = _wait_not_running(s, "itick_daily")
    assert rec["status"] == "unverified", rec


def test_tick_dispatched_thread_still_reports_failed_on_raise(ticking) -> None:
    """端到端不放松：handler 抛异常仍是 `failed`（且这条会撞上 structlog 的 `event=` 坑）。"""
    s, _dt = ticking

    def _boom(ev, d):
        raise RuntimeError("模拟 handler 崩溃")

    s.on_event = _boom
    s._tick()
    rec = _wait_not_running(s, "itick_daily")
    assert rec["status"] == "failed", rec
    assert "模拟 handler 崩溃" in rec["error"], rec


# ═══════════ 5. 半个修复防线: 只允许一条 handler→status 通路 ═══════════

def _on_event_call_sites(src: str) -> list[tuple[str, int]]:
    """返回 `self.on_event(...)` 的**调用点** `(所在函数名, 行号)`。

    ⚠ AST 而非 grep —— 注释里出现 `self.on_event(` 是完全可能的（本文件自己就有），
      用正则会把注释算成调用点（教训 `work-style-grep-hit-may-be-a-comment`）。
    """
    tree = ast.parse(src)
    out: list[tuple[str, int]] = []
    stack: list[str] = []

    class V(ast.NodeVisitor):
        def visit_FunctionDef(self, node):  # noqa: N802
            stack.append(node.name)
            self.generic_visit(node)
            stack.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Call(self, node):  # noqa: N802
            f = node.func
            if (isinstance(f, ast.Attribute) and f.attr == "on_event"
                    and isinstance(f.value, ast.Name) and f.value.id == "self"):
                out.append((stack[-1] if stack else "<module>", node.lineno))
            self.generic_visit(node)

    V().visit(tree)
    return out


def test_only_one_handler_to_status_path() -> None:
    """准则 17（半个修复）: 启动补跑与主循环**都**必须走 `_run_handler_and_mark`。

    改前是**两处**各自 `_mark(..., "ok")`（`_tick` 的 catch-up 分支 + `_dispatch`）。
    只修一处 ⇒ A16 会在另一条路径上原样复发，且**没有任何测试会红**。
    这条闸把「通路数量」钉死为 1。
    """
    sites = _on_event_call_sites(SCHED.read_text(encoding="utf-8", errors="replace"))
    assert len(sites) == 1, (
        f"`self.on_event(...)` 有 {len(sites)} 处调用 {sites} —— "
        "多出来的那处很可能自己判状态（= A16 会在那条路上复发）")
    assert sites[0][0] == "_run_handler_and_mark", (
        f"唯一的 on_event 调用点在 {sites[0][0]!r} 里，不是在 `_run_handler_and_mark` 里 "
        "⇒ handler→status 的判定逻辑被绕开了")


def test_no_bare_ok_mark_right_after_a_handler_call() -> None:
    """更强的形状闸: 全文件**不允许**再出现「紧跟 on_event 的 `_mark(..., "ok")`」。

    ⚠ 上面那条盯的是调用点数量；这条盯的是**改前的那个具体形状**本身 ——
      万一有人把 on_event 挪进新函数、又在旁边补一句 `_mark(..., "ok")`，
      数量闸看不出来，这条能。
    """
    src = SCHED.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(src)
    bad: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        body = node.body
        for i, stmt in enumerate(body):
            is_on_event = (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
                           and isinstance(stmt.value.func, ast.Attribute)
                           and stmt.value.func.attr == "on_event")
            if not is_on_event:
                continue
            for nxt in body[i + 1:]:
                if (isinstance(nxt, ast.Expr) and isinstance(nxt.value, ast.Call)
                        and isinstance(nxt.value.func, ast.Attribute)
                        and nxt.value.func.attr == "_mark"
                        and len(nxt.value.args) >= 3
                        and isinstance(nxt.value.args[2], ast.Constant)
                        and nxt.value.args[2].value == "ok"):
                    bad.append(nxt.lineno)
    assert not bad, (
        f"第 {bad} 行仍是「handler 不抛 ⇒ 直接记 ok」的旧形状 —— 那正是 A16 的成因")


# ═══════════ 5. 结构闸: web_server 每个分支都要给产出声明 ═══════════

def _branch_event_names(test: ast.expr) -> list[str]:
    """从一个分支的判定式里**静态**取出它处理的事件名（取不出 ⇒ 空列表）。

    认两种真分支（2026-10-14 加元组形态 —— 与 `test_schedule_dispatch_coverage` **同维**）：
      · `event_name == "X"`         —— `ast.Eq` + 字符串字面量
      · `event_name in ("X", "Y")`  —— `ast.In` + **字面量** Tuple
    ⛔ 不认 `not in`（那是**排除**、语义相反）、不认 `in <变量>`（成员取不出来）。
    ⚠ 实伤：`mairui_dtgc`/`mairui_zbgc` 就是用 `in (...)` 接的线
      （`web_server.py:2633`）⇒ 旧判据取不出名字、把整条分支报成 `<非 event_name 判据>`。
    """
    if not (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name)
            and test.left.id == "event_name"):
        return []
    out: list[str] = []
    for op, comp in zip(test.ops, test.comparators):
        if isinstance(op, ast.Eq) and isinstance(comp, ast.Constant) \
                and isinstance(comp.value, str):
            out.append(comp.value)
        elif isinstance(op, ast.In) and isinstance(comp, ast.Tuple):
            for elt in comp.elts:
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    out.append(elt.value)
    return out


def _dispatch_chain(fn: ast.FunctionDef) -> ast.If | None:
    """取 handler 里**顶层 try 的 body 中**那个 `if event_name == "...":` 链的头。

    ⚠⚠ **不能**用 `ast.walk(fn)` 去捞所有 `if event_name == ...` ——
      `on_schedule_event` 末尾的 `finally:` 里**还有一句**
      `if event_name == "post_market": _post_market_running = False`，
      它会被当成第 14 个「分支」，而它当然没有产出声明 ⇒ **这道闸自己假红**。
      （实测：09-23 第一次写时就撞上了这个。⇒ 判据必须按**语法位置**定位，不能按名字。）
    """
    for stmt in fn.body:
        if isinstance(stmt, ast.Try):
            for s2 in stmt.body:
                if isinstance(s2, ast.If):
                    return s2
    return None


def _has_produced_return(stmts: list[ast.stmt],
                         declarers: frozenset[str] = frozenset()) -> bool:
    """分支体内（含嵌套 try/except）是否存在**产出声明**：

      · `return {"produced": ...}`                      —— 直接字面量
      · `return _helper(...)`，且 `_helper ∈ declarers`  —— **委派**
        （`declarers` = 模块顶层、自己就声明了产出的函数名）
    ⚠ 2026-10-14 加委派这一维：写者把三个 mairui 池事件的声明抽进**模块级**
      `_run_mairui_pool_event` ⇒ 分支只剩 `return _run_mairui_pool_event(...)`
      ⇒ 旧判据把三个分支全报「缺声明」（**假警报**）。

    ⚠ 不下潜到**嵌套** `FunctionDef` —— 否则 `on_schedule_event` 里的小工具函数
      只要碰巧 `return {"produced": ...}` 就能让**整个分支**假绿。
      （`declarers` 只收**模块顶层**函数，正是为了不打开这个洞。）
    """
    hit = False

    def walk(body):
        nonlocal hit
        for s in body or []:
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef,
                              ast.Lambda, ast.ClassDef)):
                continue
            if isinstance(s, ast.Return):
                v = s.value
                if (isinstance(v, ast.Dict)
                        and any(isinstance(k, ast.Constant) and k.value == "produced"
                                for k in v.keys)):
                    hit = True
                elif (isinstance(v, ast.Call) and isinstance(v.func, ast.Name)
                        and v.func.id in declarers):
                    hit = True
            for attr in ("body", "orelse", "finalbody"):
                walk(getattr(s, attr, None))
            for h in getattr(s, "handlers", None) or []:
                walk(h.body)
    walk(stmts)
    return hit


def _declaring_helpers(tree: ast.Module) -> frozenset[str]:
    """模块**顶层**函数里，自己 `return {"produced": ...}` 的名字集合。

    ⚠ 只看 `tree.body`（模块级）、**不递归**（一层）—— 一个 helper 再委派给另一个
      helper 不算。宁可漏也不放大这条闸的宽松度。
    ⚠ 排除 dispatcher 自己（它 body 里就有很多 `return {"produced":...}`，
      收进来会让 `return on_schedule_event(...)` 这类退化写法被判成「已声明」）。
    """
    out = set()
    for node in tree.body:
        if (isinstance(node, ast.FunctionDef) and node.name != DISPATCH_FUNC
                and _has_produced_return(node.body)):
            out.add(node.name)
    return frozenset(out)


def _branches_without_declaration(src: str) -> list[str]:
    """源码字符串 → **缺少产出声明**的事件名列表。纯函数，**可喂靶**。"""
    tree = ast.parse(src)
    fn = None
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name == DISPATCH_FUNC:
            fn = n
            break
    if fn is None:
        raise AssertionError(f"源码里没有 {DISPATCH_FUNC}()")

    missing: list[str] = []
    chain = _dispatch_chain(fn)
    if chain is None:
        raise AssertionError(f"{DISPATCH_FUNC} 里找不到顶层 try 的 if/elif 链")

    helpers = _declaring_helpers(tree)

    def walk_chain(node: ast.If):
        names = _branch_event_names(node.test) or ["<非 event_name 判据>"]
        if not _has_produced_return(node.body, helpers):
            missing.extend(names)
        for sub in node.orelse:
            if isinstance(sub, ast.If):
                walk_chain(sub)
            else:
                missing.append(f"<else@{sub.lineno}>")

    walk_chain(chain)
    return missing


# ---- 自证（准则 10）: 提取器必须能抓到「缺声明」和「嵌套函数假绿」两种坏样本 ----

_KNOWN_BAD_DISPATCH = '''
def on_schedule_event(event_name, description):
    try:
        if event_name == "有声明":
            return {"produced": 3, "target": "x"}
        elif event_name == "缺声明":
            print("跑了")
        elif event_name == "靠嵌套函数假绿":
            def _helper():
                return {"produced": 99}
            _helper()
    except Exception:
        raise
    finally:
        if event_name == "post_market":
            pass
'''


def test_declaration_extractor_catches_known_bad_branches() -> None:
    """**本结构闸的自证**：喂一段**已知有三个问题**的源码，看它是否真红。

    坏样本三处：① 一个正常分支；② 一个**没有** return 的分支；
    ③ 一个**只有嵌套函数**里有 `return {"produced": ...}` 的分支（假绿陷阱）。
    另外 `finally` 里的 `if event_name == "post_market"` **不许**被算成分支。
    """
    missing = _branches_without_declaration(_KNOWN_BAD_DISPATCH)
    assert missing == ["缺声明", "靠嵌套函数假绿"], (
        f"提取器没有准确抓到坏分支：{missing}\n"
        "（若它返回空 ⇒ 这道闸恒绿；若它多了 'post_market' ⇒ finally 的 if 被误算）")


def test_declaration_extractor_sees_a_fully_declared_chain() -> None:
    """反向：全都声明了就必须**零命中** —— 否则这道闸会对好代码假红。"""
    good = '''
def on_schedule_event(event_name, description):
    try:
        if event_name == "a":
            return {"produced": 1}
        elif event_name == "b":
            try:
                pass
            except Exception:
                raise
            return {"produced": OUTCOME_NO_COUNT, "note": "n"}
    finally:
        if event_name == "post_market":
            pass
'''
    assert _branches_without_declaration(good) == []


# ---- 自证（准则 10）: 2026-10-14 补的两维 —— 元组成员 + 模块级助手委派 ----

_KNOWN_HELPER_DISPATCH = '''
def _declares():
    return {"produced": 0, "target": "t"}


def _silent():
    print("没有声明产出")


def on_schedule_event(event_name, description):
    try:
        if event_name == "甲":
            return {"produced": 1}
        elif event_name in ("乙", "丙"):
            return _declares()
        elif event_name == "丁":
            return _silent()
    finally:
        pass
'''


def test_declaration_extractor_follows_the_two_new_dimensions() -> None:
    """喂**已知好/坏样本**（准则 10），一次证两维：

      · `in ("乙","丙")` 的**两个**成员都要认出来（命名维）；
      · `return _declares()`（helper **模块级**且自己声明了产出）⇒ 算已声明（委派维）；
      · `return _silent()`（helper **没**声明）⇒ 必须报 `丁`
        （反向夹逼：委派维**不是**「调用一律放行」）。
    """
    assert _branches_without_declaration(_KNOWN_HELPER_DISPATCH) == ["丁"], (
        "元组分支命名 / 模块级助手委派 判错 —— "
        f"实测 {_branches_without_declaration(_KNOWN_HELPER_DISPATCH)}（期望 ['丁']）")


def test_nested_def_still_does_not_fake_declare() -> None:
    """委派维**不许**把旧洞打开：分支内**嵌套** def 里的 `return {"produced":...}`
    仍必须判为**缺声明**（那个 def 不是模块级 helper，声明也到不了调用方）。"""
    src = (
        'def on_schedule_event(event_name, description):\n'
        '    try:\n'
        '        if event_name == "戊":\n'
        '            def _inner():\n'
        '                return {"produced": 9}\n'
        '            _inner()\n'
        '    finally:\n'
        '        pass\n'
    )
    assert _branches_without_declaration(src) == ["戊"], (
        "嵌套 def 又变成假绿了 —— 那是本闸 09-23 就防住的老陷阱")


# ---- 真断言 ----

def test_every_dispatch_branch_declares_its_output() -> None:
    """**真闸**：`web_server.on_schedule_event` **每个**分支末尾都要有产出声明。

    为什么必须是**结构**断言而不是「跑一遍看看」：这条守的是**将来** ——
    往 `SCHEDULE` 加第 14 个事件、handler 里写了逻辑但**忘了声明**
    ⇒ 该事件会走默认拒绝（`unverified`），**不会**变成假 ok；但**没人会被通知**。
    这条闸让「忘了声明」在 CI 里当场变红。

    ⚠ 它**不**断言「13 个」: 事件数会变，写死数字会让这道闸在加事件时假红
      （本项目硬规矩: 数字要派生，不许写死）。
    """
    if not WEB.exists():
        pytest.skip(f"{WEB} 不在（非本机环境）")
    missing = _branches_without_declaration(WEB.read_text(encoding="utf-8", errors="replace"))
    assert not missing, (
        f"这些分支**没有**产出声明：{missing}\n"
        "⇒ scheduler 会把它们判成 `unverified`（不是假 ok，但也没人被告知）。\n"
        '⇒ 修法: 在该分支末尾 return {"produced": <行数>|OUTCOME_NO_COUNT, '
        '"target": ..., "note": ...}')


def test_THIS_GATE_goes_red_on_the_REAL_source() -> None:
    """⚠⚠ **真·自证（准则 10）**：往**生产源码字符串**里插一个**没有声明**的分支，看它是否真红。

    ⚠ 为什么不能只靠上面那段人造源码 `_KNOWN_BAD_DISPATCH`:
      人造源码与生产文件在**缩进层级/外层 try/finally 结构**上是不同的 —— 提取器
      可能在人造源码上工作、在真文件的结构上退化（而真文件恰好全都有声明 ⇒
      **假绿永远不暴露**）。这正是「守卫需要自证」那条教训的要点：
      **拿已知会失败的样本喂这道闸，它必须红。**

    做法：把真源码里链头那一行
        `                if event_name == "pre_market":`
    换成一个**新的、没有声明**的分支头 + 把原链头降成它的 `elif`，其余**一字不动**。
    ⚠⚠ 注入的那一行**必须是 `if` 开新头、原链头变 `elif`**，⛔ 不能是
      `新 if` + `原 if` 两条并列 —— 那样 `_dispatch_chain` 只返回**第一条** `ast.If`
      （它的 `orelse` 是空的）⇒ 下面那句「反向夹逼」**永远走不到别的分支、恒真**
      （2026-10-14 实测：旧写法下 `missing` 只含注入项，clamp 从未生效）。
    ⚠ 全程只动字符串，**不碰任何生产文件**（`work-style-self-proof-must-not-touch-prod`）。
    """
    if not WEB.exists():
        pytest.skip(f"{WEB} 不在（非本机环境）")
    src = WEB.read_text(encoding="utf-8", errors="replace")
    anchor = '                if event_name == "pre_market":'
    assert anchor in src, (
        "找不到锚点行 ⇒ 这条自证**没有真的构造出坏样本**（它自己空转了）")
    bad_src = src.replace(
        anchor,
        '                if event_name == "__A16_SELFTEST_NO_DECL__":\n'
        '                    print("跑了但没有声明产出")\n'
        '                elif event_name == "pre_market":',
        1)
    assert bad_src != src, "替换没生效"

    missing = _branches_without_declaration(bad_src)
    assert missing == ["__A16_SELFTEST_NO_DECL__"], (
        f"**这道闸在该红的时候没有红** —— 插入一个无声明分支后，"
        f"缺声明列表是 {missing}（期望恰好是 ['__A16_SELFTEST_NO_DECL__']）")
    # 反向夹逼: 同一份坏源码里，**原来的 13 个分支一个都不许被误报**
    assert len(missing) == 1, f"误伤了别的分支（或漏报）：{missing}"


def test_dispatch_branch_set_matches_schedule() -> None:
    """前提校验：本闸覆盖的分支数必须 == `SCHEDULE` 的事件数。

    ⚠ 不加这条的话，`_dispatch_chain` 万一退化成「只找到 1 个分支」，
      上面那条真闸会在**只检查一个分支**的情况下通过 ⇒ 空满足假绿。
    """
    if not WEB.exists():
        pytest.skip(f"{WEB} 不在（非本机环境）")
    src = WEB.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == DISPATCH_FUNC)
    chain = _dispatch_chain(fn)
    names = []

    def walk_chain(node: ast.If):
        names.extend(_branch_event_names(node.test))
        for sub in node.orelse:
            if isinstance(sub, ast.If):
                walk_chain(sub)
    walk_chain(chain)

    scheduled = {e[0] for e in SCH.SCHEDULE}
    assert set(names) == scheduled, (
        f"分支集合 {sorted(set(names))} != SCHEDULE {sorted(scheduled)}")
    assert len(names) >= 2, "只提取到一个分支 ⇒ 提取器退化了（不是『只有一个事件』）"


# ═══════════════ 6. 静态一致性: 声明里用的哨兵必须 import 得到 ═══════════════

def test_web_server_imports_the_no_count_sentinel() -> None:
    """`OUTCOME_NO_COUNT` 必须在 handler 里可用 —— 否则 no-count 分支会 NameError。

    ⚠ 这是**接线类**缺陷（准则 09: 接线 ≠ 生效）: 声明写在 return 里、看着很对，
      但名字没 import ⇒ 运行到那一步才炸。静态钉死。
    """
    if not WEB.exists():
        pytest.skip(f"{WEB} 不在（非本机环境）")
    tree = ast.parse(WEB.read_text(encoding="utf-8", errors="replace"))
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == DISPATCH_FUNC)
    imported = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.ImportFrom):
            for a in node.names:
                imported.add(a.asname or a.name)
    assert "OUTCOME_NO_COUNT" in imported, (
        f"{DISPATCH_FUNC} 里没有 import OUTCOME_NO_COUNT（导入了 {sorted(imported)}）"
        " ⇒ no-count 分支运行时会 NameError")
    # 反查: 生产文件里到底用了没有（防「import 了但没人用」的另一种空满足）
    used = sum(1 for n in ast.walk(fn)
               if isinstance(n, ast.Name) and n.id == "OUTCOME_NO_COUNT")
    assert used >= 1, "import 了 OUTCOME_NO_COUNT 但没有任何分支用它"


def test_scheduler_threading_import_is_not_shadowed() -> None:
    """`threading` 在 scheduler.py 里仍可用（`_run_handler_and_mark` 所在文件的基本盘）。"""
    assert threading.RLock is not None and SCH.threading is threading
