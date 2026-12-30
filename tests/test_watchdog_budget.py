# -*- coding: utf-8 -*-
"""watchdog 重启预算 / pace 实测（A7 #72）。

## 被守的缺陷

#72 的持久机制**不是**「单分钟 190 次重启」（那次归因已被证伪，见
`docs/fix-plan-guardian.md` §1），而是 **重启没有预算**：节拍一旦失效就退化成
**热重启**，而热重启正是 #76「两个 web_server 实例 ⇒ 重复下单」的弹药。
`fix-plan-guardian.md` §4 硬约束第 1 条因此要求 `budget` **先于所有其他守护改动**
活着，`§6` 风险表给出阈值：**6/600s → 退避，12/600s → watchdog 整体退出**。

## 本文件守什么（对应 §5 的验证项）

· `pace` **实测**睡眠时长 —— 失败形态是「看起来睡了、其实没睡」
  （`timeout.exe /t N /nobreak` 无 stdin 时 0.06s 秒退）。**<80% ⇒ return 1**。
· `budget` 判决阶梯：`ALLOW×6 → BACKOFF 30 → BACKOFF 60 → … → TRIP`。
· **风暴不变量**：600s 滑窗内 `ALLOW` 次数 **≤ MAX_RESTARTS**。
· 状态文件**原子写**（项目已有一次「非原子写 ⇒ 截断 ⇒ 幽灵补跑」的实伤 #81）。
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import scripts.watchdog_ctl as wctl  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def sp(tmp_path) -> Path:
    """预算状态文件 —— **必须在 tmp**（绝不落仓库根，避免污染生产预算）。"""
    return tmp_path / ".watchdog_state.json"


# ───────────────────────── pace：实测睡眠 ─────────────────────────

def test_pace_reports_success_when_sleep_is_real():
    """真实睡眠 ⇒ 0（这是 `watchdog_ctl.py pace 5` 的快版）。"""
    assert wctl.cmd_pace(0.3) == 0


def test_pace_returns_1_when_sleep_is_noop(monkeypatch):
    """**§5 的负测试**：把 `time.sleep` 猴子补丁成空操作 ⇒ 必须 return 1（停机而非热转）。

    ⚠ 这条正是「喂靶」用的判据：一个**只调用 sleep、不量时长**的实现
    （`time.sleep(n); return 0`）会让本测试 **FAIL** —— 它分不出「睡了」与「秒退」，
    而这恰好就是 #72 的失败形态。参见本次提交说明里的喂靶实测输出。
    """
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    assert wctl.cmd_pace(5) == 1, "sleep 秒退却报成功 ⇒ 会退化成热重启"


# ───────────────────────── budget：判决阶梯 ─────────────────────────

def _decide(sp: Path):
    """跑一次 budget，返回 (退出码, stdout 机器行)。"""
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = wctl.cmd_budget(sp)
    return code, buf.getvalue().strip()


def test_budget_allows_first_six(sp):
    """前 6 次在窗内 ⇒ 全部 ALLOW（§6「6/600s」之下不该退避）。"""
    for i in range(wctl.MAX_RESTARTS):
        code, line = _decide(sp)
        assert code == wctl.EXIT_ALLOW, f"第 {i+1} 次不该退避/TRIP：{line}"
        assert line == "ALLOW"


def test_budget_backoff_ladder_is_30_then_60(sp):
    """第 7、8 次 ⇒ BACKOFF 30、BACKOFF 60（§5 的「BACKOFF 30/60」）。"""
    for _ in range(wctl.MAX_RESTARTS):
        _decide(sp)
    assert _decide(sp) == (wctl.EXIT_BACKOFF, "BACKOFF 30")
    assert _decide(sp) == (wctl.EXIT_BACKOFF, "BACKOFF 60")


def test_budget_trips_at_twelve(sp):
    """窗内第 12 次 ⇒ TRIP（§6「12/600s → watchdog 整体退出」）。"""
    seen = []
    for _ in range(wctl.TRIP_AT):
        code, line = _decide(sp)
        seen.append((code, line))
    assert seen[0] == (wctl.EXIT_ALLOW, "ALLOW")
    assert seen[wctl.MAX_RESTARTS - 1] == (wctl.EXIT_ALLOW, "ALLOW")
    assert seen[wctl.MAX_RESTARTS] == (wctl.EXIT_BACKOFF, "BACKOFF 30")
    assert seen[wctl.MAX_RESTARTS + 1] == (wctl.EXIT_BACKOFF, "BACKOFF 60")
    assert seen[-1] == (wctl.EXIT_TRIP, "TRIP"), f"第 12 次未 TRIP：{seen[-1]}"
    # 阶梯**不无限增长**（否则等价于永久停机而无人知道）
    assert seen[-2][1] == "BACKOFF 60"


def test_budget_stays_tripped_beyond_threshold(sp):
    """TRIP 之后继续调用仍是 TRIP —— 不得因为「数不清楚了」退回 ALLOW。"""
    for _ in range(wctl.TRIP_AT + 20):
        code, _ = _decide(sp)
    assert code == wctl.EXIT_TRIP


# ───────────────────────── 风暴不变量 ─────────────────────────

def test_budget_storm_window_is_bounded(sp):
    """**核心不变量**：热循环里狂调 budget，窗内 ALLOW 次数 **≤ MAX_RESTARTS**。

    这是 §5「风暴测试」的机制本体（§5 用 `watchdog.log` 每 10 分钟行数表述，
    那是接线后 .bat 侧的**代理量**；真正的机制是这里 —— 判决本身有界）。
    """
    allows = sum(1 for _ in range(200) if _decide(sp)[0] == wctl.EXIT_ALLOW)
    assert allows == wctl.MAX_RESTARTS, f"窗内 ALLOW {allows} 次，超过上限 {wctl.MAX_RESTARTS}"


def test_budget_window_prunes_old_restarts(sp):
    """窗**外**的历史重启不得计入 —— 否则预算会随时间单调累积、永不恢复。

    判据取**滑窗**而非累计计数：`fix-plan-guardian.md` §6 写的是「6/**600s**」。
    """
    old = time.time() - (wctl.WINDOW_SEC + 60)
    sp.write_text(json.dumps({"restart_times": [old] * 50}), encoding="utf-8")
    code, line = _decide(sp)
    assert code == wctl.EXIT_ALLOW, f"窗外的 50 次重启把预算吃掉了：{line}"


def test_budget_storm_then_quiet_recovers(sp):
    """打满 TRIP 后，窗一过预算**自然恢复**（不需要人工 reset）。"""
    for _ in range(wctl.TRIP_AT):
        _decide(sp)
    assert _decide(sp)[0] == wctl.EXIT_TRIP
    st = json.loads(sp.read_text(encoding="utf-8"))
    st["restart_times"] = [t - (wctl.WINDOW_SEC + 1) for t in st["restart_times"]]
    sp.write_text(json.dumps(st), encoding="utf-8")
    assert _decide(sp)[0] == wctl.EXIT_ALLOW


# ───────────────────────── 状态文件卫生 ─────────────────────────

def test_state_write_is_atomic_and_leaves_no_tmp(sp):
    """原子写：不得遗留 `.tmp`；内容可解析。"""
    _decide(sp)
    assert not list(sp.parent.glob("*.tmp")), "原子写遗留了 .tmp"
    json.loads(sp.read_text(encoding="utf-8"))


def test_budget_ignores_malformed_state_entries(sp):
    """状态文件是**外部可改的 JSON** ⇒ 非数值条目必须被忽略而不是崩掉预算。

    （守卫猜错缺失值的同族：判据取**类别**不取字面值。）
    """
    sp.write_text(json.dumps({"restart_times": ["oops", None, True, 1.0]}),
                  encoding="utf-8")
    code, line = _decide(sp)
    assert code == wctl.EXIT_ALLOW, f"脏状态文件把预算搞坏了：{line}"


def test_status_is_readonly(sp):
    """`status` 不得写入（只读诊断，不能偷偷消耗预算）。"""
    _decide(sp)
    before = sp.read_text(encoding="utf-8")
    assert wctl.cmd_status(sp) == 0
    assert sp.read_text(encoding="utf-8") == before


def test_reset_clears_budget(sp):
    """TRIP 后的人工恢复路径。"""
    for _ in range(wctl.TRIP_AT):
        _decide(sp)
    assert wctl.cmd_reset(sp) == 0
    assert _decide(sp)[0] == wctl.EXIT_ALLOW


# ───────────────────────── CLI 契约（.bat 会依赖） ─────────────────────────

def _cli(args, state: Path):
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(ROOT / "scripts" / "watchdog_ctl.py"),
         "--state", str(state), *args],
        capture_output=True, text=True, encoding="utf-8", timeout=60)


def test_cli_budget_stdout_is_a_single_machine_line(sp):
    """**stdout 恰好一行** —— .bat 用 `for /f "tokens=1,2"` 取用，多行会互相覆盖。"""
    r = _cli(["budget"], sp)
    assert r.returncode == wctl.EXIT_ALLOW, r.stderr
    assert r.stdout.strip() == "ALLOW"
    assert len(r.stdout.strip().splitlines()) == 1


def test_cli_budget_emits_backoff_seconds(sp):
    """退避判决的第二列必须是**秒数**（.bat 要靠它睡）。"""
    for _ in range(wctl.MAX_RESTARTS):
        _cli(["budget"], sp)
    r = _cli(["budget"], sp)
    assert r.returncode == wctl.EXIT_BACKOFF, r.stderr
    tok = r.stdout.strip().split()
    assert tok[0] == "BACKOFF" and tok[1].isdigit(), r.stdout


def test_cli_pace_exit_code(sp):
    """真实短睡眠 ⇒ 0（`pace 5` 的秒级版本，避免测试拖 5 秒）。"""
    r = _cli(["pace", "0.4"], sp)
    assert r.returncode == 0, r.stderr
