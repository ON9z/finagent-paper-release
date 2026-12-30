# -*- coding: utf-8 -*-
"""A129 第 1 步 · 结构化输出闸门的**契约测试**（顾问 2026-10-06 Q2 给的可复跑判据）。

验收线（顾问逐字）::

    false_reject_count == 0   # 对 accept/ 全部通过
    false_accept_count == 0   # 对 reject/ 全部拒绝

⚠ 为什么这条测试**非有不可**：闸门是**新代码**，而它的坏法不是「不响」而是
「**误拒真正常应答**」⇒ 那会让公告解析**停止写库** = 我自己制造的停机。
⚠ 所以两个方向都必须量：**accept 不能拒**（假阳）、**reject 不能放**（假阴）。
   —— [[work-style-one-sided-assertion-blind-to-loosening]]。
"""
import json
import pytest

from src.agent.llm_client import (
    validate_structured, normalize_structured, schema_hash, _SCHEMA_CAPABILITY_SEED,
)

#: ⭐ 闸门 schema —— **⛔ 无 `additionalProperties`**（顾问 Q2：额外键只记 warning）。
GATE = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "importance": {"type": "integer", "minimum": 1, "maximum": 5},
        "sentiment": {"type": "string", "enum": ["利好", "利空", "中性"]},
    },
    "required": ["summary", "importance", "sentiment"],
}

# (名字, 原始文本, 是否应当通过)
CASES = [
    # ── accept：必须【不拒】 ──────────────────────────────────────────────
    ("valid_min", '{"summary":"公司股东拟减持不超过2%股份","importance":3,"sentiment":"利空"}', True),
    ("valid_extra_keys", '{"summary":"x","importance":3,"sentiment":"利空","confidence":0.9,"tone":"neg"}', True),
    ("valid_key_order", '{"sentiment":"中性","summary":"x","importance":2}', True),
    ("valid_importance_float_integral", '{"summary":"x","importance":3.0,"sentiment":"中性"}', True),
    ("valid_whitespace", '{"summary":"  x  ","importance":1,"sentiment":" 利好 "}', True),
    # ── reject：必须【拒绝】 ─────────────────────────────────────────────
    ("missing_importance", '{"summary":"x","sentiment":"中性"}', False),
    ("sentiment_not_enum", '{"summary":"x","importance":3,"sentiment":"正面"}', False),
    ("importance_out_of_range", '{"summary":"x","importance":6,"sentiment":"中性"}', False),
    ("importance_zero", '{"summary":"x","importance":0,"sentiment":"中性"}', False),
    ("importance_non_integral", '{"summary":"x","importance":3.5,"sentiment":"中性"}', False),
    ("importance_string", '{"summary":"x","importance":"3","sentiment":"中性"}', False),
    ("importance_bool", '{"summary":"x","importance":true,"sentiment":"中性"}', False),
    ("summary_empty", '{"summary":"","importance":3,"sentiment":"中性"}', False),
    ("summary_blank", '{"summary":"   ","importance":3,"sentiment":"中性"}', False),
    ("summary_null", '{"summary":null,"importance":3,"sentiment":"中性"}', False),
    ("not_json_object", '["a","b"]', False),
    ("not_json_at_all", '这不是 JSON', False),
]


def _check(raw: str) -> bool:
    """与 `chat_structured` 同一条路：parse → validate。返回 schema_valid。"""
    try:
        obj = json.loads(raw)
    except Exception:
        return False
    return not validate_structured(obj, GATE)


def test_contract_two_way():
    """⭐ 两个方向一起量（单向量会放过放松方向的洞）。"""
    false_reject = [n for n, raw, want in CASES if want and not _check(raw)]
    false_accept = [n for n, raw, want in CASES if not want and _check(raw)]
    assert false_reject == [], f"假阳（误拒真正常应答）: {false_reject}"
    assert false_accept == [], f"假阴（放过了坏应答）: {false_accept}"
    # ⭐ 分母自证（[[work-style-counting-guard-must-assert-its-floor]]）：
    #    若 CASES 被误删空，上面两条会【空满足】而全绿。
    assert len(CASES) >= 17, f"用例被删空 ⇒ 上面两条是空真: {len(CASES)}"
    assert sum(1 for _, _, w in CASES if w) >= 5
    assert sum(1 for _, _, w in CASES if not w) >= 12


