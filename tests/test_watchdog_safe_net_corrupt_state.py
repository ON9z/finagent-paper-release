# -*- coding: utf-8 -*-
"""watchdog 重启预算：**安全网自己的记忆读不出来时**的判决（A7 #72 同族，2026-09-26）。

## 被守的缺陷（形状：fail-open 打在安全网上）

`scripts/watchdog_ctl.py::_load_state`（改动前）把**文件损坏**与**文件不存在**折成
同一个返回值 `{"restart_times": []}`：

    read(corrupt) == read(missing)  ⇒  空表  ⇒  窗内 0 次  ⇒  ALLOW

而 ALLOW 正是这条安全网要拦的那个动作（§6：热重启是 #76「两个 web_server 实例 ⇒
重复下单」的弹药）。⇒ 安全网在**自己的记忆丢掉的那一刻**默认放行。

⚠ 这不是「设计如此」：同一份文件早就为**写**方向声明了相反的原则 ——
`cmd_budget` 末尾逐字「预算**写不下去**时**绝不能假装 ALLOW**」，降级退到阶梯末位；
接线预备件 `scripts/_watchdog_bat_v2.bat.txt:115` 也逐字写「an unparseable budget must
never silently degrade into "no budget"」—— 但那个 .bat 侧的守卫只挡得住**输出不可解析**，
挡不住**输出合法、判决恰好是 ALLOW**（本缺陷正是从这条缝里过去的）。

## 三态与判据

    ok       ⇒ 正常阶梯（ALLOW / BACKOFF / TRIP）
    corrupt  ⇒ 计数**未知** ⇒ ⛔ 不许 ALLOW，退到阶梯末位 BACKOFF 60（与写失败同一条
               降级）。⛔ 也不许 TRIP —— 那会把安全网变成停工。
    missing  ⇒ 保持「当作空表」的判决，但必须**出声**（见 `test_missing_...`）

⚠ 「条目级脏」≠「文件级损坏」：`restart_times` 里混进 `"oops"/None/True` 仍走 ALLOW
（`test_budget_ignores_malformed_state_entries` 锁的是那个**设计**）。只有整份文件
读不出/解不出/形状不对才算 corrupt。
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import scripts.watchdog_ctl as wctl  # noqa: E402


@pytest.fixture()
def sp(tmp_path) -> Path:
    """⚠ 状态文件一律落 tmp —— 绝不碰仓库根的 `.watchdog_state.json`（那是**生产**预算）。"""
    return tmp_path / ".watchdog_state.json"


def _decide(sp: Path):
    """跑一次 budget，返回 (退出码, stdout 机器行, stderr)。"""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = wctl.cmd_budget(sp)
    return code, out.getvalue().strip(), err.getvalue()


# ───────────────────── ① 喂靶：内嵌**改动前**的读法，证明缺陷真实 ─────────────────────

def _OLD_load_state_literal(path: Path) -> dict:
    """⭐ **已知坏样本** —— 改动前 `_load_state` 的**逐字内嵌副本**。

    ⛔ 刻意不写 `HEAD:scripts/watchdog_ctl.py`：本仓明确规定**不许拿 `HEAD:` 当坏样本**
    （一提交它就变成好版本 ⇒ 喂靶会静默失效）。字面量不随提交改变。
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            st = json.load(f)
        if isinstance(st, dict):
            st.setdefault("restart_times", [])
            return st
    except Exception:
        pass
    return {"restart_times": []}


def _read_state_under_old_reader(path: Path):
    """把坏读法**接回当前代码路径**：旧实现没有三态，永远声称 "ok"。"""
    return "ok", _OLD_load_state_literal(path)


_CORRUPT = '{"restart_times": [1,2,3'      # 形状：真损坏（截断的 JSON）


def test_known_bad_reader_reproduces_the_defect(sp):
    """喂靶第一半：**旧读法**在同一份坏样本上 ⇒ ALLOW（缺陷原样复现）。"""
    sp.write_text(_CORRUPT, encoding="utf-8")
    import unittest.mock as mock
    with mock.patch.object(wctl, "_read_state", _read_state_under_old_reader):
        bad_code, bad_line, _ = _decide(sp)
    assert (bad_code, bad_line) == (wctl.EXIT_ALLOW, "ALLOW"), (
        f"坏样本没能在旧读法上复现缺陷，这条喂靶失效：{(bad_code, bad_line)}")


def test_guard_is_not_vacuous_same_input_old_vs_new(sp):
    """⭐ **自证（喂靶第二半）**：同一份坏样本，新旧读法判决**必须不同**。

    这一条是「本文件的断言恒真吗」的答案：若有人把修复退回去，
    `good` 那一半立刻变红；若坏样本没有真的触发关键路径，`bad` 那一半变红。
    单向断言对「放松」方向失明 —— 这里两个方向都夹住了。
    """
    sp.write_text(_CORRUPT, encoding="utf-8")

    import unittest.mock as mock
    with mock.patch.object(wctl, "_read_state", _read_state_under_old_reader):
        bad = _decide(sp)[:2]
    sp.write_text(_CORRUPT, encoding="utf-8")     # 上一次调用写回了干净状态 ⇒ 复位
    good = _decide(sp)[:2]

    assert bad == (wctl.EXIT_ALLOW, "ALLOW"), f"旧读法应失守：{bad}"
    assert good == (wctl.EXIT_BACKOFF, f"BACKOFF {wctl.BACKOFF_LADDER[-1]}"), f"新读法应拒绝 ALLOW：{good}"
    assert bad != good, "新旧判决相同 ⇒ 这条判据守不住那个缺陷"


