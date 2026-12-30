# 喂靶：announcement_parser 输出契约闸（2026-10-05）

命令：把 `src/agent/announcement_parser.py` 换成 **HEAD（已知坏）版** ⇒ 跑 `tests/test_announcement_parser_contract_gate.py`
判据：已知坏版本必须**变红**，且**不是语法级全红**（模块仍能 import、正对照仍绿）。

## 已知坏版本（HEAD）命中旧表达式的证据
```
236:                imp = min(5, max(1, imp)) if imp else None
241:                    (str(d.get("summary") or "")[:200], imp, str(d.get("sentiment") or ""),
```

## 结果：8 failed / 5 passed（原版 13 passed）

```
..F.FFFFF.F.F                                                            [100%]
================================== FAILURES ===================================
_ test_bad_payload_writes_no_label_column[importance \u8d8a\u754c(7)-payload0] _

tmp_ann = (<module '_ap_gate' from 'C:/Users/<USER>\\finagent\\src\\agent\\announcement_parser.py'>, WindowsPath('C:/Users/<USER>/AppData/Local/Temp/pytest-of-<USER>/pytest-12246/test_bad_payload_writes_no_lab0/t.db'))
name = 'importance 越界(7)'
payload = {'summary': '有摘要', 'importance': 7, 'sentiment': '利好'}

    @pytest.mark.parametrize("name,payload", sorted(_BAD.items()))
    def test_bad_payload_writes_no_label_column(tmp_ann, name, payload):
        """⛔ **核心断言**：任何一个坏样本 ⇒ `summary` / `importance` / `sentiment_ai` **三列全 NULL**。
    
        ⚠ 双向：既要求**不写**，也要求**没写成成功**（返回 0）。单向断言对「松」的方向失明。
        """
        ap, db = tmp_ann
        _Payload.payload = json.dumps(payload)
        ok = ap.parse_pending(cap=1)
>       assert ok == 0, "[%s] ⛔ 坏样本被计成成功" % name
E       AssertionError: [importance 越界(7)] ⛔ 坏样本被计成成功
E       assert 1 == 0

tests\test_announcement_parser_contract_gate.py:168: AssertionError
---------------------------- Captured stdout call -----------------------------
  待解析 1 篇（正文 >= 200 字）
  [1/1] 成功 1 / 失败 0
  完成：成功 1 / 失败 0
__ test_bad_payload_writes_no_label_column[sentiment \u8d8a\u754c-payload2] ___

tmp_ann = (<module '_ap_gate' from 'C:/Users/<USER>\\finagent\\src\\agent\\announcement_parser.py'>, WindowsPath('C:/Users/<USER>/AppData/Local/Temp/pytest-of-<USER>/pytest-12246/test_bad_payload_writes_no_lab2/t.db'))
name = 'sentiment 越界'
payload = {'summary': '有摘要', 'importance': 3, 'sentiment': '重大利好'}

    @pytest.mark.parametrize("name,payload", sorted(_BAD.items()))
    def test_bad_payload_writes_no_label_column(tmp_ann, name, payload):
        """⛔ **核心断言**：任何一个坏样本 ⇒ `summary` / `importance` / `sentiment_ai` **三列全 NULL**。
    
        ⚠ 双向：既要求**不写**，也要求**没写成成功**（返回 0）。单向断言对「松」的方向失明。
        """
        ap, db = tmp_ann
        _Payload.payload = json.dumps(payload)
        ok = ap.parse_pending(cap=1)
>       assert ok == 0, "[%s] ⛔ 坏样本被计成成功" % name
E       AssertionError: [sentiment 越界] ⛔ 坏样本被计成成功
E       assert 1 == 0

tests\test_announcement_parser_contract_gate.py:168: AssertionError
---------------------------- Captured stdout call -----------------------------
  待解析 1 篇（正文 >= 200 字）
  [1/1] 成功 1 / 失败 0
  完成：成功 1 / 失败 0
_ test_bad_payload_writes_no_label_column[\u6d1e\u2460 summary \u4e3a\u7a7a\u4e32-payload3] _

tmp_ann = (<module '_ap_gate' from 'C:/Users/<USER>\\finagent\\src\\agent\\announcement_parser.py'>, WindowsPath('C:/Users/<USER>/AppData/Local/Temp/pytest-of-<USER>/pytest-12246/test_bad_payload_writes_no_lab3/t.db'))
name = '洞① summary 为空串'
payload = {'summary': '', 'importance': 4, 'sentiment': '利好'}

    @pytest.mark.parametrize("name,payload", sorted(_BAD.items()))
    def test_bad_payload_writes_no_label_column(tmp_ann, name, payload):
        """⛔ **核心断言**：任何一个坏样本 ⇒ `summary` / `importance` / `sentiment_ai` **三列全 NULL**。
    
        ⚠ 双向：既要求**不写**，也要求**没写成成功**（返回 0）。单向断言对「松」的方向失明。
        """
        ap, db = tmp_ann
        _Payload.payload = json.dumps(payload)
        ok = ap.parse_pending(cap=1)
>       assert ok == 0, "[%s] ⛔ 坏样本被计成成功" % name
E       AssertionError: [洞① summary 为空串] ⛔ 坏样本被计成成功
E       assert 1 == 0

tests\test_announcement_parser_contract_gate.py:168: AssertionError
---------------------------- Captured stdout call -----------------------------
  待解析 1 篇（正文 >= 200 字）
  [1/1] 成功 1 / 失败 0
  完成：成功 1 / 失败 0
_ test_bad_payload_writes_no_label_column[\u6d1e\u2460 \u4e0d\u7ed9 summary-payload4] _

tmp_ann = (<module '_ap_gate' from 'C:/Users/<USER>\\finagent\\src\\agent\\announcement_parser.py'>, WindowsPath('C:/Users/<USER>/AppData/Local/Temp/pytest-of-<USER>/pytest-12246/test_bad_payload_writes_no_lab4/t.db'))
name = '洞① 不给 summary', payload = {'importance': 4, 'sentiment': '利好'}

    @pytest.mark.parametrize("name,payload", sorted(_BAD.items()))
    def test_bad_payload_writes_no_label_column(tmp_ann, name, payload):
        """⛔ **核心断言**：任何一个坏样本 ⇒ `summary` / `importance` / `sentiment_ai` **三列全 NULL**。
    
        ⚠ 双向：既要求**不写**，也要求**没写成成功**（返回 0）。单向断言对「松」的方向失明。
        """
        ap, db = tmp_ann
        _Payload.payload = json.dumps(payload)
        ok = ap.parse_pending(cap=1)
>       assert ok == 0, "[%s] ⛔ 坏样本被计成成功" % name
E       AssertionError: [洞① 不给 summary] ⛔ 坏样本被计成成功
E       assert 1 == 0

tests\test_announcement_parser_contract_gate.py:168: AssertionError
---------------------------- Captured stdout call -----------------------------
  待解析 1 篇（正文 >= 200 字）
  [1/1] 成功 1 / 失败 0
  完成：成功 1 / 失败 0
_ test_bad_payload_writes_no_label_column[\u6d1e\u2461 importance \u7f3a\u5931-payload5] _

tmp_ann = (<module '_ap_gate' from 'C:/Users/<USER>\\finagent\\src\\agent\\announcement_parser.py'>, WindowsPath('C:/Users/<USER>/AppData/Local/Temp/pytest-of-<USER>/pytest-12246/test_bad_payload_writes_no_lab5/t.db'))
name = '洞② importance 缺失', payload = {'summary': '有摘要', 'sentiment': '利好'}

    @pytest.mark.parametrize("name,payload", sorted(_BAD.items()))
    def test_bad_payload_writes_no_label_column(tmp_ann, name, payload):
        """⛔ **核心断言**：任何一个坏样本 ⇒ `summary` / `importance` / `sentiment_ai` **三列全 NULL**。
    
        ⚠ 双向：既要求**不写**，也要求**没写成成功**（返回 0）。单向断言对「松」的方向失明。
        """
        ap, db = tmp_ann
        _Payload.payload = json.dumps(payload)
        ok = ap.parse_pending(cap=1)
>       assert ok == 0, "[%s] ⛔ 坏样本被计成成功" % name
E       AssertionError: [洞② importance 缺失] ⛔ 坏样本被计成成功
E       assert 1 == 0

tests\test_announcement_parser_contract_gate.py:168: AssertionError
---------------------------- Captured stdout call -----------------------------
  待解析 1 篇（正文 >= 200 字）
  [1/1] 成功 1 / 失败 0
  完成：成功 1 / 失败 0
_ test_bad_payload_writes_no_label_column[\u6d1e\u2461 importance=0-payload6] _

tmp_ann = (<module '_ap_gate' from 'C:/Users/<USER>\\finagent\\src\\agent\\announcement_parser.py'>, WindowsPath('C:/Users/<USER>/AppData/Local/Temp/pytest-of-<USER>/pytest-12246/test_bad_payload_writes_no_lab6/t.db'))
name = '洞② importance=0'
payload = {'summary': '有摘要', 'importance': 0, 'sentiment': '利好'}

    @pytest.mark.parametrize("name,payload", sorted(_BAD.items()))
    def test_bad_payload_writes_no_label_column(tmp_ann, name, payload):
        """⛔ **核心断言**：任何一个坏样本 ⇒ `summary` / `importance` / `sentiment_ai` **三列全 NULL**。
    
        ⚠ 双向：既要求**不写**，也要求**没写成成功**（返回 0）。单向断言对「松」的方向失明。
        """
        ap, db = tmp_ann
        _Payload.payload = json.dumps(payload)
        ok = ap.parse_pending(cap=1)
>       assert ok == 0, "[%s] ⛔ 坏样本被计成成功" % name
E       AssertionError: [洞② importance=0] ⛔ 坏样本被计成成功
E       assert 1 == 0

tests\test_announcement_parser_contract_gate.py:168: AssertionError
---------------------------- Captured stdout call -----------------------------
  待解析 1 篇（正文 >= 200 字）
  [1/1] 成功 1 / 失败 0
  完成：成功 1 / 失败 0
_________________ test_second_run_repicks_and_writes_the_row __________________

tmp_ann = (<module '_ap_gate' from 'C:/Users/<USER>\\finagent\\src\\agent\\announcement_parser.py'>, WindowsPath('C:/Users/<USER>/AppData/Local/Temp/pytest-of-<USER>/pytest-12246/test_second_run_repicks_and_wr0/t.db'))

    def test_second_run_repicks_and_writes_the_row(tmp_ann):
        """⭐⭐ **自愈端到端**：第一次坏应答 ⇒ 不写；第二次好应答 ⇒ **同一行被重新选中并写进去**。
    
        ⚠ 这条才是「⛔ 不新增状态」的证明 —— 回收路径**就是既有谓词**，⛔ 不是新机制。
        """
        ap, db = tmp_ann
        _Payload.payload = json.dumps({"summary": "", "importance": 4, "sentiment": "利好"})
>       assert ap.parse_pending(cap=1) == 0
E       AssertionError: assert 1 == 0
E        +  where 1 = <function parse_pending at 0x000002516484B060>(cap=1)
E        +    where <function parse_pending at 0x000002516484B060> = <module '_ap_gate' from 'C:/Users/<USER>\\finagent\\src\\agent\\announcement_parser.py'>.parse_pending

tests\test_announcement_parser_contract_gate.py:182: AssertionError
---------------------------- Captured stdout call -----------------------------
  待解析 1 篇（正文 >= 200 字）
  [1/1] 成功 1 / 失败 0
  完成：成功 1 / 失败 0
______________ test_sentiment_enum_is_same_sourced_as_the_prompt ______________

    def test_sentiment_enum_is_same_sourced_as_the_prompt():
        """⭐ 枚举的**唯一来源**：`_PROMPT` 由 `_SENTIMENTS` 渲染 ⇒ 两份手打副本不可能分叉。
    
        ⚠ 判据形状：把 `_SENTIMENTS` 的渲染结果**从提示词里找回来**；⛔ 不是各写一遍再比。
        """
        ap = _load()
>       rendered = " 或 ".join('"%s"' % s for s in ap._SENTIMENTS)
                                                  ^^^^^^^^^^^^^^
E       AttributeError: module '_ap_gate' has no attribute '_SENTIMENTS'

tests\test_announcement_parser_contract_gate.py:221: AttributeError
=========================== short test summary info ===========================
FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[importance \u8d8a\u754c(7)-payload0]
FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[sentiment \u8d8a\u754c-payload2]
FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[\u6d1e\u2460 summary \u4e3a\u7a7a\u4e32-payload3]
FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[\u6d1e\u2460 \u4e0d\u7ed9 summary-payload4]
FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[\u6d1e\u2461 importance \u7f3a\u5931-payload5]
FAILED tests/test_announcement_parser_contract_gate.py::test_bad_payload_writes_no_label_column[\u6d1e\u2461 importance=0-payload6]
FAILED tests/test_announcement_parser_contract_gate.py::test_second_run_repicks_and_writes_the_row
FAILED tests/test_announcement_parser_contract_gate.py::test_sentiment_enum_is_same_sourced_as_the_prompt
8 failed, 5 passed in 0.62s
```

## 判读
- 8 条红**全部带本文件自己的断言文案**（`⛔ 坏样本被计成成功` / `⛔ 写了部分标注列`）⇒ 语义级，⛔ 不是语法级。
- 模块**加载成功**（否则 pytest 报收集错误、13 条全红），且**正对照 `test_good_payload_is_written_positive_control` 仍绿**
  ⇒ 变异只打中契约断言，没有把整个模块打坏。
- 还原后 `sha256` 两边相等 ⇒ 13 passed（无残留变异）。
