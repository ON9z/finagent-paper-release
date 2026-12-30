# -*- coding: utf-8 -*-
"""⭐ 闸：**语料目录与工具登记表必须同步** —— 只许「已登记的都在语料里」，且**未登记的不得增长**。

## 为什么有这个文件（⚠ 2026-09-28 实测）

⭐ `docs/gf-quant-articles/`（语料）与 `scripts/_gf_quant_pull.py`（登记表）**是两处名单**：
- 语料 = **盘上真有的** `.md`
- 登记表 = `_gf_quant_pull.py:51-55` 那 5 条 ⇒ ⭐ **`--list` / `--fetch-known` 只认它** ✓

⚠ 实测：**语料 9 篇，登记表 5 条 ⇒ 4 篇在语料里但没登记** ✓ ⭐ 其中 `808014415`（**9,545 字，全语料最长**）
**正是账本 `K1` 里「Level-2 达成」所依据的两篇之一** ⇒ ⚠ **即：一条已声称的「达成」，依赖的是一篇工具看不见的文章** ✓

⇒ ⭐ 这就是那道闸要防的：**两处名单不同步，而「看不见」没有任何症状** ✓

## ⚠ 两个方向（⚠ 与 `test_no_zero_byte_junk_files.py` 同族）

1. **正向**：登记表里的每一条，**语料目录里必须有对应文件**（⛔ 否则 `--fetch-known` 会去抓一个不存在的 id）
2. **反向**：语料里新出现的、**未登记**的文件数 **≤ 基线**（⛔ 不许悄悄变多）

⚠ **本闸⛔ 不自动补登记** —— ⚠「该归 K1 的哪一类」是**判断**（⛔ 不是机械动作）⇒ ⭐ 归人/用户 ✓
⚠ 只读；⛔ 不写账本、⛔ 不改工具、⛔ 不碰生产库。
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CORPUS = ROOT / "docs" / "gf-quant-articles"
TOOL = ROOT / "scripts" / "_gf_quant_pull.py"

# ⭐⭐ 2026-09-28 普查基线：语料 **9** 篇 · 登记 **5** 条 ⇒ **4 篇未登记**
#   逐字（⚠ 可复跑：`python -X utf8 logs/tmp/_corpus_census.py`）：
#     `1080216291`（3,190 字）· `808014415`（9,545 字）· `856454236`（1,340 字）
#     · ⚠ `742844459`（2,102 字，**别家券商**「祁嫣然」，⚠ 前缀是「【金工】」⛔ 不是「【广发金工】」）
UNREGISTERED_BASELINE = 4
MIN_CORPUS = 5            # ⚠ 下界：语料文件不得少于这个（⛔ 防目录被清空后全绿）
MIN_REGISTERED = 4        # ⚠ 下界：登记条数不得少于这个（⛔ 防解析塌了还绿）


def _registered_ids() -> set[str]:
    """⭐ 登记表里的 id —— ⚠ 只认 `a/<id>_<num>` 这个形状（⛔ 不按行号，行号会漂）。"""
    src = TOOL.read_text(encoding="utf-8")
    # ⚠ 只取【登记表那一段】（`_KNOWN` 之类的变量体），⛔ 不把 docstring 里的例子也算进来
    body = src[src.find("_KNOWN") if "_KNOWN" in src else 0:]
    return set(re.findall(r'"a/(\d+)_\d+"', body))


def _corpus_ids() -> set[str]:
    return {f.name.split("_")[0] for f in CORPUS.glob("*.md")}


def test_census_is_not_vacuous():
    """⭐ 下界：两边都得解析出东西 —— ⛔「没跑」不等于「通过」。"""
    reg, cor = _registered_ids(), _corpus_ids()
    assert len(reg) >= MIN_REGISTERED, (
        "⛔ 登记表只解析出 " + str(len(reg)) + " 条（下界 " + str(MIN_REGISTERED) + "）"
        "⇒ 工具改了措辞 ⇒ ⭐ 本闸的解析要跟着改，⛔ 别把这个当通过")
    assert len(cor) >= MIN_CORPUS, (
        "⛔ 语料目录只解析出 " + str(len(cor)) + " 个 .md（下界 " + str(MIN_CORPUS) + "）"
        "⇒ 目录被清空或换了命名 ⇒ 本闸通过无意义")


def test_registered_articles_all_exist_in_corpus():
    """⭐ 正向：登记表里的每一条，**语料目录里必须有文件**。

    ⚠ 为什么：⛔ 否则 `--fetch-known` 会去抓一个**盘上不存在**的 id —— ⭐ 而它会**静默地少抓一篇** ✓
    """
    reg, cor = _registered_ids(), _corpus_ids()
    missing = sorted(reg - cor)
    assert not missing, (
        "⛔ 登记表里有 " + str(len(missing)) + " 条在语料目录里【没有文件】：\n  "
        + "\n  ".join(missing)
        + "\n⇒ ⭐ 要么补抓（`_gf_quant_pull.py --url`），要么从登记表移除 —— ⛔ 别让它悬着")


def test_unregistered_corpus_files_do_not_grow():
    """⭐⭐ 核心：**语料里有、登记表里没有**的文件数【只许减，⛔ 不许增】。

    ⚠ 为什么用上界而不是「清零」：⚠ 清零 = **替人判「该归哪一类」**（⛔ 那是判断）
      ⇒ ⭐ 本闸只**让这个数可见、且不许涨** ✓
    """
    extra = sorted(_corpus_ids() - _registered_ids())
    assert len(extra) <= UNREGISTERED_BASELINE, (
        "⛔ 「语料里有、登记表里没有」从 " + str(UNREGISTERED_BASELINE) + " **涨到** "
        + str(len(extra)) + " ⇒ ⭐ 又抓了一篇却没登记。\n"
        "   ⭐ 登记时**必须同时写它的 K1 类**（`other` / `level2(...)` / `alpha_monthly(...)`）。\n"
        "   ⚠ 本闸**不替你判类**（⛔ 那是判断）⇒ ⭐ 只把它报出来。\n   现在的：\n  "
        + "\n  ".join(extra))


def test_guard_fails_on_known_bad(monkeypatch):
    """⭐⭐ 自证：拿【已知会失败】的样本喂 ⇒ 必须真的红（⛔ 不喂靶就不知道它会不会红）。"""
    me = sys.modules[__name__]
    real_cor = _corpus_ids()
    real_reg = _registered_ids()

    # ① 正向：登记表里塞一个语料里没有的 id ⇒ 必须红
    monkeypatch.setattr(me, "_registered_ids", lambda: real_reg | {"__ZZ_FEED__"})
    with pytest.raises(AssertionError):
        test_registered_articles_all_exist_in_corpus()
    monkeypatch.undo()

    # ② 反向：语料里多塞一个未登记的 ⇒ 必须红
    monkeypatch.setattr(me, "_corpus_ids", lambda: real_cor | {"__ZZ_FEED__"})
    monkeypatch.setattr(me, "UNREGISTERED_BASELINE", len(real_cor - real_reg))
    with pytest.raises(AssertionError):
        test_unregistered_corpus_files_do_not_grow()
    monkeypatch.undo()

    # ③ 下界：把下界抬到天上 ⇒ 非空断言必须红（⚠ 证它真的会拦「解析塌了」）
    monkeypatch.setattr(me, "MIN_CORPUS", 10 ** 6)
    with pytest.raises(AssertionError):
        test_census_is_not_vacuous()
    monkeypatch.undo()
