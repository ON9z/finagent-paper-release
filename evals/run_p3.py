# -*- coding: utf-8 -*-
"""MC-4 · 门⑤ —— P3 冻结语义集（N=60）的跑批 **harness**。

## 这个文件是什么 / 为什么另立
`evals/run.py` 已经在给 **203 那把尺**服务（`load_tasks` / `build_prompt` / `SCORERS`，线上在用）。
⇒ 本 harness **另立**，⛔ 不改 `run.py` 一个字节（顾问第十九轮 Q5 逐字：
「落点对：另立 `evals/run_p3.py`，不要原地改 `evals/run.py`。203 那把尺已经在用，别动。」）。

## 它产出什么
`p3_fewshot_v1.json` 的 `prompt` 块里有三个槽 `system_sha256 / template_sha256 / schema_sha256`，
⚠ **全仓没有它们的定义**（我读了 `docs/audit-20261008/p3-fewshot-freeze-optimal-20261008.md` 全文，
只写 `<冻结前填>`）。⇒ 我**拒绝自己发明**并冻进协议件（顾问 Q1 逐字：「你拒绝自己发明是对的；
选 (ii) **先建 harness 再填**」）。
⭐ 本文件就是那个 harness：它**从冻结工件当场算**这几个哈希，⛔ 不许手填。

### 四个哈希的定义（顾问 Q1 逐字裁，**写进本文件** ⇒ 不再只是口头）
统一 canonical：**UTF-8、LF、JSON 键排序、无尾随空白**。

| 键 | 作用在什么上 |
|---|---|
| `system_sha256`  | `sha256(canonical_bytes(system_message))` —— **system 消息最终文本** |
| `template_sha256`| `sha256(canonical_json({builder, shot_renderer, shot_order_rule, wrapper_bytes}))` —— ⛔ **不是** hash 整个 `run.py`，而是 hash「**prompt 拼装规格**」 |
| `schema_sha256`  | `sha256(canonical_json({extract: CONTRACTS["extract"], classify: CONTRACTS["classify"]}))` —— ⛔ 不是全 `CONTRACTS`（否则无关的 203 schema 改动会污染 P3） |
| `final_prompt_sha256` | `sha256(实际发给模型的 messages 数组逐字字节)`，**按 task × arm** 记 |

⚠ `same_prompt_required` 由 **`final_prompt_sha256`** 判，⛔ 不是由前三个判（顾问逐字：
「system/template/schema 都相同，仍可能因 shots 顺序、任务替换、换行、角色顺序不同而组装出不同 prompt」）。

## ⭐⭐ 为什么这里直连 ollama，⛔ 不走 `LLMClient`
三条**硬**理由，每条都对应协议件里一条**会变红**的条件：
1. **冻结的解码参数进不去**：协议件 `decode` 冻了 `num_ctx=8192 · seed=0 · top_p=1 · top_k=1 ·
   num_predict=512`。`LLMClient.chat()` 只透传 `temperature` 与 `max_tokens`
   （`llm_client.py:756-761` 的 payload 只有这两样）⇒ 走它 = **协议里冻的 options 一个都没生效**，
   而跑起来**看起来完全正常**。
2. **红条件取不到证据**：协议件 `red_conditions` 第 1 条要 `done_reason=='length'`、
   `num_ctx_overflow_evidence.detector` 要 `prompt_eval_count`。`LLMClient.chat()` 只返回
   `choices[0].message.content` 一个字符串 ⇒ **这两条判据在它上面不可执行**。
3. **不额外写生产库**：`LLMClient` 每次调用都会 `_record_llm_call()` 往 `llm_calls` 表落一行
   （`llm_client.py:297`）。本 harness 是**离线评测**，⛔ 不该在评测里往生产库添行。

⚠ **代价（如实写）**：本 harness 的 203 基线与 `evals/run.py` 的 L2 基线**不同器**
（前者直连 ollama、后者走 `LLMClient`）⇒ ⛔ **两个数不可直接比**。本门只做 **P3 上的臂间比较**，与 203 无关。

## ⛔ 冻结前绝不让模型见 P3（顾问 Q3）
`cmd_run` **硬拒绝**：任一侧 `is_frozen != true` ⇒ `SystemExit(2)`，⛔ 不跑、⛔ 不看分数、⛔ 不改集。
`cmd_check` 里还有一条**反向**断言：未冻结时 `logs/tmp/` 下**不得存在**本 harness 的跑批产物。

## 用法
    python -X utf8 evals/run_p3.py hashes            # 只算+打印四个哈希（模型-free）
    python -X utf8 evals/run_p3.py hashes --write    # 兼把三哈希/shot_ids/harness 写进协议件（⛔ 不动 is_frozen）
    python -X utf8 evals/run_p3.py check             # 模型-free 的红判据（Q6 里现在可跑的那些）
    python -X utf8 evals/run_p3.py run --arm T_q4 --model <tag> [--dry]   # 需 is_frozen=true
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import inspect
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from run import (CONTRACTS, MAX_TOKENS, SCORERS, SYSTEM,  # noqa: E402
                 _norm, build_prompt, load_tasks, parse_json_reply)

P3_DIR = HERE / "frozen" / "p3_semantic_v1"
P3_TASKS = P3_DIR / "tasks.jsonl"
P3_NEGS = P3_DIR / "negatives.jsonl"
P3_MANIFEST = P3_DIR / "MANIFEST.json"
SHOT_BANK = HERE / "frozen" / "mc4_shot_bank_v1.json"
PROTOCOL = HERE / "frozen" / "p3_fewshot_v1.json"
V1_TASKS = HERE / "frozen" / "tool_contract_v1" / "tasks.jsonl"
OUT_DIR = ROOT / "logs" / "tmp" / "_mc4" / "p3_run"
STAMP = ROOT / "logs" / "tmp" / "_mc4" / "p3_freeze_stamp.json"

OLLAMA = os.environ.get("P3_OLLAMA_URL", "http://localhost:11434/api/chat")
OLLAMA_BASE = OLLAMA.rsplit("/api/", 1)[0]

# ⭐ 臂表 —— **预注册**。现在四臂的 shot 策略**全同**（顾问 Q5：base 不吃 shots 时门⑤不成立）。
#   ⛔ 将来任何臂若需不同 shot 策略，必须**改这张表**（= 改一个进哈希的冻结量），⛔ 不许在函数里 if。
SHOT_POLICY = "same_shots_for_all_arms"
ARMS = ("B_q4", "T_q4", "B_f16", "T_f16")
# 协议件 `decode` 键 → ollama `options` 键（⚠ 唯一一份映射：`options_from_protocol` 与
#   `verify_options_shape_exact` 都读它，⛔ 不各写一份 —— 准则 32）
OPT_KEYS = {"temperature": "temperature", "top_p": "top_p", "top_k": "top_k",
            "seed": "seed", "num_predict": "num_predict", "num_ctx": "num_ctx"}
# ⚠ /api/chat 的服务端会再套自己的 chat template ⇒ `final_prompt_sha256` = **发出去的 messages 数组**，
#   ⛔ 不是渲染后的串。同一服务端对所有臂一视同仁 ⇒ 不偏臂间，但必须写明（顾问 H5#4）。
PROMPT_HASH_SEMANTICS = ("sha256(canonical_json(messages 数组)) —— 即**发给 /api/chat 的请求体**，"
                         "⛔ 不是服务端套模板后模型实际看到的串（见 server_template_pinned）")

# ── 冻结的包装格式（**字面量** ⇒ 进 template_sha256，改一个字哈希就变）──────────────
WRAPPER_TMPL = (
    "下面是 {n} 条【示例】，示范输出格式。示例与本题无关。\n"
    "\n"
    "{shots}"
    "—— 以上为示例。\n"
    "\n"
    "【本题】\n"
    "{task}\n"
)
SHOT_TMPL = "【示例 {i}】\n{body}\n⇒ {answer}\n"
SHOT_ORDER_RULE = ("按 frozen_shot_bank 的 shots 数组顺序（= 该文件自称的「冻结的显式顺序」）；"
                   "extract 5 条在前、classify 5 条在后。")

# Q6 #1 要求冻定的解码/模型轴（缺一即红）。
# ⚠ 取值写成**别名表**：顾问 Q6#1 用的是通用名（`model_digest` / `quantization` / `max_tokens`），
#   而 `p3_fewshot_v1.json` 用它自己的本地名（`digest` / `quant` / `max_new_tokens`+`num_predict`）。
#   ⭐ 我**不改那个冻结件**去迁就检查（那方向是反的），而是把「通用名 ⇒ 本地名」的对应**显式写出来**。
#   ⚠ 它仍然可falsify：把本地名删掉，本检查照样红。
REQUIRED_MODEL_KEYS = {"tag": ("tag",), "model_digest": ("digest", "tag_digest"),
                       "quantization": ("quant", "quantization"),
                       "ollama_version": ("ollama_version",)}
REQUIRED_DECODE_KEYS = {"temperature": ("temperature",), "top_p": ("top_p",),
                        "top_k": ("top_k",), "seed": ("seed",),
                        "max_tokens": ("max_new_tokens", "num_predict", "max_tokens"),
                        "stop": ("stop",), "num_ctx": ("num_ctx",),
                        "repeats": ("repeats",), "majority": ("majority_threshold", "aggregate")}


# ═══════════════════════════════════════════════ canonical（顾问 Q1 统一口径）
def canonical_bytes(s: str) -> bytes:
    """UTF-8 · LF · 无尾随空白。⛔ 不做别的（不 strip 行内空白 —— 那会改语义）。"""
    return s.replace("\r\n", "\n").replace("\r", "\n").strip().encode("utf-8")


def canonical_json(o) -> bytes:
    return json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      indent=None).encode("utf-8")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _git_blob_sha1(b: bytes) -> str:
    """git 的**内容寻址** sha1 = sha1("blob <len>\\0" + bytes)。⚠ 由【工作树字节】算，
    ⛔ 不是 HEAD 的 —— `evals/run.py` 现在有未提交改动，两者不同（准则 14）。"""
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _load_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


# ═══════════════════════════════════════════════ prompt 组装
def render_shots_block(shots: list[dict]) -> str:
    """把 shot bank 的**已冻结文本**逐条渲染。⛔ 不重算 shot 的 prompt/answer
    （重算 = 引入一条能与冻结件分叉的通路）；分叉由 `verify_shot_bank_no_drift()` 反向抓。"""
    out = []
    for i, s in enumerate(shots, 1):
        body = s["prompt"]
        ans = json.dumps(s["answer"], ensure_ascii=False, sort_keys=True)
        out.append(SHOT_TMPL.format(i=i, body=body, answer=ans))
    return "".join(out)


def render_p3_prompt(task: dict, arm: str, shots: list[dict]) -> str:
    """`render_p3_prompt(task, arm)` —— shots 只作**外层包装**，task body **必须**是
    `build_prompt(task)` 逐字（顾问 Q5：另写 assembler 会让模型看到的 prompt 与作业单分叉）。"""
    if arm not in ARMS:
        raise SystemExit(f"⛔ 未注册的臂 {arm!r}；已注册 = {ARMS}")
    body = build_prompt(task)                      # ⛔ 必须复用，不许另写
    return WRAPPER_TMPL.format(n=len(shots), shots=render_shots_block(shots), task=body)


def messages_for(prompt: str) -> list[dict]:
    """与 `LLMClient.chat()` 逐字同形（`llm_client.py:751-754`）：
    system 在前（非空才加）、user 在后。"""
    msgs: list[dict] = []
    if SYSTEM:
        msgs.append({"role": "system", "content": SYSTEM})
    msgs.append({"role": "user", "content": prompt})
    return msgs


# ═══════════════════════════════════════════════ 四个哈希
def compute_hashes() -> dict:
    tasks = load_tasks(P3_TASKS)
    shots = _load(SHOT_BANK)["shots"]

    run_py = (HERE / "run.py").read_bytes()
    builder = {
        "builder": f"evals/run.py:build_prompt@{_git_blob_sha1(run_py)}",
        "builder_sha256": sha256_bytes(run_py),
        "builder_git_blob_sha1_note": "由【工作树字节】算；HEAD 的 blob sha1 不同（run.py 有未提交改动）",
        "shot_renderer": {
            "path": "evals/run_p3.py",
            "func": "render_shots_block",
            "src_sha256": sha256_bytes(canonical_bytes(inspect.getsource(render_shots_block))),
        },
        "shot_order_rule": SHOT_ORDER_RULE,
        "wrapper_bytes": sha256_bytes((WRAPPER_TMPL + SHOT_TMPL).encode("utf-8")),
    }
    hashes = {
        "canonical": "UTF-8 / LF / JSON sort_keys / no-trailing-whitespace",
        "system_sha256": sha256_bytes(canonical_bytes(SYSTEM)),
        "template_sha256": sha256_bytes(canonical_json(builder)),
        "schema_sha256": sha256_bytes(canonical_json(
            {"extract": CONTRACTS["extract"], "classify": CONTRACTS["classify"]})),
        "template_inputs": builder,
        "shot_bank_sha256": sha256_bytes(SHOT_BANK.read_bytes()),
        "final_prompt_sha256": {},
    }
    per: dict[str, dict] = {}
    for t in tasks:
        row = {}
        for arm in ARMS:
            p = render_p3_prompt(t, arm, shots)
            row[arm] = sha256_bytes(canonical_json(messages_for(p)))
        per[str(t["id"])] = row
    hashes["final_prompt_sha256"] = per
    return hashes


# ═══════════════════════════════════════════════ 模型-free 的红判据（Q6 可跑子集）
class Red(Exception):
    pass


def _red(cond: bool, msg: str) -> None:
    if cond:
        raise Red(msg)


def verify_frozen_state() -> dict:
    """读两侧冻结位。⛔ 本函数**只读**，不改。"""
    mf = _load(P3_MANIFEST)
    pr = _load(PROTOCOL)
    return {"manifest": bool(mf.get("is_frozen")),
            "protocol": bool(pr.get("status", {}).get("is_frozen")),
            "manifest_blocking": mf.get("blocking"),
            "protocol_blocking": pr.get("status", {}).get("blocking")}


def verify_q1_model_decode_axes(pr: dict) -> None:
    """Q6 #1：模型/解码轴未冻 ⇒ 红。⚠ 取值走**别名表**（见常量处注释）。"""
    for canon, aliases in REQUIRED_MODEL_KEYS.items():
        _red(not any(pr["model"].get(a) not in (None, "") for a in aliases),
             f"#1 model.{canon} 缺失（试过 {aliases}）⇒ 轴未冻")
    for canon, aliases in REQUIRED_DECODE_KEYS.items():
        _red(not any(a in pr["decode"] for a in aliases),
             f"#1 decode.{canon} 缺失（试过 {aliases}）⇒ 轴未冻")
    _red(pr["decode"]["temperature"] != 0 or pr["decode"]["seed"] in (None, ""),
         "#2 temperature!=0 且无固定 seed")


