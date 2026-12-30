# 落地审计 A —— LLM 蒸馏 / 本地小模型（2026-10-05）

> 只读审计。⛔ 未改任何其它文件 · ⛔ 未写数据库 · ⛔ 未打印任何凭据值。
> 口径：**「文档声明的」与「当场实测的」分两列**，每条实测都带命令 + 真实输出片段。
> 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（下称 `PY`）。
> 环境事实（实测）：`git rev-parse HEAD` = `96535e0d`（仓库**是** git 仓，环境自述 "is a git repository: false" 与事实不符）。

审计的域（逐个读，落地状态一概**不抄它们自己的说法**）：
`docs/decision-llm-distillation-20260919.md` · `docs/method-landscape-small-model-20260928.md` ·
`docs/small-model-plan-hardware-20260928.md` · `docs/curriculum-and-verification-layer-20260928.md` ·
`docs/audit-staleness-20260925/deepseek-distill-20260930.md` · `scripts/_ask_deepseek_distill_20260930.py`

---

## 1. 文档声明的「可执行步骤」逐条（声明面）

来源：`docs/decision-llm-distillation-20260919.md` §三/§五 + 末尾「2026-09-30 增量更新」。

| 步 | 声明的可执行步骤 | 声明的判据（做完的标准） |
|---|---|---|
| **L0** | 建 `evals/` 评估集 + 评分器 | ≥30 任务、≥4 类型、确定性判据 ≥50%、一键跑 |
| **L1** | flash vs pro 基线对比 | 每类任务给出 准确率/成本/延迟 三元组（带时刻） |
| **L2** | 分流/路由实验：本地小模型 vs 全 DeepSeek | 三元组对比结论 |
| **L3** | LoRA/SFT 蒸馏 | ⛔ **2026-09-23 已改判「不做」**；重启条件 P3 |
| **L4** | 角色边界：小模型**不参与**决策路径 | 明确写清 |
| **09-30 ①** | 修正 P3（原式 `22+6=28>24` 恒假）⇒ 冻结尺、N≥60、净提升≥6 题 | 形状已改（文档） |
| **09-30 ②** | 建「持久化/非 LLM/可复审」金标；最小实验 = 从 apocdata parsed 分层抽 30 条盲标 | 双标一致率、source_span 等预注册判据 |
| **09-30 ③** | **当前该做「路由分流」**：`format`→本地 3B · `tool_call`→本地+schema 校验，失败**显式回退** flash 并记 `fallback_reason` · `classify`/`extract`→DeepSeek · `pro` 不进路由 | 运行时按调用点显式 `task_type`，**不靠 LLM 分类** |
| **09-30 ④** | DeepSeek 角色 = (d) 回退兜底 + 上限探测器（⛔ 不是老师/裁判） | 当老师要同时满足 5 条 |
| **09-30 ⑤** | 与「已证伪 ML 线」分线写（`distill-mechanical-offload` ≠ `ml-no-alpha`） | 文档 |

外部顾问件（非本仓结论，仅作「声明源」）：`deepseek-distill-20260930.md`（Q1–Q5）、
`deepseek-a129-l2-route-20260928.md`（结论 (1)「格式层下沉现在不该做，排在规则层校验/重试之后」）。

---

## 2. 每步落地状态（**声明 vs 实测**两列）

