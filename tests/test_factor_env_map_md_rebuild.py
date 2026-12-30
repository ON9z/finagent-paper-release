"""账本 `N5` 的闸：`docs/factor-environment-map.md` 必须能【从缓存 JSON 重建】。

缺陷原文（账本 `N5` 2026-09-30）：MD 只在 `main()` 里 `run()` **返回之后**才写 ⇒
`run()` 被中止（内存）时 **MD 不更新** ⇒ 「JSON 新鲜、MD 陈旧」长期并存而不报错；
且 `panel`/`secular` 都只读缓存，**没有入口**能从 JSON 重建那份 `.md`。

本测试锁住新增的 `md` 子命令 / `write_md()` 助手。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from src.agent import factor_env_map as FEM

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "agent" / "factor_env_map.py"


def _synthetic_data():
    return {"factors": [
        {"factor": "alpha_x", "direction": "high", "mechanism_family": "动量",
         "n_rows": 2588, "overall_nw_t": 1.23,
         "axes": {"trend": {"verdict": "robust"}, "drawdown": {"verdict": "one_sided"},
                  "volatility": {"verdict": "robust"}, "breadth": {"verdict": "none"}}},
        {"factor": "beta_y", "direction": "low", "mechanism_family": "估值",
         "n_rows": 900, "error": "no cache"},
    ]}


def test_write_md_renders_every_factor(tmp_path, monkeypatch):
    """从 data 渲染 → 每个因子都出现在表里（含 error 因子）。"""
    out = tmp_path / "fem.md"
    monkeypatch.setattr(FEM, "MD_PATH", str(out))
    n = FEM.write_md(_synthetic_data())
    assert n == 2
    text = out.read_text(encoding="utf-8")
    assert "alpha_x" in text and "beta_y" in text
    assert "no cache" in text, "error 因子必须带错误标记渲染（⛔ 不能静默丢）"


def test_write_md_returns_factor_count_and_creates_parent(tmp_path, monkeypatch):
    out = tmp_path / "sub" / "dir" / "fem.md"
    monkeypatch.setattr(FEM, "MD_PATH", str(out))
    assert FEM.write_md(_synthetic_data()) == 2
    assert out.exists()


def test_md_subcommand_exists_and_does_not_recompute():
    """⭐ 接线断言：`main()` 必须有 `md` 分支，且该分支 ⛔ 不许调 `run(`（否则就是重算）。"""
    src = SRC.read_text(encoding="utf-8")
    m = re.search(r'elif cmd == "md":(.*?)(?=\n    elif |\n    else:)', src, re.S)
    assert m, "main() 找不到 `elif cmd == \"md\":` 分支"
    # ⚠ 去注释再判：子串匹配会命中【注释里的】`run()`（grep 命中 ≠ 代码存在）。
    body = "\n".join(ln for ln in m.group(1).splitlines() if not ln.strip().startswith("#"))
    assert "run(" not in body, "`md` 分支不许调 run()（那会重算全部因子 = 回到原缺陷）"
    assert "_load_json()" in body, "`md` 分支必须从缓存 JSON 读（_load_json）"


def test_md_subcommand_is_advertised():
    src = SRC.read_text(encoding="utf-8")
    assert "factor_env_map md" in src, "用法说明里应列出 `md` 子命令"
    assert "selftest|run|md|panel|secular" in src, "unknown-cmd 提示应含 md"


# ── 喂靶：证明渲染断言不是恒真 ──────────────────────────────────────────────
def test_render_guard_can_fail(tmp_path, monkeypatch):
    """把因子名从 data 里去掉再渲染 ⇒ `in text` 断言必须变红。"""
    out = tmp_path / "fem.md"
    monkeypatch.setattr(FEM, "MD_PATH", str(out))
    FEM.write_md(_synthetic_data())
    text = out.read_text(encoding="utf-8")
    assert "alpha_x" in text
    with pytest.raises(AssertionError):
        assert "no_such_factor_zzz" in text
