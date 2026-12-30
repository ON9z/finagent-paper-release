# 喂靶：announcement_parser 输出契约闸（2026-10-06 · 重建版）

命令：把 `src/agent/announcement_parser.py` 换成 **HEAD（已知坏）版** ⇒ 跑
`tests/test_announcement_parser_contract_gate.py`。
判据：已知坏版本必须**变红**，且**不是基础设施级全红**（模块仍能 import、正对照仍绿）。

> ⚠ 本文件**不覆盖** `feedgate-announcement-parser-20261005.md` —— 那一份记录的是
> **另一个会话已丢失的** 同名测试（13 条，8 failed/5 passed）。本文件是**重建版**的喂靶输出。

## 已知坏版本（HEAD）命中旧表达式的证据
```
236:                imp = min(5, max(1, imp)) if imp else None
241:                    (str(d.get("summary") or "")[:200], imp, str(d.get("sentiment") or ""),
```

## 结果
```
FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[\u6d1e\u2461 importance=0-payload8]
FAILED tests/test_announcement_parser_contract_gate.py::test_second_run_repicks_and_writes_the_row
FAILED tests/test_announcement_parser_contract_gate.py::test_rejected_raw_lands_in_deadletter
FAILED tests/test_announcement_parser_contract_gate.py::test_sentiment_enum_is_same_sourced_as_the_prompt
FAILED tests/test_announcement_parser_contract_gate.py::test_gate_schema_has_no_additional_properties
12 failed, 5 passed in 0.83s
```

## 全部失败条目 + 失败文案（应全部是**本测试自己的契约断言**）
```
  FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[importance \u662f\u5b57\u7b26\u4e32-payload0]
  FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[importance \u8d8a\u754c(7)-payload1]
  FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[importance \u975e\u6574\u6570-payload2]
  FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[sentiment \u8d8a\u754c-payload3]
  FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[\u6d1e\u2460 summary \u4e3a\u7a7a\u4e32-payload5]
  FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[\u6d1e\u2460 \u4e0d\u7ed9 summary-payload6]
  FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[\u6d1e\u2461 importance \u7f3a\u5931-payload7]
  FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[\u6d1e\u2461 importance=0-payload8]
  FAILED tests/test_announcement_parser_contract_gate.py::test_second_run_repicks_and_writes_the_row
  FAILED tests/test_announcement_parser_contract_gate.py::test_rejected_raw_lands_in_deadletter
  FAILED tests/test_announcement_parser_contract_gate.py::test_sentiment_enum_is_same_sourced_as_the_prompt
  FAILED tests/test_announcement_parser_contract_gate.py::test_gate_schema_has_no_additional_properties
```

## 判读
- 红的是 `⛔ 坏样本被计成成功` / `⛔ 写了部分标注列` —— **本文件自己的断言文案** ⇒ 语义级。
- ⚠ **第一版喂靶是假的**：当时 13/15 是夹具 **ERROR**（`monkeypatch.setattr` 去 patch 旧版
  没有的 `_DEADLETTER_DIR` ⇒ 夹具炸）⇒ 全红**冒充**了喂靶成功。
  ⭐ 修法两条：① `raising=False`；② 替身**同时**实现 `chat`（旧路径）与 `chat_structured`（新路径）。
- 还原后 `sha256` 两边相等 ⇒ 无残留变异。

## 字节级还原
```
  喂靶前 sha256 = 0c8589f044ea4826f2903f646e20fa1841c1eea67001136845aa63ce06a0caf0
  喂靶后 sha256 = 0c8589f044ea4826f2903f646e20fa1841c1eea67001136845aa63ce06a0caf0
  ✅ 相等（无残留变异）
```