| 步 | 文档声明 | 实测（命令 + 输出片段） | 判 |
|---|---|---|---|
| **L0** | ✅ 已做 | `ls evals/` → `run.py (26845B) · tasks.jsonl (8000B) · README.md · replays/{known_good,known_bad}.jsonl`；`grep -c '^{' evals/tasks.jsonl` = **32**，`PY` 解析 type 分布 = `{tool_call:10, extract:8, classify:8, format:6}`；`python evals/run.py --replay known_good` → `32 通过 rc=0`；`--replay known_bad` → `通过 22 · 未过 8 · 缺录制 2 · rc=1` | ✅ **已落地** |
| **L0 的 CI 闸** | （决策页只说「一键跑」） | `.githooks/pre-commit` 逐字含该 replay 门：`known_good 退出码=... （**必须 0**）` / `known_bad ... （**必须非 0**）`（`grep -nE "evals/run\.py" .githooks/pre-commit` 命中 5 处） | ✅ 已接线（超出声明） |
| **L1** | ✅ 已做（v6 = flash 94% / pro 97%，成本/延迟三元组） | 落盘产物里**只有** `evals/replays/{known_good,known_bad}.jsonl`（喂靶用），**没有** L1 的 live 结果文件；`llm_calls` 表时间范围 `2026-09-22 22:53 .. 2026-10-02`，**不含 09-21 的 L1 跑批** ⇒ 三元组**只活在文档里**，本轮**未复跑**（`--live` 花钱，见 §7） | 🟡 **文档在，产物不在**（未独立复测） |
| **L2 评测本身** | ✅ 已做（本地 72% vs flash 97%） | 本地模型存在（§3）；`llm_calls` 表 `provider='ollama', model='qwen2.5-3b-instruct'` = **203 行**（09-22 成功 192 / 09-29 失败 11）；ollama `server.log` 有 `2026/09/22 - 23:08` 的 `200 POST /v1/chat/completions` | ✅ **评测量过**（准确率数字本轮未复测，需起 ollama） |
| **L2 的落地形态（路由下沉）** | ⛔ 未做 | 见 §5 | ⛔ **未落地** |
| **L3（训练）** | ⛔ 不做（09-23 改判） | 见 §6：无任何训练产物、无训练库（peft/trl/datasets 均未装） | ✅ **与「不做」一致（无训练发生）** |
| **L4（角色边界）** | ✅ 写清 | 本地模型**不在**任何产品路由上（`route_model` 从不返回 ollama，§5）⇒ 由「路由不存在」事实上排除 | ✅ 事实成立（⚠ 由缺省而非由代码强制） |
| **09-30 ①（P3 修正）** | 已写进文档 | 决策页 `:226-236` 与 `d96845bf`/`a7f6c45f`（2026-09-30 02:02 / 02:08）两笔提交逐字含修正形状；⛔ **未见**落成脚本/登记簿（"冻结尺"未做，见下） | 🟡 **文档级**（未机制化） |
| **09-30 ②（金标）** | ⛔ 未执行（文档自称「未执行」） | `find . -iname "*gold*"` 只命中 `scripts/golden_test_generated.py`（09-19，**同名但无关**，是更早的生成测试）；无 30 条盲标集、无 source_span 清单、无 manifest | ⛔ **未落地** |
| **09-30 ③（路由分流）** | 当前该做 | 见 §5 | ⛔ **未落地** |
| **09-30 ④（DeepSeek 角色）** | 判为「回退兜底」 | 无对应代码（`fallback_reason` 零命中，§5） | ⛔ **未落地** |

