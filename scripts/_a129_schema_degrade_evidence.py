# -*- coding: utf-8 -*-
"""A129 可复跑证据：**deepseek 对 `json_schema` 返回 400 ⇒ `chat_structured` 自动降级到 `json_object`**。

顾问 Q5 逐字要求的「一条可复跑证据」的**前半**（后半=写库路径拒绝写，
由 `tests/test_announcement_parser_contract_gate.py` 钉住，见同目录的 evidence 文档）。

跑法::

    python -X utf8 scripts/_a129_schema_degrade_evidence.py

⚠ 两段**独立**测量，⛔ 不是「我的代码说它降级了」：
  ① **裸请求**：直接 POST 一个 `response_format={"type":"json_schema",...}` ⇒ 期望 **HTTP 400**、
     body 里含 `response_format` + `unavailable/unsupported/not support`（= 能力探测判 unsupported 的**唯一**依据）。
  ② **走生产路径**：`LLMClient(provider="deepseek").chat_structured(...)` ⇒ 期望信封
     `capability="unsupported"` / `requested_mode="json_schema"` / `actual_mode="json_object"` /
     `degraded=True` / `ok=True`，且**真的拿到了合规内容**。

⭐ 为什么要①：准则 16「能直接量就别用代理」—— 只看②的 `capability` 字段是**读我自己的结论**；
   ①是**提供方自己**的回答。⭐ 且①与②必须**同一个模型**（`deepseek-flash`），否则两量不同源。

⛔ 本脚本**不写任何库**、⛔ 不覆盖任何生产文件；只发起两次只读的 API 调用 + 打印。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

from src.agent.announcement_parser import (                                   # noqa: E402
    _GATE_SCHEMA, _PROMPT, _SENTIMENTS, _SYSTEM,
)
from src.agent.llm_client import LLMClient, _SCHEMA_CAPABILITY_SEED           # noqa: E402

ANN = dict(title="某公司关于股东减持计划的公告", symbol="000001", ann_date="2026-10-06",
           body=("本公司股东某某计划自本公告披露之日起 15 个交易日后的 3 个月内，"
                 "通过集中竞价方式减持本公司股份不超过 2,000,000 股，占公司总股本比例不超过 2%。"
                 "本次减持计划不会导致公司控制权发生变更。") * 3,
           trunc_note="")


def part1_raw_probe(client: LLMClient) -> int:
    """① 裸请求 —— **提供方自己**对 `json_schema` 的回答。"""
    print("=" * 72)
    print("① 裸请求：response_format = json_schema（⛔ 不经本仓任何代码）")
    print("=" * 72)
    payload = {
        "model": client.model, "max_tokens": 16,
        "messages": [{"role": "user", "content": "return {\"a\":\"b\"}"}],
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "probe", "strict": True,
            "schema": {"type": "object", "properties": {"a": {"type": "string"}},
                       "required": ["a"]}}},
    }
    r = client._session.post(f"{client.api_base}/chat/completions",
                             json=payload, timeout=client.timeout)
    print(f"   HTTP status : {r.status_code}")
    body = (r.text or "").replace("\n", " ")[:400]
    print(f"   body        : {body}")
    low = body.lower()
    hit = ("response_format" in low) and any(
        k in low for k in ("unavailable", "unsupported", "not support"))
    print(f"   含 response_format 且含 unavailable/unsupported/not support : {hit}")
    print(f"   ⇒ 能力探测的唯一 unsupported 依据成立？ {r.status_code == 400 and hit}")
    return r.status_code


def part2_production_path(client: LLMClient) -> dict:
    """② 走生产路径 —— 信封是否**如实**反映了①。"""
    print()
    print("=" * 72)
    print("② 生产路径：chat_structured（与 announcement_parser 同一个 schema/提示词）")
    print("=" * 72)
    env = client.chat_structured(
        prompt=_PROMPT.format(**ANN), schema=_GATE_SCHEMA,
        system=_SYSTEM, temperature=0.2, max_tokens=2000,
        task="a129_evidence", fallback="return")
    show = {k: v for k, v in env.items() if k != "raw"}
    print("   信封（⛔ 略去 raw）:")
    print(json.dumps(show, ensure_ascii=False, indent=4))
    print()
    print("   ⭐ 断言：")
    checks = [
        ("capability == unsupported", env["capability"] == "unsupported"),
        ("requested_mode == json_schema", env["requested_mode"] == "json_schema"),
        ("actual_mode == json_object（= 真的降级了）", env["actual_mode"] == "json_object"),
        ("degraded is True（= 如实标注降级）", env["degraded"] is True),
        ("ok is True（= 降级后仍拿到合规内容）", env["ok"] is True),
        ("sentiment 在枚举内", env["parsed"].get("sentiment") in _SENTIMENTS),
    ]
    for name, ok in checks:
        print(f"      {'PASS' if ok else 'FAIL'}  {name}")
    return env


def main() -> int:
    client = LLMClient(provider="deepseek", task="a129_evidence")
    seed = _SCHEMA_CAPABILITY_SEED.get((client.provider, client.model), "<无 seed⇒走探测>")
    print(f"provider={client.provider}  model={client.model}  capability_seed={seed}")
    print()
    status = part1_raw_probe(client)
    env = part2_production_path(client)
    print()
    print("=" * 72)
    verdict = (status == 400 and env["actual_mode"] == "json_object"
               and env["degraded"] is True and env["ok"] is True)
    print(f"结论（两段一致？）：{'✅ 一致 —— 400 ⇒ 自动降级到 json_object，且内容合规' if verdict else '❌ 不一致 —— 见上面逐条'}")
    print("=" * 72)
    return 0 if verdict else 1


if __name__ == "__main__":
    raise SystemExit(main())
