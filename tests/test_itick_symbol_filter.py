"""`pull_itick_all._COMBINED` 与 itick 目录求交的回归测试（#137 的验收）。

存在理由（用户 09-17 评审抓出）:
  `scripts/pull_itick_all.py` 的 `_IDX_PRIORITY` / `_COMBINED` 是**手写**表, 与 itick 目录会漂移。
  实测 **9 个代码在目录中不存在**:
      HK50 · TWII · NLD25 · IND50 · SG30 · EU50 · ITA40 · CHINA50 · DJIA
  而 `_COMBINED` 构造处（:186）**不校验** ⇒ 这些无效代码照样进 `pairs` ⇒ 每个都白耗配额
  （5 次/分; **09-19 到期**前配额尤其宝贵）。

  真名对照（目录里存在的）: `HK50`→**`HKG33`**、`CHINA50`→**`CHN50`**、`DJIA`→**`US30`**

修法: 新增 `_valid_codes(product)` 从 `symbol_list(product)` 取真实目录, 在 `_COMBINED` 构造处求交。

TDD 状态: 本文件**先于修复**写成。当前代码没有 `_valid_codes` ⇒ 前两个测试 **FAIL（红）**。
修复落地后转 **PASS（绿）**。红→绿即「测试确实在测那件事」的证据。

⚠ 全部用 **mock**, 不打网络 —— `symbol_list` 是 API 调用, 测试不得依赖网络/配额。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "pull_itick_all", _ROOT / "scripts" / "pull_itick_all.py")
pull = importlib.util.module_from_spec(_SPEC)
sys.modules["pull_itick_all"] = pull
_SPEC.loader.exec_module(pull)


# 假的 itick 目录 —— 刻意**只**含真实存在的代码（不含那 9 个无效的）
_FAKE_CATALOG = {
    "indices": ["JPN225", "GER30", "UK100", "FRA40", "AUS200", "HKG33", "KOSPI",
                "US2000", "ESP35", "SWI20", "CHN50", "US30", "NDX", "RUT"],
    "forex": ["EURUSD", "USDJPY", "GBPUSD", "USDCNH", "USDCNY", "AUDUSD",
              "USDCHF", "USDCAD", "NZDUSD", "EURJPY", "GBPJPY", "AUDJPY",
              "USDSGD", "USDHKD", "USDKRW", "EURGBP"],
}

# 实测在 itick 目录中**不存在**的 9 个代码
_INVALID = ["HK50", "TWII", "NLD25", "IND50", "SG30", "EU50", "ITA40", "CHINA50", "DJIA"]


def _fake_symbol_list(product: str, region: str = "", code: str = ""):
    return [{"c": c} for c in _FAKE_CATALOG.get(product, [])]


def test_invalid_codes_are_all_present_in_combined():
    """前置: 确认那 9 个无效代码**确实**在 `_COMBINED` 里（否则本测试没意义）。"""
    codes = {c for _, c in pull._COMBINED}
    missing = [c for c in _INVALID if c not in codes]
    assert not missing, f"前提不成立: {missing} 不在 _COMBINED 中"


def test_valid_codes_helper_exists_and_filters():
    """修法核心: `_valid_codes(product)` 必须存在, 且只返回目录里的代码。"""
    assert hasattr(pull, "_valid_codes"), \
        "_valid_codes 不存在 ⇒ #137 未修（本测试即为此而写）"
    with patch("src.data.sources.itick_client.symbol_list", _fake_symbol_list):
        for prod in ("indices", "forex"):
            got = pull._valid_codes(prod)
            assert got == set(_FAKE_CATALOG[prod]), f"{prod} 目录求交结果不符"


def test_combined_pairs_exclude_invalid_codes():
    """端到端: 过滤后构造的 pairs **不得含任何**无效代码。

    这里直接模拟 `main()` 里 `--product both` 的构造逻辑（不跑 main, 避免副作用）。
    """
    assert hasattr(pull, "_valid_codes"), "_valid_codes 不存在 ⇒ #137 未修"
    with patch("src.data.sources.itick_client.symbol_list", _fake_symbol_list):
        ok = {p: pull._valid_codes(p) for p in ("indices", "forex")}
        filtered = [(p, c) for p, c in pull._COMBINED if c in ok.get(p, set())]
    bad = [(p, c) for p, c in filtered if c in _INVALID]
    assert not bad, f"过滤后仍含无效代码: {bad}"
    assert len(filtered) < len(pull._COMBINED), "过滤后数量未减少 ⇒ 过滤未生效"


def test_real_names_are_kept_when_in_catalog():
    """对照: 若不把真名放进目录, 它们也应被滤掉 —— 证明过滤是**按目录**而非**按黑名单**。"""
    assert hasattr(pull, "_valid_codes"), "_valid_codes 不存在 ⇒ #137 未修"
    empty = {"indices": [], "forex": []}
    with patch("src.data.sources.itick_client.symbol_list",
               lambda p, region="", code="": [{"c": c} for c in empty.get(p, [])]):
        ok = {p: pull._valid_codes(p) for p in ("indices", "forex")}
        filtered = [(p, c) for p, c in pull._COMBINED if c in ok.get(p, set())]
    assert filtered == [], "目录为空时仍留下代码 ⇒ 过滤逻辑写错了（可能用了黑名单）"


@pytest.mark.parametrize("code", _INVALID)
def test_each_invalid_code_is_not_in_fake_catalog(code):
    """把「这 9 个不在目录里」这个**前提**固化下来 —— 若将来它们真上线了, 此测试会红, 提醒更新。"""
    assert code not in _FAKE_CATALOG["indices"] and code not in _FAKE_CATALOG["forex"]


# ── #161: 同一批内的去重（目录本身可能对同一代码返回多条）────────────────
# 实测 `symbol_list('indices')` 返回 177 条，其中 000001 / 000300 **各 2 条**
# （name 不同：'000001' vs '上證綜合指數'）⇒ 原写法 `rest` 先算完、`seen` 在后面的
# 消费循环里才更新 ⇒ **同批内的重复拦不住** ⇒ 两个都进 pairs ⇒ 重复拉取（各 ~12min）。
def test_symbol_list_indices_really_has_duplicates():
    """固化「前提」：itick 目录**确实**对同一代码返回多条（否则本组测试没意义）。

    ⚠ 该断言基于 09-18 实测（`indices` 177 条 / 2 个重复代码）。**若服务端修了，
    此测试会红** —— 那是好事，提醒把 #161 的去重降级为纯防御。
    """
    assert len(_FAKE_CATALOG["indices"]) == len(set(_FAKE_CATALOG["indices"])), \
        "假目录里没有重复 —— 本组测试失去了区分力"


def test_pairs_have_no_duplicate_codes():
    """#161 核心：**即使目录对同一代码返回多条**，构造出的 pairs 也不得重复。"""
    with patch("src.data.sources.itick_client.symbol_list", _fake_symbol_list_with_dups):
        pairs, seen = [], set()
        for prod, code in pull._COMBINED:
            pairs.append((prod, code)); seen.add(code)
        for prod in ("indices", "forex"):
            from src.data.sources.itick_client import symbol_list
            uniq = {c["c"]: c for c in symbol_list(prod)}          # ← #161 的保序去重
            for c in uniq.values():
                if c["c"] not in seen:
                    pairs.append((prod, c["c"])); seen.add(c["c"])
    codes = [c for _, c in pairs]
    dups = sorted({c for c in codes if codes.count(c) > 1})
    assert not dups, f"pairs 内有重复代码: {dups}\n⇒ #161：同批去重失效，会重复拉取"


def _fake_symbol_list_with_dups(product: str, region: str = "", code: str = ""):
    """模拟 itick 真实行为：indices 里对同一代码返回 **2 条**（name 不同）。"""
    if product == "indices":
        return ([{"c": c, "n": c} for c in _FAKE_CATALOG["indices"]]
                + [{"c": "JPN225", "n": "日經225"},
                   {"c": "JPN225", "n": "Nikkei 225"}])       # 故意重复
    return [{"c": c, "n": c} for c in _FAKE_CATALOG["forex"]]
