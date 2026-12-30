"""backlog `#7` 第二处：`structural_validator` 的状态文件（`C1` 的**同类第二处**）。

## 为什么要有这个文件

`scheduler.py` 在 `#81`(2026-09-20) 修过「截断写 + 读侧静默 `return {}`」，
而 `structural_validator._save_state/_load_state` **逐字是修复前的那个形状**：

    with open(_STATE_FILE, "w", ...): json.dump(...)   # 截断写
    except Exception: pass                             # 写失败静默
    except Exception: return {}                        # 读失败静默（=连续FAIL计数从0重来）

⇒ 只修 `scheduler` 一处 = 把「看得见的噪声」换成「看不见的污染」（准则 17）。
本文件的判据是**这个第二处真的接上了共享实现**，⛔ 不是"helper 自己跑通了"。

⚠ 只碰 `tmp_path`，⛔ 绝不碰 `<EXCLUDED_DATA_ROOT>`。
"""
from __future__ import annotations

import json
import os

import pytest

from src.agent import structural_validator as SV


@pytest.fixture()
def sf(tmp_path, monkeypatch):
    p = tmp_path / "structural_validation_state.json"
    monkeypatch.setattr(SV, "_STATE_FILE", str(p))
    return p


def test_roundtrip(sf):
    """基线：写进去、读回来，内容一致（⚠ 也不能因此把 `_checksum` 泄给调用方）。"""
    st = {"bond_neg_corr": {"consec_fail": 2, "last": "2026-08-31"}}
    SV._save_state(st)
    got = SV._load_state()
    assert got == st, got
    assert "_checksum" not in got and "_v" not in got


def test_midwrite_failure_does_not_truncate(sf, monkeypatch):
    """⭐⭐ **本文件的主判据**（在旧实现上必红）。

    旧实现是 `open(path,"w")` 截断写 ⇒ `json.dump` 中途抛异常的瞬间，**文件已经被清空**
    ⇒ 连续 FAIL 计数**全部丢失**（信念退休判定从此从头算）。新实现走 tmp+replace。
    """
    SV._save_state({"b": {"consec_fail": 1}})
    good = sf.read_text(encoding="utf-8")
    assert json.loads(good)["b"]["consec_fail"] == 1

    monkeypatch.setattr(json, "dump",
                        lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    SV._save_state({"b": {"consec_fail": 2}})          # ⚠ 不许抛（沿用旧行为）
    assert sf.read_text(encoding="utf-8") == good, "非原子写: 旧状态被截断了"
    assert [f for f in os.listdir(os.path.dirname(str(sf))) if ".tmp" in f] == [], \
        "失败后留下半成品 tmp"


def test_corrupt_is_quarantined_and_still_returns_empty(sf):
    """⚠ **沿用**旧语义（损坏 ⇒ `{}`）但让它**可见**：留证备份存在。

    ⚠ 本项**不改**「损坏⇒从0重算」这个语义（改它会动信念退休判定，属另一项裁决）——
    只保证它不再**静默**。⛔ 别把这条读成"损坏已被修好"。
    """
    sf.write_text("{not json", encoding="utf-8")
    assert SV._load_state() == {}
    q = [f for f in os.listdir(os.path.dirname(str(sf))) if ".corrupt-" in f]
    assert len(q) == 1, q
    assert sf.exists(), "原件必须留着（可能只是瞬时占用）"


def test_checksum_mismatch_is_detected(sf):
    """⭐ `json.load` 拦不住的那一类：合法 JSON 但内容对不上 ⇒ 也必须当损坏。"""
    import src.utils.atomic_state as A
    A.write_state(str(sf), {"b": {"consec_fail": 3}})
    t = json.loads(sf.read_text(encoding="utf-8"))
    t["b"]["consec_fail"] = 0                                  # 有人把它改回去了
    sf.write_text(json.dumps(t), encoding="utf-8")
    assert SV._load_state() == {}
    assert [f for f in os.listdir(os.path.dirname(str(sf))) if ".corrupt-" in f]


def test_stale_tmp_reclaimed(sf):
    """⚠ 与 `scheduler` **同一处理**：陈旧且 pid 不存在的 tmp 要在读时被回收。"""
    dead = f"{sf}.tmp999999"
    open(dead, "w", encoding="utf-8").write("{}")
    os.utime(dead, (os.path.getmtime(dead) - 7200,) * 2)
    SV._load_state()
    assert not os.path.exists(dead)