**附属：课表/规则层闸（`curriculum-and-verification-layer-20260928.md`）**
- `scripts/curriculum_gate.py` 存在（12397B，Sep 28 19:25），且**在每日跑**：`logs/curriculum_gate_decisions.jsonl` 14 行，末笔 `{"ts": "2026-10-05 08:01:03", "verdict": "overdue", "overdue": 6, ...}` ⇒ ✅ 已接线到 08:00。
- ⚠ **但它的「恢复预算」半截从没被喂**：每笔理由逐字 `恢复预算不可用：日志不存在（curriculum_log.jsonl）`，而 `ls logs/curriculum_log.jsonl` → **No such file**。⇒ 该闸**只跑了「到期门」，没跑「预算门」**（5 档判据里 `budget_available` 恒 False）。
- **规则层「校验/重试/回退」**（09-28 顾问判为 P0）：`src/agent/announcement_parser.py` 的解析循环**无 retry、无 fallback、无 schema 校验**——异常只 `fail += 1` 后 `continue`（`:245-268`）；全仓 `grep -rn fallback_reason` = **0 命中**。⇒ ⛔ **未落地**。
  - ⚠⚠ **2026-10-05 订正（准则 02 复算 · 一手读原件 · ⛔ 本行原文保留，它记的是【当时的写法】）**：
    ⭐ **上半句的归因错** —— 「09-28 顾问判为 P0」那一句**指的不是本模块**。回原件
    `docs/audit-staleness-20260925/deepseek-synthesis-curriculum-20260928.md` **逐字**读：
    「先做：**最小规则层 + 到期门**，并挂上 4 周课表。判据：一个每日脚本/定时任务，输出：
    今日课表格、到期检查、降级项、**校验器**、**重试状态**、未处置报告数、触发数、**分母**」——
    ⭐ 它指的是**课表层**（`checklist`+`gate`+`log`，含 `FP_eff`/`分母`/`ratchet`），
    ⛔ **不是** `announcement_parser`；且**换通路复核**：在 09-28 那三份研究 + 该 synthesis 里
    `grep -rn "announcement\|公告"` = **0 命中**。⇒ ⭐ **那条 P0 早已落地**（本页上一行自己就写着
    `curriculum_gate.py` 每日 08:00 在跑，末笔 `2026-10-05 08:01:03`）✓
    ⭐ 这是 [[work-style-attribution-needs-the-owner-file]] 的形状：**下半句（实测）为真、
      上半句（归因）挂错主体** ⇒ 内容为真、常规检查全过。
  - ⚠⚠ **下半句「无 retry」也不准确（同一次复算发现）**：`LLMClient._completion` **已有**
    传输层 retry（`_DEFAULT_RETRIES` + 指数退避，覆盖 timeout / conn-error / 429 / 5xx）。
    ⭐ 真正缺的是**另一类**：**HTTP 200 但内容不可用**（空正文 / JSON 截断）—— `_completion`
    自己的注释逐字记着这类「**不会走到 `raise`**」⇒ 调用方的 `json.loads` 才炸。
  - ⭐ **而这类失败的实测影响 = 自愈的**：`U8` 记「2/37 空响应失败」，而选行谓词是
    `summary IS NULL` ⇒ 失败行**下一轮自动重回待跑集**。**2026-10-05 实测**：
    `content` 非空 = **198/3109**，其中 `LENGTH(content)>=200` 的 eligible **198 行全部已解析
    （未解析 = 0）** ⇒ ⛔ **当前零积压、零可见损伤**。
    ⚠ 且 `summary=''`（假成功出口）= **0 行** ⇒ 那条洞**从未触发**（[[work-style-guard-wrong-missing-value]] 的「被默认值挡着」形）。
    ⇒ ⭐ 本条**降级**：从「P0、未落地」改为「**小、有自愈、今日零实测损伤**」。
    ⛔ 「F1-β 是 09-28 顾问判的 P0」这句话**在 `LLM-AGENT-LANDING-VERDICT-20261005.md` §3-F1 里被下游引用**，
    已同步订正（见该件）。

---

## 3. ⭐ 本机到底有没有本地模型？（路径 + 字节 + mtime）

**有。** 一个 3B 级 GGUF（两份同内容副本）+ 一个嵌入模型（非蒸馏产物）。

| 路径 | 字节 | mtime | 说明 |
|---|---|---|---|
| `/d/ollama_dist/models/qwen2.5-3b-instruct-q4_k_m.gguf` | **2,104,932,768** | 2026-09-22 01:56 | 权重本体（源文件） |
| `~/.ollama/models/blobs/sha256-626b4a66…15c62d` | **2,104,932,768** | 2026-09-22 01:57 | ollama 建库时的同内容副本 |
| `~/.ollama/models/manifests/registry.ollama.ai/library/qwen2.5-3b-instruct/latest` | manifest（115B cfg + 17B params） | — | 指向上面那个 blob |
| `~/.cache/huggingface/hub/models--sentence-transformers--paraphrase-multilingual-MiniLM-L12-v2/…/model.safetensors` | **470,641,600** | 2026-08-21 23:02 | ⚠ **嵌入模型**（记忆/向量用），⛔ **不是蒸馏学生** |
| `~/.cache/huggingface/hub/models--NeoQuasar--Kronos-{small,Tokenizer-base}/` | 只有 `refs/` | — | **空壳**（无权重） |