# ───────────────────── ② 守卫本体：corrupt 不许 ALLOW ─────────────────────

@pytest.mark.parametrize("content,why", [
    (_CORRUPT, "截断的 JSON"),
    ("not json at all", "根本不是 JSON"),
    ("[1,2,3]", "合法 JSON 但根不是 dict"),
    ('"a string"', "合法 JSON，根是字符串"),
    ('{"restart_times": 123}', "dict 在，restart_times 不是 list"),
    ('{"restart_times": {"a": 1}}', "restart_times 是 dict"),
    ('null', "根是 null"),
])
def test_corrupt_state_never_allows(sp, content, why):
    """**核心判据**：文件在、但读不出/形状不对 ⇒ 绝不 ALLOW（一律 BACKOFF 降级）。"""
    sp.write_text(content, encoding="utf-8")
    code, line, _ = _decide(sp)
    assert code == wctl.EXIT_BACKOFF, f"{why}：损坏状态给了 {line!r}（code={code}）"
    assert line == f"BACKOFF {wctl.BACKOFF_LADDER[-1]}", f"{why}：应退到阶梯末位，实得 {line!r}"


def test_corrupt_state_is_not_a_work_stoppage(sp):
    """⛔ 降级**不是** TRIP —— 安全网不许因为自己的文件坏了就整体退出（变成停工）。"""
    sp.write_text(_CORRUPT, encoding="utf-8")
    code, line, _ = _decide(sp)
    assert code != wctl.EXIT_TRIP, f"损坏被判成 TRIP ⇒ 把安全网变成了停工：{line!r}"
    assert code == wctl.EXIT_BACKOFF


def test_corrupt_state_does_not_crash(sp):
    """回归：`restart_times` 不是可迭代时，旧代码抛 TypeError（stdout 空行都没有）。"""
    sp.write_text('{"restart_times": 123}', encoding="utf-8")
    code, line, _ = _decide(sp)          # 未捕获的 TypeError 会在这里冒出来
    assert line.split()[0] == "BACKOFF" and code == wctl.EXIT_BACKOFF


def test_corrupt_state_is_not_silent(sp):
    """必须**出声**：静默地与正常读取不可区分，正是本条缺陷的形状。"""
    sp.write_text(_CORRUPT, encoding="utf-8")
    _, _, err = _decide(sp)
    assert "CORRUPT" in err.upper(), f"损坏状态没有留痕：{err!r}"


def test_corrupt_degrades_once_then_recovers(sp):
    """**一次性**降级：同一次调用就把干净状态写回去了 ⇒ 下一次即恢复正常。

    ⚠ 这条同时说明暴露量**有界**（这正是它至今没造成热重启风暴的原因之一）。
    """
    sp.write_text(_CORRUPT, encoding="utf-8")
    assert _decide(sp)[0] == wctl.EXIT_BACKOFF
    code, line, _ = _decide(sp)
    assert code == wctl.EXIT_ALLOW, f"损坏未自愈，第二次仍是 {line!r}"


def test_corrupt_is_recorded_in_last_budget(sp):
    """留痕可对账：`state_read` 必须出现在状态文件里。"""
    sp.write_text(_CORRUPT, encoding="utf-8")
    _decide(sp)
    st = json.loads(sp.read_text(encoding="utf-8"))
    assert st["last_budget"]["state_read"] == "corrupt", st["last_budget"]
    assert st["last_budget"]["decision"] == "BACKOFF"


# ───────────────────── ③ 边界：不许把这两头一起改坏 ─────────────────────

def test_entry_level_dirt_is_still_not_corruption(sp):
    """边界（锁**设计**，非缺陷）：`restart_times` 里的脏**条目**仍走 ALLOW。

    与 ② 的分界：脏条目由 `_is_num` 逐条滤掉；只有**整份文件**坏掉才算 corrupt。
    这条与 `test_budget_ignores_malformed_state_entries` 同向 —— 防止我这次的
    修复把「一个脏条目」也升级成「文件损坏」（那会把可用预算误判处降级）。
    """
    sp.write_text(json.dumps({"restart_times": ["oops", None, True, 1.0]}),
                  encoding="utf-8")
    code, line, _ = _decide(sp)
    assert code == wctl.EXIT_ALLOW, f"脏条目被误判成文件损坏：{line!r}"