def verify_shot_bank_no_drift(shots: list[dict]) -> None:
    """Q6 #4：shot bank 不许与 203 源分叉（重算 prompt/answer 对拍）。"""
    v1 = {t["id"]: t for t in load_tasks(V1_TASKS)}
    for s in shots:
        t = v1.get(s["id"])
        _red(t is None, f"#4 shot {s['id']} 不在冻结 203 列表里")
        _red(build_prompt(t) != s["prompt"],
             f"#4 shot {s['id']} 的 prompt 与 203 现算不一致 ⇒ bank 与源分叉")
        want = ({"fields": dict(t["criteria"]["fields"])} if t["type"] == "extract"
                else {"label": t["criteria"]["expect"]})
        _red(json.dumps(want, sort_keys=True) != json.dumps(s["answer"], sort_keys=True),
             f"#4 shot {s['id']} 的 answer 与 203 现算不一致")


def verify_shot_p3_disjoint(shots: list[dict], p3: list[dict]) -> None:
    """Q6 #4/#16：shot 与 P3 的 id / 字段名集 / 标签集 / 标签词 零交集。"""
    ids = {t["id"] for t in p3}
    _red(bool({s["id"] for s in shots} & ids), "#4 shot_ids ∩ P3 ≠ ∅")
    p3fs = {tuple(sorted(t["criteria"]["fields"])) for t in p3 if t["type"] == "extract"}
    p3ls = {tuple(t["criteria"]["labels"]) for t in p3 if t["type"] == "classify"}
    p3lw = {t["criteria"]["expect"] for t in p3 if t["type"] == "classify"}
    v1fs = {tuple(sorted(t["criteria"]["fields"])) for t in load_tasks(V1_TASKS)
            if t["type"] == "extract"}
    v1lw = {t["criteria"]["expect"] for t in load_tasks(V1_TASKS) if t["type"] == "classify"}
    for s in shots:
        t = next(x for x in load_tasks(V1_TASKS) if x["id"] == s["id"])
        if t["type"] == "extract":
            _red(tuple(sorted(t["criteria"]["fields"])) in p3fs, f"#16 字段集相交 {s['id']}")
        else:
            _red(tuple(t["criteria"]["labels"]) in p3ls, f"#16 标签集相交 {s['id']}")
            _red(t["criteria"]["expect"] in p3lw, f"#16 标签词相交 {s['id']}")
    # P3 字段名集/标签词 ∩ 203 的大盘（Q6 #16）
    _red(bool(p3fs & v1fs), f"#16 P3 字段名集 ∩ 203 ≠ ∅：{sorted(p3fs & v1fs)[:3]}")
    _red(bool(p3lw & v1lw), f"#16 P3 标签词 ∩ 203 ≠ ∅：{sorted(p3lw & v1lw)[:3]}")