命令与输出：
```
$ ls -la /d/ollama_dist/models/*.gguf
-rw-r--r-- 1 <USER> 197609 2104932768 Sep 22 01:56 qwen2.5-3b-instruct-q4_k_m.gguf
$ cat ~/.ollama/models/manifests/.../qwen2.5-3b-instruct/latest
{"layers":[{"mediaType":"...image.model","digest":"sha256:626b4a66...",
  "size":2104932768,"from":"qwen2.5-3b-instruct-q4_k_m.gguf"}, ...]}
```

**全盘权重普查**（仓库 + <EXCLUDED_DATA_ROOT> + D:/ollama_dist + ~/.cache/huggingface）：
- 仓内 `find . -name "*.gguf/*.safetensors/*.pt/*.pth"` → **仅 1 个** `./data/models/ml_model_v4.pt`（= 已证伪的 ML alpha 线，非蒸馏）。
- `<EXCLUDED_DATA_ROOT>/models/` 全是 `ml_model_{v4,real,minute}.pt`（1410 KB / 283 KB / 242 KB，mtime 08-09 / 09-01 / 10-03）—— **alpha 线产物**。
- **⛔ 无任何「FinAgent 专用/蒸馏学生」权重**（`find … -iname "*distill*"` 无模型目录）。

**有没有「加载/推理」证据？**
- ✅ 历史：ollama `server.log` 末段有 `2026/09/22 - 23:08:5x | 200 | POST "/v1/chat/completions"`（连续 200）；`server.log.err` 持续到 `2026-09-28`。
- ⛔ **当前没在跑**（**两条独立通路**）：
  1. `netstat -ano | grep 11434` → **无监听**；`curl localhost:11434/api/tags` → **空响应**。
  2. `tasklist | grep -ci ollama` → **0**；`ollama.exe --version` → `Warning: could not connect to a running Ollama instance`。
- 代码里的加载点：`src/agent/llm_client.py:67-77` 注册了 `ollama` provider（`api_base=http://localhost:11434/v1`, `model=qwen2.5-3b-instruct`）；调用方 = `LLMClient(provider="ollama")` —— ⚠ **全仓对它的唯一显式构造在 `evals/run.py` 的 `--providers`**（见 §4）。

---

## 4. 有没有**真的调用过**本地模型的证据？（分母）

**有。** 落地账 = `<EXCLUDED_DATA_ROOT>/database/market_data.db` 的 `llm_calls` 表。

```
TOTAL llm_calls: 517
--- by provider, model ---
  'ollama'   'qwen2.5-3b-instruct'  n=203   2026-09-22 23:07:23 .. 2026-09-29 16:44:02
  'deepseek' 'deepseek-flash'       n=174   2026-09-28 09:25:06 .. 2026-10-02 20:01:33
  'deepseek' 'deepseek-v4-flash'    n=140   2026-09-22 22:53:33 .. 2026-09-25 20:00:49
```

**分母口径**：总调用 **517**；其中**本地模型 = 203（39.3%）**；云端 = 314。时间范围 `2026-09-22 .. 2026-10-02`。

本地那 203 行的形状：
```
--- ollama rows: task x account ---
   ('(null)', '(null)', 203)          # ⚠ task/account 全空
--- by DATE ---
   ('2026-09-22', 192)   ('2026-09-29', 11)
--- ok/empty/finish_reason ---
   (0, None, None, 11)        # 09-29：11 条全失败
   (1, 0, 'stop', 192)        # 09-22：192 条全成功
```
- **192 条（09-22）** = L2 评测跑批（32 题 × 多轮；`task=null` ⇒ **不是产品流水线**，是 `evals/run.py --providers ollama`）。
- **11 条（09-29 16:41–16:44）全失败**，`error_type=ConnectionError`，逐字 `HTTPConnectionPool(host='localhost', port=11434): Max retries exceeded ... /v1/chat/completions` ⇒ 那天服务没起（与 `W72` 逐字「ollama 端口探测=000·进程=0 个」一致）。

