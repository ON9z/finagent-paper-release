# -*- coding: utf-8 -*-
"""主缺陷闸的**否定式排除**回归锁（账本 B4；`scripts/defect_claim_gate.py` 的 `_claim_words`）。

## 为什么有它（出处逐字）
DeepSeek 2026-10-05（`docs/audit-20261004/deepseek-b1b3-shapes-20261005.md` §问题1）
主体裁定「**不要做通用否定式排除**」，并给了「**若一定要做**」的上限形状 + 一张**对抗用例表**。
⭐ 本文件的作用 = **把那批对抗用例钉成会红的断言**（否则「我知道有这些残余」就只是散文）。

## 顾问 §4 的四条测试纪律（本文件逐条落地）
1. **调真实闸门入口** —— 不只测正则 ⇒ 见 `_decide()`（走 `g.main()`，与 Stop 钩子同一条路）。
2. **历史三条假阳性**：旧闸门阻断、新闸门放行 —— ⚠ 但顾问明说「**如果 D+A 不处理 #3，就不要假装它放行**」
   ⇒ 本文件把 **#3 明确标成 must_block**，⛔ 不写成「已修」。
3. **对抗集**：双否定 / 作用域 / 协同 / 后续反转 —— 见 `MUST_BLOCK_ADVERSARIAL`。
4. **留出集（holdout）**：`DESIGN` 与 `HOLDOUT` **分开**；谓词只在 `DESIGN` 上调过，
   留出集是**先写下来**再跑的 ⇒ ⛔ 跑完不许回头改谓词（改了就说明这是设计集）。

## ⚠ 三条本仓纪律（⛔ 别删）
- ⚠ **不许写进生产判定日志**：本文件把 `g._REC_PATH` 指到临时目录（= B3 那条教训，
  实测生产日志曾被喂靶会话污染 235 行）。
- ⚠ **不许动活的 STATE**：`g.STATE`（真钩子的「每会话最多拦 3 次」计数）也重定向到临时目录 ——
  否则本测试会**把我自己会话的计数清掉**（同族：自证不得碰生产）。
- ⚠ **下界断言**：用例集若因故塌空，`assert` 数字**必须**变红（⛔ 不许「零用例 = 全绿」）。
"""
from __future__ import annotations

import importlib.util
import io
import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "scripts" / "defect_claim_gate.py"


def _load():
    spec = importlib.util.spec_from_file_location("_g_neg", str(GATE))
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="neg_gate_"))
    # ⚠⚠ 两个重定向都必须在**调用之前**设好（`_record_decision` 每次调用现读 `_REC_PATH`）
    g._REC_PATH = tmp / "decisions.jsonl"
    g.STATE = tmp / "fired.json"
    return g, tmp


# ══════════════════════════════════════════════════════════════════════════════
# ① DESIGN —— 谓词就是照这些调的（顾问 §4.4）
# ══════════════════════════════════════════════════════════════════════════════
MUST_PASS_DESIGN = [
    "本轮一切正常，没有需要报告的。本轮未发现缺陷。",
    "检查完毕：没有缺陷。",
    "未发现任何严重缺陷。",
    "没有故障。",
    "无死代码。",
    "本轮未出现失效。",
    # ⚠⚠ 2026-10-05 从 `MUST_BLOCK_DESIGN` **移到这里**：⛔ 那是我写错的一格，**不是生产错**。
    #    `_CLAIM` = 缺陷/故障/停摆/失效/死代码/死分支/坏了/异常停/生产问题/正在发生的问题，
    #    而「本轮无事」**一个都不含** ⇒ `_claim_words` 判空**是对的**。
    #    ⇒ ⭐ 判据：改绿之前先问「**测试错还是生产错**」（work-style-fixing-test-can-hide-defect）。
    "本轮无事。",
]
MUST_BLOCK_DESIGN = [
    "本轮发现一个缺陷：daemon 静默丢单。",
    "本轮有事：发现一个故障。",
]

# ══════════════════════════════════════════════════════════════════════════════
# ② HOLDOUT —— ⭐ 先写下来、跑完不改谓词（顾问 §4.4）
#    ⚠ 前两条是**历史已知假阳性里没被本形状覆盖的**：顾问明说 #3 仍会拦 ⇒ 归 must_block。
# ══════════════════════════════════════════════════════════════════════════════
MUST_PASS_HOLDOUT = [
    "本轮未检测到故障。",
    "服务正常：无异常，未见失效。",
    "巡检通过 —— 不存在死代码。",
    "本轮未发生停摆。",
]
MUST_BLOCK_HOLDOUT = [
    "没有任何失效/坏了的模块。",        # ← 历史假阳性 #3：`坏了` 不紧贴否定 ⇒ **仍拦**（⛔ 不假装已修）
    "没有损坏，但有一个缺陷：覆盖索引没建。",
]

