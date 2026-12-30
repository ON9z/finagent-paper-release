# -*- coding: utf-8 -*-
"""`scripts/audit_gate_shadow_samples.py`（账本 `A27` 的读取器）的**诚实性**守卫。

## 它守的是什么（⚠ 一句话）

⭐ **「读不到」⛔ 不许被报成「没有漏放样本」。**
⚠ 这是本仓反复吃过的形状（准则 07/09）：**工具层失败与「世界里没有」在输出上长得一样**。

## 双向夹逼（准则 05）

| 输入 | 期望 |
|---|---|
| 日志**不存在** | ⛔ **`rc != 0`** + 明说「读不到 ≠ 没有」 |
| 日志存在但**全坏行** | ⛔ **`rc != 0`** |
| 日志**只有干净放行**（真 0 条漏放） | ✅ **`rc == 0`**（⚠ 若这里也报错 ⇒ 闸恒红、比不做更坏） |
| 真日志 | ✅ **`rc == 0`**（⚠ 下界：解析行数必须 > 0） |

⚠ 只读；⛔ 不写账本、⛔ 不碰生产库、⛔ 不改那道闸。
⚠ 读退出码一律 **`subprocess.run` 捕获**，⛔ **不经过 shell 管道**（⚠ 本仓记过：
   `... 接 head` 之后读 `$?` 拿到的是 **下游那个命令**的 0 ⇒ **假绿**）。
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "audit_gate_shadow_samples.py"
REAL_LOG = ROOT / "logs" / "defect_claim_gate_decisions.jsonl"


def _run(log: str) -> tuple[int, str]:
    r = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "--log", log],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def test_script_exists():
    """⚠ 退化判定：脚本不在 ⇒ **FAIL，⛔ 不是 skip**（「没跑」≠「通过」）。"""
    assert SCRIPT.exists(), f"读取器不存在：{SCRIPT} ⇒ 这条守卫没有对象"


def test_missing_log_is_refused(tmp_path):
    """① 日志不存在 ⇒ ⛔ 必须非零退出，且**不许**输出「没有漏放样本」。"""
    rc, out = _run(str(tmp_path / "nope.jsonl"))
    assert rc != 0, f"⛔ 日志不存在却 rc=0 ⇒ 「读不到」被读成「没有」\n{out[:400]}"
    assert "读不到" in out or "不存在" in out, f"⛔ 拒绝的理由没说清\n{out[:400]}"


def test_all_bad_lines_is_refused(tmp_path):
    """② 有行但全解析不出 ⇒ ⛔ 必须非零退出。"""
    p = tmp_path / "bad.jsonl"
    p.write_text("not json\n{broken\n", encoding="utf-8")
    rc, out = _run(str(p))
    assert rc != 0, f"⛔ 全坏行却 rc=0\n{out[:400]}"


def test_genuine_zero_passes_but_says_so(tmp_path):
    """③ 真 0 条漏放 ⇒ ✅ rc=0，⚠ 且措辞必须写明「是本批实测为 0」。

    ⚠ 反向断言（准则 05）：若这里也非零 ⇒ 闸**恒红** ⇒ 比不做更坏。
    """
    p = tmp_path / "clean.jsonl"
    p.write_text(json.dumps({"decision": "pass", "code": "pass_clean",
                             "words": [], "would_have_blocked": False},
                            ensure_ascii=False) + "\n", encoding="utf-8")
    rc, out = _run(str(p))
    assert rc == 0, f"⛔ 真 0 条也报错 ⇒ 闸恒红\n{out[:400]}"
    assert "本批实测为 0" in out, f"⛔ 没说清「本批为 0 ≠ 不存在」\n{out[:400]}"


def test_real_log_parses_and_leak_field_is_derived(tmp_path):
    """④ 真日志（若在）⇒ ✅ rc=0，且**下界**：输出里必须有「原始行」与「可解析」。"""
    if not REAL_LOG.exists():
        import pytest
        pytest.skip("本机没有那份日志（⚠ skip 不等于通过：上面三条已覆盖诚实性）")
    rc, out = _run(str(REAL_LOG))
    assert rc == 0, f"⛔ 真日志读不了\n{out[:400]}"
    assert "原始行" in out and "可解析" in out, f"⛔ 下界行没打印 ⇒ 无法判断它是否真读到\n{out[:400]}"