**⇒ 双通路确认**：① 账本表 `llm_calls` 有 203 行 + ② ollama `server.log` 有对应 200 —— 本地模型**真的被调用过**，且**只出现在离线评测**，**产品运行期 0 次**（`task=null`）。

---

## 5. 09-30 说「当前该做的：路由分流」—— **落地了吗？**

**⛔ 没有。落地形态至今未写。**

**通路 1（代码）**：运行时路由表 `src/agent/llm_router.py:37-66` 的 `TASK_TIERS`，
所有条目的 `provider` ∈ **{deepseek, qwen, rule}** —— ⛔ **没有任何一条是 `ollama`**；
`route_model()`（`:71`）只会返回这三者之一。逐字：
```
# TASK_TIERS 的 provider 值集合 = {'deepseek','qwen','rule'}
from src.agent.llm_router import TASK_TIERS  # 无 'ollama'
```
- `grep -rn 'provider="ollama"'`（显式构造本地 provider）→ **0 命中**（除 `_ask_deepseek*` 咨询脚本）。
- `grep -rn fallback_reason`（09-30 ③ 要求的显式回退字段）→ **0 命中**。
- `grep -rniE "route_local|LOCAL_ROUTE|local_route|LOCAL_MODEL"` → **0 命中**。
- 09-30 ③ 要求的「`format`→本地 / `tool_call`→本地+schema」**无对应分支**；当前 `format`/`tool_call` 根本不在 `route_model` 的 task 名里（它是 tier 表，不是 L2 分流表）。
- ⇒ 产品侧**仍全程 DeepSeek**：`llm_calls` 里 `task='announcement_parser'` 的 **275** 行全是 `deepseek`。

**通路 2（账本自己的记录，独立于我的代码搜索）**：`docs/backlog-master-20260917.md:302`（`A129`）逐字
「**本地小模型（`qwen2.5-3b-instruct`）的【分流路由】至今没写**」，并自记其一手复核：
「在 `src/` 里搜…⇒ `src/` 里只有注释与【别的 L2】…⇒ **路由代码确实不在**」。
`decision-llm-distillation-20260919.md:214-215` 逐字：「⚠ **未做**：没有为 L2 加任何路由代码…
**产品侧的分流路由（L2 的落地形态）还没写**」。

⇒ 两条通路**独立同结论**：**路由分流未落地**。

**⚠ 附带一条冲突（供裁决参考）**：09-28 顾问件结论 (1) 逐字「**格式层下沉现在不该做，排在规则层校验/重试之后**」
（排序判据 P0/P1/P2：规则层满足 P0+P1，格式下沉只满足 P2）；而 09-30 顾问件 Q2 又判「做路由分流」。
两件**方向不同**，且**都不含落地代码**。本轮只报冲突，不选边。

---

## 6. 「从 DeepSeek 蒸馏」：**训练真的发生过吗？**（分母）

**⛔ 没有。零训练产物。**

| 检查 | 命令 | 结果 |
|---|---|---|
| 训练数据集 | `find . -iname "*.jsonl"`（排除日志/审计） | 全是日志/审计/登记簿，**无指令微调数据集**；`<EXCLUDED_DATA_ROOT>` 无 distill 数据目录 |
| 训练脚本产物 | `find … -iname "*train*/*sft*/*lora*/*qlora*"` | 命中全是 **alpha 线**（`scripts/train_all.py`、`retrain_*.py`、`src/ml/trainer.py`）与 skill 文档，**非蒸馏** |
| 输出权重/adapter | `find … -name "adapter_config.json\|trainer_state.json\|optimizer.pt"` | 唯一命中 = HF 缓存里 **0 字节的 `.no_exist/…/adapter_config.json`**（占位，非真 adapter） |
| 训练日志 | 见 `logs/tmp/_distill_update.py` `_distill_update.py` 用途 = **改文档**（增量更新裁决页），⛔ 不是训练脚本 | 无训练日志 |
| 工具链 | `PY -c "import …; print({m: bool(find_spec(m)) for m in ['peft','trl','transformers','datasets','torch']})"` | `{'peft': False, 'trl': False, 'transformers': True, 'datasets': False, 'torch': True}` ⇒ **LoRA/QLoRA/SFT 的工具链（peft/trl/datasets）根本没装** |