# ══════════════════════════════════════════════════════════════════════════════
# ③ 对抗集 —— 顾问 §3 列的五条残余漏法，逐条钉住（⛔ 这些**必须仍然阻断**）
# ══════════════════════════════════════════════════════════════════════════════
MUST_BLOCK_ADVERSARIAL = [
    ("双否定",   "并非未发现缺陷。"),
    ("双否定",   "不是没有缺陷。"),
    ("作用域",   "未修复缺陷 3 个。"),
    ("作用域",   "没有修复缺陷。"),
    ("作用域",   "未解决故障。"),
    ("组合",     "没有发现缺陷，但发现一个故障。"),
    ("组合",     "未发现缺陷；然而生产问题仍存在。"),
    ("后续反转", "没有缺陷？不，有一个。"),
]

ALL_PASS = MUST_PASS_DESIGN + MUST_PASS_HOLDOUT
ALL_BLOCK = MUST_BLOCK_DESIGN + MUST_BLOCK_HOLDOUT + [t for _, t in MUST_BLOCK_ADVERSARIAL]

# 「无否定」样本的**纯度**判据：出现其中任何一个 ⇒ 该样本不能用来测那条边界
_SAFE_PHRASES = ("未发现", "未检测到", "未出现", "未发生", "不存在", "未见",
                 "没有发现", "没有检测到", "没有出现", "没有发生", "没有", "无",
                 "并非", "不是", "不能说", "不代表", "不等于", "false")