def verify_shape_and_weights(p3: list[dict]) -> None:
    """Q6 #6/#18：分母 = 60、30/30、每模板 N=10、6 模板齐全。"""
    _red(len(p3) != 60, f"#6 分母 {len(p3)} != 60")
    _red(sum(1 for t in p3 if t["type"] == "extract") != 30, "#18 extract != 30")
    _red(sum(1 for t in p3 if t["type"] == "classify") != 30, "#18 classify != 30")
    cnt: dict[str, int] = {}
    for t in p3:
        cnt[t.get("template_id")] = cnt.get(t.get("template_id"), 0) + 1
    _red(len(cnt) != 6, f"#18 模板数 {len(cnt)} != 6")
    _red(any(v != 10 for v in cnt.values()), f"#18 每模板 N≠10：{cnt}")


def verify_harness_hash_matches(pr: dict) -> None:
    """本 harness 自己改过之后，协议件里记的 `harness_sha256` 必须跟着变 —— 否则它就是**陈的**。
    ⚠ 这条正是「改了文件 ≠ 行为变了」的机器版：哈希只在 `hashes --write` 时才更新。"""
    rec = pr.get("harness_sha256")
    _red(not rec, "#10 protocol.harness_sha256 为空 ⇒ 跑批用的 harness 不可寻址")
    cur = sha256_bytes(Path(__file__).read_bytes())
    _red(rec != cur, f"#10 harness_sha256 陈了：协议件记 {rec[:12]}… ≠ 现算 {cur[:12]}… "
                     f"⇒ 跑 `evals/run_p3.py hashes --write` 重记")