**⇒ 分母**：训练产物 = **0/0**（没有学生模型、没有数据、没有输出、没有日志）。
L3 于 2026-09-23 被**明确改判「不做」**（总账 `:556-600` 的 C4：格式层上界 ≈ 2 题、语义层不可蒸馏），
`_msg_training_verdict.txt` 记 DeepSeek 裁定「当前证据下：不训」，并把「**永久关闭该训练议题**」的门槛挂在
API 年成本 A（自测 A ≈ 90 元/年，远低于 1 万门槛）⇒ **结论与实测一致：没有训练，也不打算训**。
`W72` 亦记：蒸馏的几条预测「**三条卡在 ollama 不在跑**」，至今未复测。

**C2「老师退化」这条腿的依据（顺带实测）**：顾问称「`importance=5` 从未出现 / 中性 86.5%」的旧依据已修复。
本轮直查 `apocdata_announcements`（`rows=3109, parsed=198`）：
```
importance: {1: 22, 2: 49, 3: 69, 4: 32, 5: 26}
sentiment : {'中性': 117, '利好': 42, '利空': 39}
```
⇒ 标签**已不是常数函数**（`importance=5` 有 26 行、三分类都有）✅ —— **与「该腿依据已修复」一致**
（⚠ 但样本 198 篇、中性仍过半 ⇒ ⛔ 不能反推「语义层可蒸馏」，与文档口径一致）。

---

## 7. ⚠ 未核 / 查不到（⛔ 不写成「不存在」）

| # | 未能判定的项 | 挡住它的是什么 |
|---|---|---|
| 1 | **L1 三元组（94%/97%、成本、延迟）的真实性** | 无落盘结果文件；复跑要 `--live`（**花钱**）且 L1 用的 09-21 调用不在 `llm_calls`（表从 09-22 起）⇒ **只能转述文档，未独立复现** |
| 2 | **L2 的 72% 精确值** | 复跑需 `--live --providers ollama`；而 **ollama 当前没起**（两条通路确认）。`W72` 记当年 `--live` 跑 180s **超时 rc=124** |
| 3 | **`--live` 的默认是否真花钱、花多少** | `evals/run.py --help` 逐字「真调模型（**花钱**，默认跑 flash vs pro）」—— 我**未执行**（预算/授权面未明确） |
| 4 | **ollama 服务为何不常驻**（有无自启动/计划任务） | 未查 Windows 计划任务与 ollama 的 autostart 配置；只确认「现在没跑」 |
| 5 | **「冻结 evals 版本 / 题集哈希 manifest」是否落地** | 09-30 ③ 要求「冻结」；未找到 hash manifest 文件。**查不到 ≠ 不存在**（可能在别处命名） |
| 6 | **`format`/`tool_call` 是否被别的机制分流**（非 `route_model`） | 已 grep `route_local/LOCAL_ROUTE/ollama 构造` 均 0；但**命名未知**的旁路无法排除 |
| 7 | **`scripts/curriculum_gate.py` 是否被我运行过** | 它会 **append** `logs/curriculum_gate_decisions.jsonl`（写文件）⇒ 按铁律 **我未运行**；仅核了它的既有 14 条输出与缺 `curriculum_log.jsonl` 这一事实 |

**工具/通路状态**（诚实披露）：本轮**未触发**已知的 wigolo 搜索池降级问题（无联网检索需求）；
所有结论均来自本机文件系统 / SQLite / git / 进程探针**实测**，无一条转述旧文档结论。

---

## 8. 一页纸结论