def test_contract_two_way_actually_goes_red():
    """⭐ 机制自证：拿**已知坏**的校验器喂同一批用例 ⇒ **必须红**。

    ⚠ 不喂这一口，`test_contract_two_way` 就只是「跑过了」，⛔ 不证明它能抓到东西
      （[[work-style-guard-must-fail-on-known-bad]]）。
    """
    def always_ok(raw):
        return True                                  # 已知坏：什么都不拦
    false_accept = [n for n, raw, want in CASES if not want and always_ok(raw)]
    assert len(false_accept) >= 12, "喂靶失败：坏校验器竟然没放过足够多的 reject 用例"
    # 另一头：已知坏 = 什么都拦 ⇒ 假阳必须出现
    def always_reject(raw):
        return False
    false_reject = [n for n, raw, want in CASES if want and not always_reject(raw)]
    assert len(false_reject) >= 5, "喂靶失败：坏校验器竟然没误拒 accept 用例"


def test_additional_properties_both_directions():
    """`additionalProperties` 两个方向都量（顾问：gate ⛔ 不用 False，但线格可能用）。"""
    strict = {**GATE, "additionalProperties": False}
    assert validate_structured({"summary": "x", "importance": 3, "sentiment": "中性"}, strict) == []
    extra = {"summary": "x", "importance": 3, "sentiment": "中性", "confidence": 0.9}
    assert validate_structured(extra, strict), "严格 schema 必须拒额外键"
    assert validate_structured(extra, {**GATE, "additionalProperties": True}) == []
    # 未实现的形式必须响亮失败，⛔ 不静默放行
    assert validate_structured({"summary": "x"}, {**GATE, "additionalProperties": {"type": "string"}})


def test_unknown_schema_keyword_is_loud():
    """⭐ 闸门自证：不认识的 schema 关键字 ⇒ **报错**，⛔ 不静默放行。

    ⚠ 这是「守卫猜错缺失值」那一族（[[work-style-guard-wrong-missing-value]]）：
      若校验器遇到看不懂的关键字就当没看见，那我写的每一条约束都可能是**空真**。
    """
    bad_schema = {"type": "object", "properties": {"a": {"type": "string"}},
                  "required": ["a"], "oneOf": [{"required": ["a"]}]}  # oneOf 未实现
    errs = validate_structured({"a": "x"}, bad_schema)
    assert errs and "oneOf" in errs[0], f"未实现的关键字必须报错，实得: {errs}"


def test_normalize_whitelists_and_ints():
    """归一：只取白名单键 + 去空白 + 无损整数化（额外键**不进库**）。"""
    obj = {"summary": "  x  ", "importance": 3.0, "sentiment": " 利好 ",
           "confidence": 0.9}
    out = normalize_structured(obj, GATE)
    assert out == {"summary": "x", "importance": 3, "sentiment": "利好"}, out
    assert isinstance(out["importance"], int) and not isinstance(out["importance"], bool)
    assert "confidence" not in out, "额外键必须被白名单滤掉"


def test_normalize_is_not_a_validator():
    """⚠ 已声明的边界：`normalize_structured` **不校验** —— 它只归一形状。

    所以「写库前必须既 `schema_valid` 又归一」这两步**都得做**，
    ⛔ 不能拿归一替代校验（那会把 `{"importance": 9}` 归一成 `{"importance": 9}` 照写）。
    """
    out = normalize_structured({"summary": "x", "importance": 9, "sentiment": "中性"}, GATE)
    assert out["importance"] == 9                       # 归一**没有**修它
    assert validate_structured(out, GATE), "而校验器必须抓住它"


def test_schema_hash_is_order_stable():
    a = {"type": "object", "required": ["x"], "properties": {"x": {"type": "string"}}}
    b = {"properties": {"x": {"type": "string"}}, "required": ["x"], "type": "object"}
    assert schema_hash(a) == schema_hash(b)
    assert schema_hash(a) != schema_hash({**a, "required": []})


def test_capability_seed_matches_measured_reality():
    """⭐ 实测钉死（2026-10-06）：deepseek 两个模型对 `json_schema` 回 **HTTP 400**。

    ⚠ 若哪天它们支持了，这条会红 —— 那正是提醒去改 seed 的信号（seed 本就会腐烂）。
    """
    assert _SCHEMA_CAPABILITY_SEED[("deepseek", "deepseek-flash")] == "unsupported"
    assert _SCHEMA_CAPABILITY_SEED[("deepseek", "deepseek-v4-pro")] == "unsupported"
    assert _SCHEMA_CAPABILITY_SEED[("ollama", "qwen2.5-3b-instruct")] == "supported"