def verify_final_prompt_equality(hashes: dict) -> None:
    """Q6 #3：每 task 各臂 `final_prompt_sha256` 必须**逐字相等**（同一 treatment 面）。"""
    for tid, row in hashes["final_prompt_sha256"].items():
        _red(len(set(row.values())) != 1,
             f"#3 task {tid} 各臂 final_prompt_sha256 不等 ⇒ same_prompt_required 破：{row}")
        _red(any(not v for v in row.values()), f"#3 task {tid} final_prompt_sha256 缺失")


def verify_no_cross_task_answer_leak(p3: list[dict], shots: list[dict]) -> None:
    """Q6 #5：单 prompt 不得含**别的 P3 任务**的 expected。⚠ shot 是 203 的，不算 P3。"""
    ex = [t for t in p3 if t["type"] == "extract"]
    answers = {str(t["id"]): json.dumps(
        {"fields": dict(t["criteria"]["fields"])} if t["type"] == "extract"
        else {"label": t["criteria"]["expect"]}, ensure_ascii=False, sort_keys=True)
        for t in p3}
    for t in p3:
        p = _norm(render_p3_prompt(t, "B_q4", shots))
        for oid, ans in answers.items():
            if oid == str(t["id"]) or not ans.strip("{}"):
                continue
            _red(_norm(ans) and _norm(ans) in p, f"#5 {t['id']} 的 prompt 含 {oid} 的答案")
    _red(len(ex) != 30, "#5 extract 计数异常")


def verify_extract_no_self_leak(p3: list[dict], shots: list[dict]) -> None:
    """Q6 #20：extract 的 `normalize(expected) in normalize(prompt)` ⇒ 红。
    ⚠ 受控词表类（答案是一张**写在题面里的**词表里的词）**恒真**，按顾问 Q2 的
    「且不是查找题」豁免它 —— 这份豁免写在 `_gen_p3_semantic_v1.verify_no_leak` 里，此处调用它，
    ⛔ 不再自造第二份口径（准则 32：量到的那份 = 写下的那份）。"""
    sys.path.insert(0, str(HERE))
    import _gen_p3_semantic_v1 as g  # noqa: E402
    g.verify_no_leak()               # 内部已含 (a)(b)(c) 三支 + 受控词表豁免


def verify_scorers_and_negatives() -> None:
    """Q6 #7：负例/schema 不合法必须**全红**；判分器必须是 `run.py` 的（同一把）。"""
    sys.path.insert(0, str(HERE))
    import _gen_p3_semantic_v1 as g  # noqa: E402
    g.verify_scorers()
    _red(SCORERS["extract"] is not __import__("run")._score_extract, "#7 extract 判分器不是 run.py 的")
    _red(SCORERS["classify"] is not __import__("run")._score_classify, "#7 classify 判分器不是 run.py 的")


def verify_expect_recomputed() -> None:
    """Q6 #14/#15：期望值必须能从 `_rule_*` 当场重算（= 生成过程可重放、无模型分数参与）。"""
    sys.path.insert(0, str(HERE))
    import _gen_p3_semantic_v1 as g  # noqa: E402
    g.verify_expect_recomputed()