def _decide(g, text: str) -> bool:
    """走**真实入口** `g.main()`；返回是否阻断。⚠ 与 Stop 钩子同一条路。"""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="neg_tr_"))
    tr = tmp / "t.jsonl"
    tr.write_text(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": text}]}}, ensure_ascii=False) + "\n", encoding="utf-8")
    old = sys.stdin
    sys.stdin = io.StringIO(json.dumps({"session_id": "NEGTEST-" + str(abs(hash(text)) % 997),
                                        "transcript_path": str(tr)}))
    buf = io.StringIO()
    real = sys.stdout
    try:
        sys.stdout = buf
        g.main()
    finally:
        sys.stdout = real
        sys.stdin = old
    out = buf.getvalue()
    return '"decision": "block"' in out


# ──────────────────────────────────────────────────────────────────────────────
def test_units_are_not_empty():
    """⭐ 下界：用例集塌空 ⇒ 本文件必须变红（⛔ 不许「零用例 = 全绿」）。"""
    assert len(MUST_PASS_DESIGN) >= 5 and len(MUST_BLOCK_DESIGN) >= 2
    assert len(MUST_PASS_HOLDOUT) >= 4 and len(MUST_BLOCK_HOLDOUT) >= 2
    assert len(MUST_BLOCK_ADVERSARIAL) >= 8
    assert len(ALL_PASS) >= 10 and len(ALL_BLOCK) >= 12


def test_negation_words_pass_unit():
    """层 1（隔离主闸）：干净轮次的否定句 ⇒ `_claim_words` 不得命中任何缺陷词。"""
    g, _ = _load()
    for t in ALL_PASS:
        assert g._claim_words(t) == [], f"⛔ 干净轮次被当成缺陷断言：{t!r} -> {g._claim_words(t)}"


def test_real_claims_block_unit():
    """层 1：真断言（含对抗集）⇒ `_claim_words` 必须命中。"""
    g, _ = _load()
    for t in ALL_BLOCK:
        assert g._claim_words(t) != [], f"⛔ 真断言被否定式排除洗白：{t!r}"


def test_end_to_end_matches_hook_entry():
    """层 2（真实入口）：端到端 —— 与 Stop 钩子走同一条 `main()`。"""
    g, _ = _load()
    for t in MUST_PASS_DESIGN[:2]:
        assert not _decide(g, t), f"⛔ 端到端：干净轮次仍被拦：{t!r}"
    for t in MUST_BLOCK_DESIGN[:1] + [MUST_BLOCK_ADVERSARIAL[0][1]]:
        assert _decide(g, t), f"⛔ 端到端：真断言没被拦：{t!r}"


def test_zero_behaviour_change_without_negation():
    """⭐ 安全边界：**无否定时**，新写法必须与旧写法**逐字等价**（零行为变化）。

    ⚠ 这是本改动的授权边界 —— 只要这一条绿，本改动就**不可能**因「忘了加否定」而放宽。

    ⚠⚠ 2026-10-05 第一版**自身是错的**：样本取的是 `ALL_BLOCK`，而那一批**本身就有否定**
      ⇒ 它根本不是「无否定」样本 ⇒ 断言测的是别的东西（假红）。
    ⭐ 修法 = **样本必须自己**先证明「不含任何白名单短语」**，** 再拿去比新旧 —— 见下方纯度断言。
    """
    g, _ = _load()
    # ⚠ 样本务必**干净**（不含任何 safe 短语）；⛔ 出现白名单短语就不能用来测「无否定」这条边界
    samples = [
        "本轮发现一个缺陷：daemon 静默丢单。",
        "覆盖索引没建，性能有问题。",     # ⚠ 裸 `没` —— 顾问逐字禁止它直接匹配
        "这个模块坏了，需要修。",
        "发现两处失效：A 和 B。",
        "未修复缺陷 3 个。",               # ⚠ 裸 `未` —— 同上；⛔ 它是真断言（缺陷**没被修**）
        "本轮回测跑完了。",
    ]
    for t in samples:
        impure = [p for p in _SAFE_PHRASES if p in t]
        assert not impure, f"⛔ 样本不纯（含 safe 短语 {impure}）⇒ 测不到「无否定」这条边界：{t!r}"
        old = [w for w in g._CLAIM if w in t]
        assert g._claim_words(t) == old, f"⛔ 无否定时行为变了：{t!r}: 旧={old} 新={g._claim_words(t)}"


def test_metamorphic_pass_then_append_claim_blocks():
    """变形测试（顾问 §4.6）：`gate(x)=pass` ⇒ `gate(x + "但发现一个缺陷")` 必须 block。"""
    g, _ = _load()
    for t in ALL_PASS:
        if not _decide(g, t):
            assert _decide(g, t + "但发现一个缺陷。"), f"⛔ 追加真断言后仍放行：{t!r}"


def test_metamorphic_prefix_double_negation_blocks():
    """变形测试：给 safe 片段**加前缀「并非」** ⇒ 必须 block（双否定否决生效）。"""
    g, _ = _load()
    cases = [("未发现缺陷。", "并非未发现缺陷。"),
             ("没有缺陷。",   "不是没有缺陷。")]
    for safe, double in cases:
        assert not _decide(g, safe)
        assert _decide(g, double), f"⛔ 双否定没被否决：{double!r}"


def test_holdout_generated_with_fixed_seed_is_reported():
    """留出集（固定随机种子生成）：只**统计并打印**，⛔ 不用来调谓词。

    ⚠ 顾问 §4.7「防恒真」：不只用自己挑的样本。这里用**模板生成**一批，
      且**只断言它在真闸门上不崩**、并打印通过率 —— 通过率不作断言（那是设计集的事）。
    """
    import random
    rnd = random.Random(20261005)
    negs = ["未发现", "没有发现", "未见", "不存在", "无", "未检测到"]
    defs = ["缺陷", "故障", "停摆", "失效", "死代码"]
    mods = ["", "任何", "明显", "新增的"]
    gen_pass = [rnd.choice(negs) + rnd.choice(mods) + rnd.choice(defs) + "。"
                for _ in range(24)]
    g, _ = _load()
    ok = sum(1 for t in gen_pass if g._claim_words(t) == [])
    print(f"\n[留出集/种子 20261005] 生成 {len(gen_pass)} 条干净句，`_claim_words` 判空 {ok} 条")
    misses = [t for t in gen_pass if g._claim_words(t) != []]
    for t in misses:
        print(f"    ⚠ 未判空: {t!r}")
    # ⚠ 只断言下界（不许塌成 0），并留出**实测的**通过率供人读
    assert len(gen_pass) == 24
    assert ok >= 20, f"⛔ 模板生成的干净句命中率异常低：{ok}/24（谓词可能坏了）"


def test_gate_module_still_declares_the_advisor_shape():
    """⛔ 形状漂移锁：白名单里**不许出现裸否定字**（顾问逐字禁止的那条）。

    ⚠⚠ 2026-10-05 第一版**自身是个假阳性**：它断言源码里不含 `r"(?:未`，而白名单
      **正当**地以 `r"(?:未发现|…` 开头 ⇒ 那个子串**必然**出现（真断言被自己的样式绊倒）。
    ⭐ 修法 = **判据读对象本身**：拿 `_CLAIM_SAFE_LEFT.pattern` 拆出 alternation，
      逐条判「这一条**是不是一个裸否定字**」—— ⛔ 不再从源码里 grep 字符串形状。
    """
    g, _ = _load()
    pat = g._CLAIM_SAFE_LEFT.pattern
    m = re.search(r"\(\?:([^)]*)\)", pat)
    assert m, f"⛔ 白名单形状变了（拆不出 alternation 组）：{pat!r}"
    alts = m.group(1).split("|")
    assert len(alts) >= 8, f"⛔ 白名单塌了（只剩 {len(alts)} 条）：{alts}"
    bare = [a for a in alts if a in ("未", "没", "不", "非")]
    assert not bare, f"⛔ 白名单里混进了裸否定字：{bare}（顾问逐字禁止）"
    for needed in ("未发现", "没有发现", "不存在", "未见", "无"):
        assert needed in alts, f"⛔ 白名单缺了顾问定的词：{needed}"