1. **本地模型：有且真的跑过** —— `qwen2.5-3b-instruct` GGUF 2.10 GB（`D:/ollama_dist/models/` + ollama blob，09-22），
   落地账 `llm_calls` 记 **203/517** 次本地调用（192 成功 09-22 离线评测 · 11 失败 09-29 服务未起）。
   ⚠⚠ **2026-10-05 21:0x 订正**：上半句是同日的**事实**（⛔ 别改），但「**当前 ollama 没在跑**」是一句**时点量写成了状态量**
   —— ⭐ 我 2026-10-05 21:0x **已把它起起来**并在其上跑完离线评测（见 §9）。⇒ 该半句**当场就变假了**；
   判据 = **别读它，去 `/api/tags` 问**（[[work-style-point-in-time-vs-state]]）。
2. **L0 ✅ 落地**（32 题/4 类 + 已接进 pre-commit 双向 replay 门）；**L1 🟡 文档在、产物不在**；**L2 评测 ✅ 但落地形态（路由）⛔ 未写**。
3. **⭐ 09-30 判「当前该做路由分流」—— ⛔ 一条都没落地**：`TASK_TIERS` 无 `ollama`、`fallback_reason` 零命中、无 `format/tool_call` 分流分支。两条独立通路（我的代码搜索 + 账本 `A129`）同结论。
4. **L3 蒸馏：零训练产物**。无数据集/无输出权重/无 adapter/无训练日志，`peft/trl/datasets` 未安装 ⇒ 与「不做」一致。
5. **附属**：`curriculum_gate.py` 每日在跑，但**「恢复预算」半截从未被喂**（`curriculum_log.jsonl` 不存在）⇒ 只跑了到期门；
   规则层「校验/重试/回退」⚠ **归因订正（见 §5 的订正块）**：那条 P0 指**课表/规则层闸**，⛔ **不是本模块**；
   ⭐ **2026-10-05 起本模块有了一处【局部】实现** —— 输出契约校验（违反 ⇒ ⛔ 一个标注列都不写 ⇒ 靠**既有** NULL 谓词重跑），
   `tests/test_announcement_parser_contract_gate.py` + 喂靶落盘 `docs/audit-20261005/feedgate-announcement-parser-20261005.md`；
   而 09-28 顾问命名的那个**前置件**（schema validator / tool allowlist / 失败重试 / 云回退）**仍未实现** ⇒ ⛔ 本条**不因该局部实现而关闭**。
6. **未核 7 项**见 §7，均写明阻挡条件，⛔ 无一项被写成「不存在」。

---

## 9. ⭐ 2026-10-05 21:0x：把 ollama **真的起起来**，并在其上重跑 L0 离线评测（W2 D8 第一步）

⚠ 本节**全部数字都是 2026-10-05 21:08 当场跑出来的**（⛔ 不是转述 §1–§8 的旧数）；
原始输出（含逐题 OK/XX）：`docs/audit-20261005/ollama-l0-offline-eval-20261005.md`。

### 9.1 服务起来了（判据 = 问它自己，⛔ 不是看文件在不在）

| 项 | 实测 |
|---|---|
| 二进制 | `/d/ollama_dist/ollama/ollama.exe`（v0.34.2, 26 MB） |
| 监听 | `OLLAMA_HOST=127.0.0.1:11434`，`OLLAMA_MODELS=C:/Users/<USER>\.ollama\models` |
| 模型 | `/api/tags` 返回 `qwen2.5-3b-instruct:latest`（2,104,932,900 B, Q4_K_M, ctx 32768） |
| 算力 | `NVIDIA GeForce RTX 4060 Laptop GPU`（8.0 GiB / 可用 6.9 GiB），CUDA 跑 |
| ⚠ 已知无害告警 | 日志里的「AMD driver is too old」—— 与 CUDA 路径无关 |

### 9.2 评测结果（同一 runner、同一份 prompt、`temperature=0`）

命令 = `evals/run.py --live --providers ollama`（经一次性运行器 `logs/tmp/_eval_ollama_local.py`）。