def test_missing_state_allows_but_is_visible(sp):
    """边界（**有意的不对称**）：`missing` 保持 ALLOW，但必须报出来。

    `missing` ≠ `corrupt`：该文件被 `.gitignore` 覆盖 ⇒ 全新 clone 后必然不存在，
    那是「从来没有记忆」而不是「记忆丢了」；且暴露量有界（`cmd_budget` 无条件写回
    ⇒ 最坏是窗内前 MAX_RESTARTS 次 ALLOW，恰好是设计自己容忍的速率）。
    ⛔ 但它**不许静默** —— 这条断言就是那个「不许静默」。
    """
    assert not sp.exists()
    code, line, err = _decide(sp)
    assert code == wctl.EXIT_ALLOW, f"missing 应保持原判决：{line!r}"
    assert "no state" in err, f"missing 状态没有出声：{err!r}"


def test_missing_is_recorded_in_last_budget(sp):
    _decide(sp)
    st = json.loads(sp.read_text(encoding="utf-8"))
    assert st["last_budget"]["state_read"] == "missing", st["last_budget"]


def test_write_failure_still_fails_closed(sp, monkeypatch):
    """边界：**写**失败的既有 fail-closed 不许被本次改动弄坏（它是原判据，不是新判据）。"""
    def _boom(*_a, **_k):
        raise OSError("disk gone")

    sp.write_text(json.dumps({"restart_times": []}), encoding="utf-8")
    monkeypatch.setattr(wctl, "_save_state", _boom)
    code, line, err = _decide(sp)
    assert code == wctl.EXIT_BACKOFF, f"写失败不再 fail-closed：{line!r}"
    assert line == f"BACKOFF {wctl.BACKOFF_LADDER[-1]}"


# ───────────────────── ④ status：未知就报未知，不许编数字 ─────────────────────

def test_status_reports_corrupt_without_fabricating(sp, capsys):
    """`status` 在损坏时**不许**报 `count_in_window: 0` / `remaining_allow: 6`。

    「未知 ⇒ 不是没有」：编一个 0 或 6 就是同一条缺陷再上一层。
    ⚠ 退出码仍为 0（模块 docstring 的退出码表声明 `status: 0（只读）`）—— 不悄悄改契约。
    """
    sp.write_text(_CORRUPT, encoding="utf-8")
    assert wctl.cmd_status(sp) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["state_read"] == "corrupt" and got["state_readable"] is False
    assert got["count_in_window"] is None, got
    assert got["remaining_allow"] is None, got


def test_status_distinguishes_missing_from_corrupt(sp, capsys):
    """三态必须**可区分** —— `read(corrupt) == read(missing)` 正是缺陷的形状。"""
    assert wctl.cmd_status(sp) == 0
    missing = json.loads(capsys.readouterr().out)
    sp.write_text(_CORRUPT, encoding="utf-8")
    assert wctl.cmd_status(sp) == 0
    corrupt = json.loads(capsys.readouterr().out)
    assert missing["state_read"] == "missing", missing
    assert corrupt["state_read"] == "corrupt", corrupt
    assert missing["state_read"] != corrupt["state_read"]


def test_status_on_healthy_state_is_ok_and_readonly(sp, capsys):
    """正常态：`ok`、数字是数字，且**只读**（不消耗预算、不改文件）。"""
    _decide(sp)
    before = sp.read_text(encoding="utf-8")
    assert wctl.cmd_status(sp) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["state_read"] == "ok" and got["state_readable"] is True
    assert got["count_in_window"] == 1, got
    assert sp.read_text(encoding="utf-8") == before


# ───────────────────── ⑤ 跨模块：不许与权威实现各漂各的 ─────────────────────

def test_status_vocabulary_matches_atomic_state():
    """**跨模块词表一致性**（准则 17：「修一处不算修一类」的机制版）。

    本仓的状态读权威是 `src/utils/atomic_state.py::read_state`（它自己声明「再出现
    第三处时不会各漂各的」），而 `watchdog_ctl._load_state` **就是被漏掉的第三处**。
    这里**没有**合并实现（合并要连写侧的 `_checksum` 信封一起换，属另一次裁决），
    但把两侧的**词表**钉死：任一侧改了状态名而另一侧没改 ⇒ 这条变红。

    ⚠ 诚实边界：本断言只钉**词表**，⛔ 不钉两侧判决是否一致（那要合并实现才有意义）。
    """
    from src.utils import atomic_state

    canonical = {"ok", "missing", "corrupt"}
    # 权威侧：从它的 docstring 契约取（该模块把三态写在 docstring 里）
    assert 'status ∈ `{"ok", "missing", "corrupt"}`' in atomic_state.read_state.__doc__, (
        "权威实现的词表变了 ⇒ 本文件与 watchdog_ctl 都要跟着核")
    # 本侧：用真实输入遍历三态，而不是读源码字面量
    seen = set()
    for name, content in (("missing", None), ("corrupt", "not json"), ("ok", '{"restart_times": []}')):
        p = Path(__import__("tempfile").mkdtemp()) / f"{name}.json"
        if content is not None:
            p.write_text(content, encoding="utf-8")
        seen.add(wctl._read_state(p)[0])
    assert seen == canonical, f"watchdog_ctl 的状态词表漂了：{sorted(seen)}"

