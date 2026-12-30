# MC-4 · (乙) 过程轨迹 在【冻结裸 JSON 契约】下的可行形状（2026-10-13 实测·可复跑）

> 缘起（指令②：复核被否决的负结果，找「本该能行却被判死」的维度）。
> round-64 以**两条腿**否决 (乙)：①「与冻结裸 JSON 契约冲突」②「提示面脚手架败法相同」。
> ⭐ **腿① 可 GPU-free 实测** ⇒ 本条只测腿①（腿② 见 §3·仍是推断）。

## 0. 结论（先写）

⭐ **(乙) 的腿①【契约冲突】被证伪 —— 对正确的实现形状**：
把过程轨迹放进 **顶层 JSON 字段**（如 `reason`），四个类型的**冻结 scorer 全过**；
冻结 SYSTEM 亦**逐字合规**（它仍只输出「一个 JSON 对象」，⛔ 无 JSON 前后的裸文）。
⇒ **存在一个【契约安全】的 (乙) 形状** ⇒ round-64 的腿① **不成立**（至少：不构成对 (乙) 的否决）。

## 1. 一手测量（准则10 自证：喂已知好 + 已知坏）

`logs/tmp/_mc4/_yi_trace_contract_probe.py`（只读 `evals/run.py` 的 `parse_json_reply` + `SCORERS`，⛔ 不改它）。
契约取自 artifact 自身（准则19），⛔ 非我的概括。

| # | 样本形状 | 类型 | 预期 | 实测 |
|---|---|---|---|---|
| A1 | 冻结形（无 reason） | tool_call | PASS | ✅ 工具与参数都对 |
| A2 | **+reason 顶层字段** | tool_call | PASS | ✅ 工具与参数都对 |
| B  | **+reason 顶层字段** | classify  | PASS | ✅ 标签对 |
| C  | **+reason 顶层字段** | format    | PASS | ✅ 结构合规 |
| D  | **+reason 顶层字段** | extract   | PASS | ✅ 字段全对 |
| E  | reason **塞进 extract.fields** | extract | ❌FAIL | ❌ 多了不该有的字段 `['reason']`（default-deny） |
| F  | 裸文轨迹(**无花括号**)+JSON | tool_call | PASS | ✅ 侥幸过（解析器容错） |
| G  | 裸文轨迹(**含花括号**)+JSON | tool_call | ❌FAIL | ❌ `parse_json_reply → None`（首 `{` 落进轨迹） |

**8/8 与预期一致 ⇒ 自证成立。**

## 2. 机制（读 artifact 自身，准则19）

- `parse_json_reply`（`evals/run.py:278`）= 剥 ```` ``` ```` 围栏 → 若不以 `{` 起则取 **首 `{` … 末 `}`** → `json.loads`。
- `_score_tool_call` 只读 `tool`/`args`；`_score_classify` 只读 `label`；`_score_format` 只遍历 schema 键
  ⇒ **顶层多余键被忽略**。
- ⚠ 唯二例外：`_score_extract` 对 **`fields` 子字典** default-deny 多余字段（⇒ 轨迹⛔ 别放进 `fields`）；
  `parse_json_reply` 的「首 `{`」⇒ 轨迹里⛔ 别出现花括号。
- ⇒ **契约安全形状 = 轨迹作顶层 JSON 字段**（⛔ 非「JSON 前后的裸文」）。

## 3. 对 round-68 Q7 的含义（喂给顾问）

- ⭐ round-64 腿①【契约冲突】**证伪**（本条实测）⇒ Q7 应据此重裁。
- ⚠ **腿②【提示面脚手架败法相同】仍是【推断，未测】**（准则08）：它针对的是**推理期 prompt 脚手架**，
  与 (乙) 的**权重级训练轨迹**是**不同干预类** ⇒ ⛔ 腿② 不能自动迁移否决 (乙)。⛔ 但本页**不据此断言腿②假**
  —— 要证它得单独设计一个输入（未做）。
- ⚠ **残余风险（未测·须标）**：`mc4_probe_eval.py:MAX_NEW=256` 贪心解码 ⇒ 若 `reason` 过长，
  JSON 会被**截断** ⇒ parse 失败 ⇒ 该类**归零**。**本页无 GPU，无法实测 token 预算** ⇒ 记为【未核】，
  交 Q7/下一轮裁：是否需对 (乙) 设【轨迹长度上限】或改用更省的字段名。

## 4. ⛔ 本页不做

- ⛔ 不据此重开 (乙)（须走 round-68 Q7）· ⛔ 不改冻结件（`evals/run.py` 一字未动）·
  ⛔ 不动评分逻辑 · ⛔ 不把「契约安全」说成「(乙) 一定有效」。