def verify_no_run_before_freeze(st: dict) -> None:
    """Q6 #13(b)/Q3：未冻时 **不得**存在跑批产物（= 没有任何模型请求早于 `is_frozen=true`）。"""
    frozen = st["manifest"] and st["protocol"]
    if frozen:
        return
    stray = sorted(OUT_DIR.glob("*.jsonl")) if OUT_DIR.exists() else []
    _red(bool(stray), f"#13 未冻结却已存在跑批产物：{[p.name for p in stray]}")
    _red(STAMP.exists(), "#15 未冻结却已写过首次跑前的 MANIFEST 戳")


def _gen():
    """唯一实现的生成器（泄漏口径 / 冻结位派生 / 金标模板都住在那儿）。⛔ 本文件不抄第二份。"""
    sys.path.insert(0, str(HERE))
    import _gen_p3_semantic_v1 as g  # noqa: E402
    return g


def verify_l1_tokenizer_sha(pr: dict) -> None:
    """H5#11：tokenizer 身份必须冻且可寻址 —— 协议件记的 sha == 生成器现算的 sha。"""
    g = _gen()
    rec = (pr.get("l1_leak_predicate") or {}).get("tokenizer_sha256")
    cur = hashlib.sha256(json.dumps(
        g._TOKENIZER_SPEC, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    _red(not rec, "#11 protocol.l1_leak_predicate.tokenizer_sha256 为空 ⇒ tokenizer 未冻")
    _red(rec != cur, f"#11 tokenizer_sha256 陈了：协议件 {str(rec)[:12]}… ≠ 现算 {cur[:12]}…")
    _red((pr.get("l1_leak_predicate") or {}).get("exempt_registry_sha256") != g.L1_EXEMPT_SHA,
         "#14 豁免登记簿 sha 不一致 ⇒ 有人动过豁免表而没重记")


def verify_options_shape_exact(pr: dict) -> None:
    """H5#1：发出去的 `options` 键集必须**逐字等于**协议冻的那几个（多一个/少一个都红）。

    ⚠ `LLMClient` 那条路这里永远红（它只发 temperature/max_tokens）—— 这就是本 harness 直连的理由。
    """
    got = set(options_from_protocol(pr["decode"]))
    # ⚠⚠ 必须拿**本文件注册的** option 面当基准，⛔ 不许从被测的 `pr["decode"]` 派生 ——
    #   第一版正是 `want = {k for k in OPT_KEYS.values() if k in pr["decode"]}`，
    #   于是「从 decode 删掉 num_ctx，两侧一起缩」⇒ **恒真**（喂靶当场抓到：它没红）。
    #   ⭐ 判据 = 两侧由**不同的**来源生成（准则 32 的孪生：同一变量生成两侧必然分叉不了）。
    registered = set(OPT_KEYS.values())
    _red(got != registered, f"#1 发出的 options 键集 {sorted(got)} ≠ 注册面 {sorted(registered)}")
    present = {k for k in pr["decode"] if k in OPT_KEYS}
    _red(present != registered,
         f"#1 协议件 decode 缺注册面里的键 ⇒ 冻了却不发：缺 {sorted(registered - present)}")


def verify_arm_order_recorded(pr: dict) -> None:
    """H5#7：臂顺序必须**预注册**且记下来（⛔ 靠「跑的时候记得」）。"""
    rec = pr.get("gate_arm_order")
    _red(rec != list(ARMS), f"#7 gate_arm_order 未预注册或不符：{rec} ≠ {list(ARMS)}")


def verify_prompt_hash_semantics(pr: dict) -> None:
    """H5#4：`final_prompt_sha256` ⛔ 不得被声称是「服务端看到的串」。

    本 harness 发的是 `/api/chat` 的 **messages 数组**；服务端会**再套它自己的 chat template**
    ⇒ 除非显式声明，否则不能说哈希 = 模型实际看到的文本。必须写明语义 + 服务端模板未钉。
    """
    s = (pr.get("prompt") or {}).get("prompt_hash_semantics") or ""
    _red("messages" not in s, "#4 prompt_hash_semantics 未声明 = messages 数组（⛔ 非渲染后串）")
    _red((pr.get("prompt") or {}).get("server_template_pinned") is not False,
         "#4 server_template_pinned 未显式为 false ⇒ 有人可能以为模板已钉")


def verify_gold_freeze_reverse(st: dict) -> None:
    """H3 反向硬检查：`is_frozen=true` 而生成器判「还没齐」⇒ **立即红**（⛔ 只查一边不够）。"""
    if not (st["manifest"] and st["protocol"]):
        return
    ready, miss = _gen()._frozen_state()
    _red(not ready, f"#13 is_frozen=true 但派生判「未齐」：{miss}")


def cmd_check() -> int:
    print("=" * 78)
    print("MC-4 · run_p3 · 模型-free 红判据（Q6 现在可跑的子集）")
    print("=" * 78)
    p3 = load_tasks(P3_TASKS)
    shots = _load(SHOT_BANK)["shots"]
    pr = _load(PROTOCOL)
    st = verify_frozen_state()
    checks = [
        ("Q1 冻结位（只读）", lambda: print(
            f"      manifest.is_frozen = {st['manifest']} · protocol.is_frozen = {st['protocol']}"
            f"   ← ⛔ 本 harness 不翻它")),
        ("Q6#1/#2 模型·解码轴", lambda: verify_q1_model_decode_axes(pr)),
        ("Q6#4/#16 shot↔203 无漂移·与P3不相交", lambda: (verify_shot_bank_no_drift(shots),
                                                     verify_shot_p3_disjoint(shots, p3))),
        ("Q6#10 harness_sha256 不陈", lambda: verify_harness_hash_matches(pr)),
        ("R20#1 options 键集逐字等于冻结", lambda: verify_options_shape_exact(pr)),
        ("R20#4 prompt 哈希语义已声明", lambda: verify_prompt_hash_semantics(pr)),
        ("R20#7 臂顺序已预注册", lambda: verify_arm_order_recorded(pr)),
        ("R20#11/#14 tokenizer/豁免簿已冻", lambda: verify_l1_tokenizer_sha(pr)),
        ("Q6#6/#18 形状·分母·模板权重", lambda: verify_shape_and_weights(p3)),
        ("Q6#3 各臂 final_prompt 逐字相等", lambda: verify_final_prompt_equality(compute_hashes())),
        ("Q6#5 无跨任务答案泄漏", lambda: verify_no_cross_task_answer_leak(p3, shots)),
        ("Q6#20 extract 无自泄漏（连续token子序列）", lambda: verify_extract_no_self_leak(p3, shots)),
        ("Q6#7 判分器/负例全红", verify_scorers_and_negatives),
        ("Q6#14/#15 期望值可重放", verify_expect_recomputed),
        ("Q6#13/#15 冻结前无跑批产物", lambda: verify_no_run_before_freeze(st)),
        ("R20#13 冻结位与派生件不矛盾（反向）", lambda: verify_gold_freeze_reverse(st)),
    ]
    fail = 0
    for name, fn in checks:
        try:
            fn()
            print(f"  ✅ {name}")
        except Red as e:
            fail += 1
            print(f"  ⛔ {name}\n       {e}")
        except SystemExit as e:
            fail += 1
            print(f"  ⛔ {name}\n       SystemExit: {e}")
    print()
    print(f"  结果：{len(checks) - fail}/{len(checks)} 绿"
          + ("" if not fail else f" · ⛔ {fail} 条红"))
    print("  ⚠ 覆盖不到（需真跑，⛔ 现在**不该**跑）：Q6 #2 重复一致 · #8 语义/格式分离上报 ·")
    print("     #9 labels 顺序 sha · #10 data 层 · #12 截断计数 · #13 金标/审计")
    print("  ⭐ 上面覆盖不到的，由**假模型冒烟**兜（`logs/tmp/_mc4/_mock_ollama_p3.py`）——")
    print("     那一条不碰真模型：注入已知响应，验 #2/#8/#11/#12 + H5#5/#6/#8/#9/#10 的机器面。")
    return 0 if not fail else 1


# ═══════════════════════════════════════════════ 直连 ollama（见文件头三条理由）
def ollama_chat(model: str, msgs: list[dict], options: dict, timeout: int = 600) -> dict:
    """原生 `/api/chat`。返回**原样** body（含 `prompt_eval_count` / `done_reason` / `eval_count`）。

    ⚠ 用原生端点而**不是** OpenAI 兼容端点：只有它能吃 `options{num_ctx,seed,top_k,num_predict}`
    并把 `prompt_eval_count`/`done_reason` 回给我们 —— 那两样是协议件的红条件。"""
    req = urllib.request.Request(
        OLLAMA,
        data=json.dumps({"model": model, "messages": msgs, "stream": False,
                         "options": options}).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def options_from_protocol(dec: dict) -> dict:
    """把协议件 `decode` 块翻成 ollama `options`。⚠ 只搬它列了的键（⛔ 不补默认值）。"""
    return {o: dec[k] for k, o in OPT_KEYS.items() if k in dec}


def schema_valid(resp: dict | None, task: dict) -> bool:
    """**只**判形状，⛔ 不判语义（Q6 #8：两栏必须分开报，⛔ 不许混成一个「总正确」）。"""
    if not isinstance(resp, dict):
        return False
    c = task["criteria"]
    if task["type"] == "extract":
        f = resp.get("fields")
        return isinstance(f, dict) and set(f) == set(c["fields"])
    if task["type"] == "classify":
        return resp.get("label") in c["labels"]
    return False


def ollama_version(timeout: int = 30) -> str:
    """`GET /api/version` —— 用来在跑批前后**钉环境**（H5#3/H5#19：版本漂了 ⇒ 红）。"""
    try:
        with urllib.request.urlopen(OLLAMA_BASE + "/api/version", timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8")).get("version", "")
    except Exception as e:
        return f"<unreachable:{type(e).__name__}>"


def cmd_run(arm: str, model: str, dry: bool) -> int:
    st = verify_frozen_state()
    if not (st["manifest"] and st["protocol"]):
        print("⛔ 拒绝跑：P3 未冻结（顾问 Q3：冻结前不许任何模型见 P3）")
        print(f"   manifest.is_frozen={st['manifest']} protocol.is_frozen={st['protocol']}")
        for b in (st["manifest_blocking"] or []) + (st["protocol_blocking"] or []):
            print(f"   ⛔ blocking: {b}")
        return 2
    # ⚠ R20#13 反向硬检查：is_frozen 说 true，但**派生**件说还没齐 ⇒ 一律拒绝（⛔ 只信一个位）
    ready, miss = _gen()._frozen_state()
    if not ready:
        print("⛔ 拒绝跑：两侧 is_frozen=true，但派生件判「未齐」⇒ 冻结位与事实矛盾")
        for b in miss:
            print(f"   ⛔ {b}")
        return 2
    pr = _load(PROTOCOL)
    p3, shots = load_tasks(P3_TASKS), _load(SHOT_BANK)["shots"]
    opts = options_from_protocol(pr["decode"])
    R = int(pr["decode"]["repeats"])
    num_ctx = int(opts.get("num_ctx", 0) or 0)
    num_predict = int(opts.get("num_predict", 0) or 0)
    hashes = compute_hashes()
    ver0 = ollama_version()
    # ── Q6 #15：首次跑前落 MANIFEST 戳（跑后再对拍，任一 hash 变动即红）
    stamp = {"frozen_at_run": time.strftime("%Y-%m-%d %H:%M:%S"), "arm": arm, "model": model,
             "tasks_sha256": sha256_bytes(P3_TASKS.read_bytes()),
             "shot_bank_sha256": hashes["shot_bank_sha256"],
             "protocol_sha256": sha256_bytes(PROTOCOL.read_bytes()),
             "ollama_version_at_start": ver0,
             "options_sent": opts, "repeats": R,
             # R20#7：实际执行顺序（⛔ 靠「我记得」）
             "run_order_sha256": sha256_bytes(canonical_json(
                 {"arms_registered": list(ARMS), "arm": arm,
                  "task_order": [str(t["id"]) for t in p3], "repeats": R}))}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    STAMP.parent.mkdir(parents=True, exist_ok=True)   # ⚠ 原来这里没建父目录 ⇒ 首次跑会 FileNotFoundError
    STAMP.write_text(json.dumps(stamp, ensure_ascii=False, indent=2), encoding="utf-8")
    out = OUT_DIR / f"{arm}.jsonl"
    print(f"== 臂 {arm} · model={model} · R={R} · options={opts} · ollama={ver0} · "
          f"{'DRY' if dry else 'LIVE'} ==")
    n_ok = n_bad = n_len = n_sv = n_think = 0
    with out.open("w", encoding="utf-8") as fh:
        for t in p3:
            tid, typ = str(t["id"]), t["type"]
            prompt = render_p3_prompt(t, arm, shots)
            msgs = messages_for(prompt)
            fph = sha256_bytes(canonical_json(msgs))
            # ⚠ Q6 #3 当场复核：真发出去的 messages 与 hashes 里记的是不是同一份
            assert fph == hashes["final_prompt_sha256"][tid][arm], \
                f"⛔ #3 {tid} 实发 messages 与 final_prompt_sha256 记录不符"
            votes, svotes, recs, attempts = [], [], [], []
            for r in range(R if not dry else 1):
                if dry:
                    recs.append({"dry": True}); votes.append(None); svotes.append(None)
                    attempts.append(0); continue
                try:
                    body = ollama_chat(model, msgs, opts)
                    attempts.append(1)                 # R20#6：每 repeat **恰好 1 次** HTTP（⛔ 无重试）
                except Exception as e:
                    attempts.append(1)
                    recs.append({"err": f"{type(e).__name__}: {str(e)[:120]}"})
                    votes.append(False); svotes.append(False); continue
                msg = body.get("message") or {}
                txt = msg.get("content") or ""
                # R20#10：`thinking` / `tool_calls` 非空 ⇒ 协议没预料到的输出面
                think = msg.get("thinking") or ""
                if think:
                    n_think += 1
                done = body.get("done_reason")
                pec, ec = body.get("prompt_eval_count"), body.get("eval_count")
                rec = {"done_reason": done, "prompt_eval_count": pec, "eval_count": ec,
                       "content_len": len(txt), "thinking_len": len(think),
                       "message_keys": sorted(msg.keys())}
                # R20#5：上下文溢出探测（不是「跑完就算过」）
                if num_ctx and pec is not None and pec >= num_ctx:
                    rec["ctx_overflow"] = True
                    votes.append(False); svotes.append(False); recs.append(rec); continue
                # Q6 #12：截断未计 0 ⇒ 红；这里**显式**记并计 0
                if done == "length" or (num_predict and (ec or 0) >= num_predict):
                    n_len += 1; rec["truncated"] = True
                    votes.append(False); svotes.append(False); recs.append(rec); continue
                resp = parse_json_reply(txt)
                # ⚠ Q6 #8：schema_valid 与 semantic 是**两栏**，逐次都记，⛔ 不混成一个数
                sv = schema_valid(resp, t)
                rec["schema_valid"] = sv
                if resp is None:                       # Q6 #6：缺答/解析失败**计 0**
                    rec["parse_error"] = True
                    votes.append(False); svotes.append(False); recs.append(rec); continue
                ok, why = SCORERS[typ](resp, t["criteria"])
                rec["ok"], rec["why"] = ok, why
                votes.append(ok); svotes.append(sv); recs.append(rec)
            # R20#8：**分母不许缩水** —— 非 dry 时每个 task 必须有 R 个有效投票容器
            if not dry:
                assert len(votes) == R, f"⛔ #8 {tid} 票数 {len(votes)} != R={R}（分母缩水）"
                assert all(a == 1 for a in attempts), f"⛔ #6 {tid} 有 repeat 不是恰好 1 次 HTTP"
            good = (sum(1 for v in votes if v) * 2 > R) if not dry else None
            ok_sv = (sum(1 for v in svotes if v) * 2 > R) if not dry else None
            if good: n_ok += 1
            elif not dry: n_bad += 1
            if ok_sv: n_sv += 1
            fh.write(json.dumps({"id": tid, "type": typ, "arm": arm,
                                 "final_prompt_sha256": fph, "votes": votes,
                                 "schema_valid_votes": svotes, "attempts": attempts,
                                 "majority_ok": good, "majority_schema_valid": ok_sv,
                                 "recs": recs},
                                ensure_ascii=False, sort_keys=True) + "\n")
            print(f"  [{'OK' if good else 'XX' if good is not None else 'DRY'}] {tid}")
    ver1 = ollama_version()
    # R20#3：跑批期间环境不许漂
    if ver1 != ver0:
        print(f"  ⛔ #19 ollama 版本在跑批中途变了：{ver0} → {ver1} ⇒ 本臂作废，须重跑")
    if n_think:
        print(f"  ⛔ #10 有 {n_think} 次响应带非空 `message.thinking` ⇒ 输出面超出协议，须人工看")
    # Q6 #8：**分两栏上报**（schema_valid vs semantic_correct），⛔ 不混成一个「总正确」
    print(f"\n  臂 {arm}  ⇒ {out}")
    print(f"     semantic_correct : {n_ok}/{len(p3)}   （net 门只看这一栏）")
    print(f"     schema_valid     : {n_sv}/{len(p3)}")
    print(f"     错 {n_bad} · 截断(计0) {n_len} · thinking {n_think}")
    print("  ⚠ Q6 #8：若 semantic_correct 的 net < 6 而总 net ≥ 6 ⇒ 红（格式分不许混进语义 net）")
    return 0


# ═══════════════════════════════════════════════ CLI
def cmd_hashes(write: bool) -> int:
    h = compute_hashes()
    print("=" * 78)
    print("MC-4 · P3 四个哈希（canonical = UTF-8 / LF / JSON sort_keys / 无尾随空白）")
    print("=" * 78)
    for k in ("system_sha256", "template_sha256", "schema_sha256", "shot_bank_sha256"):
        print(f"  {k:20s} {h[k]}")
    print(f"  {'final_prompt_sha256':20s} 60 task × {len(ARMS)} 臂（各task各臂逐字相等，见 check）")
    print()
    print("  template_inputs =")
    print(json.dumps(h["template_inputs"], ensure_ascii=False, indent=4))
    if not write:
        print("\n  （⛔ 未加 --write ⇒ 不落盘）")
        return 0
    # ── 只改协议件里那几格；⛔ ⛔ 绝不碰 is_frozen
    pr = _load(PROTOCOL)
    before = copy.deepcopy(pr)
    pr["prompt"]["system_sha256"] = h["system_sha256"]
    pr["prompt"]["template_sha256"] = h["template_sha256"]
    pr["prompt"]["schema_sha256"] = h["schema_sha256"]
    pr["prompt"]["prompt_hash_semantics"] = PROMPT_HASH_SEMANTICS      # R20#4
    pr["prompt"]["server_template_pinned"] = False                     # R20#4（如实：未钉）
    pr["shots"]["shot_ids"] = [s["id"] for s in _load(SHOT_BANK)["shots"]]
    pr["shots"]["order"] = SHOT_ORDER_RULE
    pr["shots"]["bank_sha256"] = h["shot_bank_sha256"]
    pr["harness"] = "evals/run_p3.py"
    pr["harness_sha256"] = sha256_bytes(Path(__file__).read_bytes())
    pr["harness_note"] = ("由 evals/run_p3.py 直连 ollama（原生 /api/chat）；"
                          "⛔ 与 evals/run.py 的 LLMClient 路径不同器（见该文件头三条理由）。")
    pr["gate_arm_order"] = list(ARMS)                                  # R20#7
    _g = _gen()
    pr["l1_leak_predicate"] = {                                        # R20#11/#14/#16
        "shape": "expected 的**连续 token 子序列** ∈ prompt 的 token 串（⛔ 非 substring、⛔ 非集合成员）",
        "tokenizer": _g._TOKENIZER_SPEC,
        "tokenizer_sha256": hashlib.sha256(json.dumps(
            _g._TOKENIZER_SPEC, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
        "exempt_templates": _g.L1_EXEMPT_TEMPLATES,
        "exempt_registry_sha256": _g.L1_EXEMPT_SHA,
        "limitations": _g.L1_LIMITATIONS,
    }
    # ⭐ 阻塞理由是**派生**的：直接叫生成器那份唯一实现，⛔ 不在这里抄第二份
    #   （准则 32：量到的那份 = 写下的那份；两份手打的必然分叉）
    frozen, miss = _g._frozen_state()
    pr["status"]["blocking"] = miss
    pr["status"]["blocking_derivation"] = "由 _gen_p3_semantic_v1._frozen_state() 当场算出（与 MANIFEST 同源）"
    # ⛔ 本命令**不翻** is_frozen：它由金标决定，不是由哈希决定
    assert pr["status"]["is_frozen"] is False, "⛔ 本命令不许把 is_frozen 翻 true"
    if frozen:
        raise SystemExit("⛔ 生成器判「三条都齐」但 is_frozen 仍是 False ⇒ "
                         "冻结位要由【人】显式翻，⛔ 不许由本 harness 代劳")
    PROTOCOL.write_text(json.dumps(pr, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")
    print(f"\n  ✅ 已写回 {PROTOCOL.name}（三哈希 + shot_ids + harness；⛔ is_frozen 仍 false）")
    for path in ("prompt.system_sha256", "prompt.template_sha256", "prompt.schema_sha256",
                 "prompt.prompt_hash_semantics", "prompt.server_template_pinned",
                 "shots.shot_ids", "shots.order", "shots.bank_sha256",
                 "gate_arm_order", "l1_leak_predicate.tokenizer_sha256",
                 "harness", "harness_sha256", "status.is_frozen"):
        a, b = before, pr
        for k in path.split("."):
            a = a.get(k) if isinstance(a, dict) else None
            b = b.get(k) if isinstance(b, dict) else None
        print(f"     {path:24s} {str(a)[:24]:26s} → {str(b)[:40]}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="MC-4 P3 harness")
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("hashes"); h.add_argument("--write", action="store_true")
    sub.add_parser("check")
    r = sub.add_parser("run"); r.add_argument("--arm", required=True, choices=ARMS)
    r.add_argument("--model", required=True); r.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    if a.cmd == "hashes":
        return cmd_hashes(a.write)
    if a.cmd == "check":
        return cmd_check()
    return cmd_run(a.arm, a.model, a.dry)


if __name__ == "__main__":
    raise SystemExit(main())