```
 类型             任务            ollama
 tool_call      10           7/10 通过
 extract         8            7/8 通过
 classify        8            5/8 通过
 format          6            5/6 通过
 合计             32       24/32 (75%)
ollama    75%   12s   0.36 s/次   输入 7789 tok   输出 763 tok   成本 0.0000 CNY
```

⭐ 与历史 L2 数（**72%**，同一 runner，见 `docs/decision-llm-distillation-20260919.md`）**同档**；
⚠ **n=32 且同题会翻转**（逐题表里 `tc-08` 是**模型自己把 JSON 写坏了**：`{"keyword*:` —— 引号未闭合）
⇒ **±1 题 ≈ ±3pp 是噪声**，只能读「可不可区分」，⛔ 不能排座次。

### 9.3 ⛔ 零生产写（**实测**，不是声明）

| 时刻 | 生产库 `llm_calls` 行数 |
|---|---|
| 跑之前 | **517** |
| 跑之后 | **517** |

⇒ 因为 `src/agent/llm_client.py` 的 `_CALLS_DB` 是**模块常量、无可配置开关**，而它每次调用
**无条件** `INSERT INTO llm_calls` ⇒ 直接 `--live` 就是一次生产库写。
本运行器在**进程内**把它改道到 `logs/tmp/_eval_ollama_calls.db`（⛔ 不改任何生产代码）。

### 9.4 ⚠ `stop_when` 里「冻结集 ≥1000 条真实历史请求」**按字面不可得** —— 必须分解

判据原文（`docs/audit-20261005/LLM-AGENT-LANDING-VERDICT-20261005.md` §4，W2 D8–D10）：
「冻结集 ≥1000 条真实历史请求跑完，报 **schema 合法率 / 字段准确率 / p95**」。

⭐ 逐项问「谁已经产生过它」（2026-10-05 21:0x 当场量，⛔ 不是回忆）：

| 要的量 | 历史能算吗 | 一手证据 |
|---|---|---|
| **≥1000 条真实历史请求** | ⛔ **不可得** | `llm_calls` 列 = `id/ts/provider/model/ok/error_type/error_msg/prompt_chars/response_chars/finish_reason/empty_content/usage_json/task/account` ⇒ **只有字符数，⛔ 没有 body**；`llm_call_log`（21 行）存的是**决策**（thinking/reasoning/recommendations/executed）⇒ **也没有 body**；`evals/replays/` 只有 **2** 个手造文件；`evals/tasks.jsonl` **40** 行 |
| **schema 合法率** | ⛔ 历史不可算（要 body） | ✅ 只在**手造冻结集**上算 ⇒ 本例 24/32 |
| **字段准确率** | ⛔ 历史不可算（**无 ground truth**） | ✅ 只有那 32 题有真值 |
| **p95 延迟** | ⛔ 历史不可算 | ⚠ `llm_calls` **没有 duration/latency 列**（`ts` 是时点不是耗时）⇒ 只能**现跑**量；本次只打了均值 0.36 s/次，⛔ **未逐题记时** ⇒ p95 **本次也没量到** |
| ⭐ **可算的替代量** | ✅ | `empty_content=1 OR finish_reason='length'` ⇒ 历史 517 行里 **10** 条（=1.9%）；配合 `ok` 分布 506 成功 / 11 失败、`provider` 分布 deepseek 314 / ollama 203 |

⇒ ⭐ **建议改写的 `stop_when`**：把「1000 条真实历史请求」换成**能跑出数的**两条 ——
① 在 32 题冻结集上 `--providers ollama` 全绿过一遍（**本次已满足，24/32**）；
② 在**历史 `llm_calls`** 上报 `ok 率` + `不可用响应率` + 逐 `provider` 分布（**可复跑，无 body 也成立**）；
⭐ 而「schema 合法率 / 字段准确率 / p95」三项**必须挂在手造冻结集上**（要扩充就扩题集，⛔ 不是去挖历史）。
⚠ 本行**只提议**，改 `stop_when` 属于改课表文档 ⇒ 归人裁（见 `docs/anchor/MECH-FROZEN.md` 的面）。
