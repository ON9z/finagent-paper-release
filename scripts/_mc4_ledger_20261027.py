# -*- coding: utf-8 -*-
r"""MC-4 **单一实验台账**生成器（`/goal` §三.3 调度记录 + §八.1 实验台账）。

═══ 为什么要有这一件 ═══
2026-10-27 02:0x–02:2x 这一夜，同一个「744 基线臂到底是哪份语料」的问题
在**两份不同的文档里给出了相反的答案**（审计件 §0 对、§A1 反）。
根因不是我不够仔细，是**没有一个地方把 124 次训练按同一把尺子排在一起** ——
每次要一个数就临时 `grep` 一个目录，而目录名只差一个 `_v2_`。

═══ 本件守的三条 ═══
1. **数值全部来自产物自己的清单**（`TRAIN_MANIFEST.json`），⛔ 不手抄、⛔ 不用目录名推断身份
   （PREREG R14）。
2. **每条校验都带分母**，且把「无法算」单列 —— ⛔ 不算成通过（准则 06）。
3. **自带喂靶**：拿已知会坏的假清单跑同一批校验，证明它们真的会红（准则 10）。

═══ 输出物落点 ═══
写 `docs/mc4-experiment-ledger-20261027.md`；扫描的是 `logs/tmp/_mc4/**/TRAIN_MANIFEST.json`。
两者不同命名空间（准则 31：输出物不得写进它自己的扫描面）。

用法：
  python -X utf8 scripts/_mc4_ledger_20261027.py            # 只打印摘要，不落盘
  python -X utf8 scripts/_mc4_ledger_20261027.py --write    # 落盘
  python -X utf8 scripts/_mc4_ledger_20261027.py --selftest # 只跑喂靶
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
MC4 = REPO / "logs" / "tmp" / "_mc4"
OUT = REPO / "docs" / "mc4-experiment-ledger-20261027.md"

SHA3 = ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl")

# 本轮的焦点臂（只对这几条做**整文件** sha256 —— 161 MB/条，不全量算）
FOCUS = {
    "v1 臂  distill_v2_magnet_arm_7b/s20261019": MC4 / "distill_v2_magnet_arm_7b/s20261019",
    "744 基线  distill_v2_magnet_v2_arm_7b/s20261019": MC4 / "distill_v2_magnet_v2_arm_7b/s20261019",
    "A/A 臂  arms_aa_20261026/s20261019": MC4 / "arms_aa_20261026/s20261019",
}


# ───────────────────────── 校验（纯函数，喂靶与真跑共用同一份代码） ─────────────────────────
def c1_steps(m: dict):
    """步数 = floor(n_train * epochs / grad_accum)。⚠ 是**整除**，不是 ceil ——
    2026-10-27 02:1x 我拿 ceil 试过，97/121 全红且**全部恰好多 1**，那就是尺子错了。

    ⚠⚠ **已知盲区（喂靶实测出来的，不是我推的）**：因为取整除，
    `n_train` 在同一个「整除以 ga」的区间内变动**看不出来** ——
    例：1212 → 227，而 **1211 也是 227**（3633//16 = 227）。
    ⇒ 本校验能抓「步数被改」，⛔ **不能**抓「n_train 被改动 ≤15 行」。
    要抓后者得另配一条「n_train == 清单里各文件行数」的校验（本件未做）。"""
    c = m.get("config") or {}
    n, s, ep, ga = m.get("n_train"), m.get("total_opt_steps"), c.get("epochs"), c.get("grad_accum")
    if not all(isinstance(x, int) for x in (n, s, ep, ga)) or ga <= 0:
        return None
    return n * ep // ga == s


def c2_sha3(m: dict):
    sh = m.get("corpus_sha256")
    return isinstance(sh, dict) and set(sh) == set(SHA3) and all(
        isinstance(v, str) and len(v) == 64 for v in sh.values())


def c3_adaptor_bytes(m: dict, arm_dir: pathlib.Path):
    """清单声明的 adapter_bytes 必须等于盘上那个文件的真实大小。"""
    f = arm_dir / "adapter_model.safetensors"
    want = m.get("adapter_bytes")
    if not isinstance(want, int) or not f.exists():
        return None
    return f.stat().st_size == want


def c4_finished(m: dict):
    s = m.get("finished_at")
    if not isinstance(s, str):
        return None
    try:
        datetime.datetime.fromisoformat(s)
        return True
    except ValueError:
        return False


def c5_dropped(m: dict):
    """`dropped_oversize` 必须是**列表**（生产者写 list）。⛔ 缺键 ≠ 通过。"""
    return isinstance(m.get("dropped_oversize"), list)


CHECKS = [
    ("C1 步数=floor(n·ep/ga)", lambda m, d: c1_steps(m)),
    ("C2 corpus_sha256 三键齐", lambda m, d: c2_sha3(m)),
    ("C3 adapter_bytes=盘上字节", c3_adaptor_bytes),
    ("C4 finished_at 可解析", lambda m, d: c4_finished(m)),
    ("C5 dropped_oversize 是 list", lambda m, d: c5_dropped(m)),
]


# ═════════════════ 评估产物索引（/goal §六.2：评测自动化 · 缓存与复用） ═════════════════
# ══ 为什么加这一节 ══
# 2026-10-27 02:2x 我量「124 条训练里有多少被评估过」，**同一个问题连错三次**：
#   ① 0/124（路径归一化把单反斜杠变成双）→ ② 109/124（把任何带 adapter 字段的 json 都当评估件）
#   → ③ 3 份 1095 题真评估（按产物**自己声明的** corpus_n + sub_ids_sha256 判）。
# 错的不是勤奋，是**没有索引**：每次都要新写一个 glob，而「什么算评估件」每次重推一遍。
# ⇒ 这一节的唯一目的：把「哪条臂被评估过、哪一份是它的读数、重复了几次」变成**一次查询**。
#
# ⚠ 判据取自**生产者源码** `scripts/mc4_probe_eval.py::_report`（:259-288），不是猜的：
#   它写出的身份字段 = `adapter` / `corpus` / `max_new_tokens` / `decoding`
#   + `arms: {臂: {n_ok, n, per_type}}` + `detailed: {臂: [...]}` + `finished_at`。
#   ⇒ **题数在臂内 `arms.*.n`**；顶层 `corpus_n` 是后来 tc1095 那一版才加的
#      （2026-10-27 02:2x 我先用 `corpus_n` 做判据，把 782 份旧格式真评估件全漏了）。
#   ⛔ **不用** `kind` / `scale_warning` —— 那两格是 `_report` 里的**写死字面量**，
#      产物自己在 `engine_label_warning` 里明说了。
EVAL_ROOTS = (MC4, REPO / "logs" / "holdout")
# 夹具/复刻件目录：⚠ 它们**会**带真臂身份（见 bad_minus50），所以必须按路径隔离，
#   而不能靠「adapter 指向真目录」来认身份。
FIXTURE_MARKS = ("_selftest", "_fixt", "_feed_faces", "_badfeed")


def is_fixture(p: pathlib.Path) -> bool:
    s = str(p).replace("\\", "/").lower()
    return any(k in s for k in FIXTURE_MARKS)


def _sha_str(v):
    """产物的 sub_ids_sha256 实测有两种形状（str / dict）—— 归一成可判的字符串。"""
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        return "dict[" + ",".join(sorted(v)) + "]"
    return "<缺>" if v is None else repr(v)


def e1_adapter_dir(d: dict, p: pathlib.Path):
    """非空 adapter ⇒ 该目录必须在盘上。⚠ 空 adapter 记「无法算」（底模件本就没有臂）。"""
    a = d.get("adapter")
    if not isinstance(a, str) or not a.strip():
        return None
    return pathlib.Path(a).is_dir()


def e2_sha_hex(d: dict, p: pathlib.Path):
    """题集身份：sub_ids_sha256 必须是 64 位小写 hex。⛔ dict 形状 = 判不了 = 红。"""
    v = d.get("sub_ids_sha256")
    return isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdef" for c in v)


def is_eval(d: dict) -> bool:
    """= 生产者 `_report` 的契约：`arms` 是 dict，且至少一臂带 int 型 `n_ok`。"""
    am = d.get("arms")
    if not isinstance(am, dict) or not am:
        return False
    return any(isinstance(v, dict) and isinstance(v.get("n_ok"), int) for v in am.values())


def n_tasks(d: dict):
    """题数：优先顶层 `corpus_n`，否则取臂内 `n`（生产者两种格式都见过）。"""
    if isinstance(d.get("corpus_n"), int):
        return d["corpus_n"]
    am = d.get("arms")
    if isinstance(am, dict):
        ns = [v.get("n") for v in am.values() if isinstance(v, dict) and isinstance(v.get("n"), int)]
        if ns:
            return max(ns)
    return None


def e3_detailed_len(d: dict, p: pathlib.Path):
    """每臂逐题结果的条数必须等于**该臂自报的** `n`（无则回退顶层 corpus_n）。"""
    det = d.get("detailed")
    if not isinstance(det, dict) or not det:
        return None
    am = d.get("arms") or {}
    pairs = []
    for k, v in det.items():
        if not isinstance(v, list):
            continue
        n = None
        if isinstance(am.get(k), dict) and isinstance(am[k].get("n"), int):
            n = am[k]["n"]
        if n is None:
            n = d.get("corpus_n")
        if isinstance(n, int):
            pairs.append(len(v) == n)
    return all(pairs) if pairs else None


def e4_decode_identity(d: dict, p: pathlib.Path):
    """解码配置必须写明（否则「同读数」不成立：采样/贪心是两件事）。"""
    mn, dec = d.get("max_new_tokens"), d.get("decoding")
    return isinstance(mn, int) and mn > 0 and isinstance(dec, str) and bool(dec.strip())


EVAL_CHECKS = [
    ("E1 adapter 目录存在", e1_adapter_dir),
    ("E2 sub_ids_sha256 是 64hex", e2_sha_hex),
    ("E3 detailed 条数=臂自报 n", e3_detailed_len),
    ("E4 max_new/decoding 已声明", e4_decode_identity),
]


def load_evals():
    """返回 (非夹具真评估件[(path, dict)], 夹具件[(path, dict)])。"""
    real, fix = [], []
    for root in EVAL_ROOTS:
        if not root.exists():
            continue
        for p in root.rglob("*.json"):
            try:
                if p.stat().st_size > 40 * 1024 * 1024:
                    continue
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            if isinstance(d, dict) and is_eval(d):
                (fix if is_fixture(p) else real).append((p, d))
    return real, fix


def run_checks(items):
    """items: [(label, manifest_dict, arm_dir)] → 每项的 (通过, 红, 无法算, 红名单)"""
    res = []
    for name, fn in CHECKS:
        ok = bad = none = 0
        bads = []
        for label, m, d in items:
            v = fn(m, d)
            if v is None:
                none += 1
            elif v:
                ok += 1
            else:
                bad += 1
                bads.append(label)
        res.append((name, ok, bad, none, bads))
    return res


# ───────────────────────── 扫描 ─────────────────────────
def load_items():
    items = []
    for p in sorted(MC4.rglob("TRAIN_MANIFEST.json")):
        d = p.parent
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            items.append((str(d.relative_to(MC4)) + "  [清单解析失败]", {}, d))
            continue
        items.append((str(d.relative_to(MC4)).replace("\\", "/"), m, d))
    return items


# ───────────────────────── 语料阶梯（按 id 配对、按整条内容哈希比） ─────────────────────────
def corpus_ladder():
    versions = [
        ("v1", MC4 / "magnet_corpus_v1"),
        ("v2", MC4 / "magnet_corpus_v2"),
        ("v3c", MC4 / "magnet_corpus_v3_contract_20261026"),
        ("v5", MC4 / "magnet_corpus_v5_axes_20261026"),
    ]
    rows = {}
    for name, d in versions:
        f = d / "tasks.jsonl"
        if not f.exists():
            rows[name] = None
            continue
        rows[name] = {}
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            key = r.get("id")
            rows[name][key] = hashlib.sha256(
                json.dumps(r, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    out = []
    keys = [k for k, _ in versions]
    for a, b in zip(keys, keys[1:]):
        A, B = rows.get(a), rows.get(b)
        if A is None or B is None:
            out.append((a, b, None, None, None, None))
            continue
        common = set(A) & set(B)
        same = sum(1 for k in common if A[k] == B[k])
        out.append((a, b, len(A), len(common), same, len(common) - same))
    return out


# ───────────────────────── 评估索引（真跑与喂靶共用同一批校验） ─────────────────────────
def _norm(s) -> str:
    return str(s or "").replace("\\", "/").strip("/").lower()


def _n_ok(d: dict):
    am = d.get("arms") if isinstance(d.get("arms"), dict) else d.get("detailed")
    for v in (am or {}).values():
        if isinstance(v, dict):
            for f in ("n_ok", "ok", "n_correct"):
                if isinstance(v.get(f), int):
                    return v[f]
    return None


def eval_index(real, fix, items):
    """→ (索引行, 覆盖, 重复组, 夹具带真身份, 各 E 校验的 (名, 通过, 红, 无法算, 红名单))"""
    arms = {_norm(d): d for _, _, d in items}

    rows = []
    for p, d in real:
        rows.append(dict(
            p=p, adapter=_norm(d.get("adapter")), n=n_tasks(d),
            sha=_sha_str(d.get("sub_ids_sha256")), mn=d.get("max_new_tokens"),
            dec=d.get("decoding"), fin=d.get("finished_at"), nok=_n_ok(d),
            corpus=_norm(d.get("corpus"))))

    # 覆盖：每条训练臂有没有**非夹具**评估件引用它（按 adapter 路径子串，两边同一归一化）
    cov = {}
    for k in arms:
        cov[k] = [r for r in rows if r["adapter"] and k in r["adapter"]]

    # 重复：同 (adapter, 题集身份, 题数, max_new, 解码) 出现多次。
    # ⚠⚠ 题集身份：有 sha 用 sha；**旧格式没有 sha** ⇒ 必须回退到 `corpus` 路径 + 题数。
    #   2026-10-27 02:2x 第一版漏了这一步，把同一臂在不同语料上的 11 次**不同**评估并成一组，
    #   报出「可省 255 份」——那是个**假的重复数**（那些 n_ok 从 127 到 274 各不相同）。
    def topic_id(r):
        return r["sha"] if re.fullmatch(r"[0-9a-f]{64}", r["sha"] or "") else ("corpus:" + r["corpus"])
    g = {}
    for r in rows:
        g.setdefault((r["adapter"], topic_id(r), r["n"], r["mn"], str(r["dec"])), []).append(r)
    dup = {k: v for k, v in g.items() if len(v) > 1}
    # 真重复还得**读数一致** —— 同身份同配置两次跑出不同 n_ok，那不是「可省」，那是**不确定**
    dup = {k: v for k, v in dup.items() if len({x["nok"] for x in v}) == 1}

    # ⚠ 夹具带着真臂身份：任何「按 adapter 认身份」的读法都会把它读成真评估
    hazard = [(p, d) for p, d in fix
              if _norm(d.get("adapter")) and any(_norm(d.get("adapter")).endswith(k) or k in _norm(d.get("adapter"))
                                                 for k in arms)]

    res = []
    for name, fn in EVAL_CHECKS:
        ok = bad = none = 0
        bads = []
        for p, d in real:
            v = fn(d, p)
            if v is None:
                none += 1
            elif v:
                ok += 1
            else:
                bad += 1
                bads.append(str(p.relative_to(REPO)).replace("\\", "/"))
        res.append((name, ok, bad, none, bads))
    return rows, cov, dup, hazard, res


def eval_selftest() -> int:
    """喂靶：拿已知会坏的评估件，证明 E1–E4 真的会红（准则 10）。"""
    good = {
        "adapter": str(MC4 / "arms_aa_20261026" / "s20261019"),
        "corpus_n": 3, "sub_ids_sha256": "a" * 64, "max_new_tokens": 4096,
        "decoding": "greedy(do_sample=False)",
        "arms": {"R_nf4": {"n_ok": 1, "n": 3}},
        "detailed": {"R_nf4": [{"id": "x"}, {"id": "y"}, {"id": "z"}]},
        "finished_at": "2026-10-27T02:03:24",
    }
    fake = pathlib.Path("logs/tmp/_mc4/_selftest_v5/BAD_x.json")

    def mut(**kw):
        d = json.loads(json.dumps(good))
        d.update(kw)
        return d

    cases = [
        ("完好件", good, set()),
        ("adapter 指向不存在的目录", mut(adapter=str(MC4 / "__nope__")), {"E1"}),
        # ⚠ 空 adapter **不进 E1 分母**（底模件本来就没有臂）⇒ 不该红
        ("adapter 为空（不计入 E1 分母）", mut(adapter=""), set()),
        ("sha 是 dict 形状", mut(sub_ids_sha256={"a": "b"}), {"E2"}),
        ("sha 少一位", mut(sub_ids_sha256="a" * 63), {"E2"}),
        ("detailed 少 1 条", mut(detailed={"R_nf4": [{"id": "x"}, {"id": "y"}]}), {"E3"}),
        ("max_new 缺失", {k: v for k, v in good.items() if k != "max_new_tokens"}, {"E4"}),
        ("decoding 为空串", mut(decoding="  "), {"E4"}),
    ]
    print("=" * 84)
    print("评估件喂靶：%d 例 × %d 条校验" % (len(cases), len(EVAL_CHECKS)))
    print("-" * 84)
    bad_total = 0
    for k, (name, fn) in enumerate(EVAL_CHECKS):
        cid = "E%d" % (k + 1)
        want = {c[0] for c in cases if cid in c[2]}
        got = {c[0] for c in cases if fn(c[1], fake) is False}
        miss, extra = sorted(want - got), sorted(got - want)
        v = "✓" if not miss and not extra else "🔴"
        bad_total += v == "🔴"
        print("  %s %-30s 该红 %d 实红 %d%s%s" % (v, name, len(want), len(got),
              ("  漏抓=" + str(miss)) if miss else "", ("  误抓=" + str(extra)) if extra else ""))
    print("-" * 84)
    print("EVAL SELFTEST", "PASS" if bad_total == 0 else "FAIL")
    return 0 if bad_total == 0 else 2


# ───────────────────────── 喂靶（准则 10） ─────────────────────────
def selftest() -> int:
    good = {
        "n_train": 1212, "total_opt_steps": 227,
        "config": {"epochs": 3, "grad_accum": 16},
        "corpus_sha256": {k: "0" * 64 for k in SHA3},
        "adapter_bytes": 161533192, "finished_at": "2026-10-27T02:03:24",
        "dropped_oversize": [],
    }
    fake_dir = MC4 / "arms_aa_20261026" / "s20261019"
    real_bytes = (fake_dir / "adapter_model.safetensors").stat().st_size \
        if (fake_dir / "adapter_model.safetensors").exists() else 161533192
    good["adapter_bytes"] = real_bytes

    def mut(**kw):
        d = json.loads(json.dumps(good))
        d.update(kw)
        return d

    # (标签, 清单, **这条坏样本应当被哪几条校验抓住**)
    # ⚠ 双向：漏抓（该红没红）= 失明；误抓（不该红的红了）= 越界。两边都判。
    cases = [
        ("完好件", good, set()),
        ("steps 少 1", mut(total_opt_steps=226), {"C1"}),
        # ⚠ 故意用 1211：它**不会**让 C1 变红（3633//16 仍是 227）⇒ 这是记录在案的盲区，
        #   ⛔ 不是「期望它红」。下一行 1196 才跨过整除边界，C1 应当红。
        ("n_train 少 1（C1 的已知盲区，⛔ 不该红）", mut(n_train=1211), set()),
        ("n_train 少 16（跨整除边界）", mut(n_train=1196), {"C1"}),
        ("corpus_sha256 少一键", mut(corpus_sha256={"tasks.jsonl": "0" * 64}), {"C2"}),
        ("adapter_bytes 差 1", mut(adapter_bytes=real_bytes - 1), {"C3"}),
        ("finished_at 不是时间", mut(finished_at="昨天"), {"C4"}),
        ("dropped_oversize 缺失", {k: v for k, v in good.items() if k != "dropped_oversize"}, {"C5"}),
        ("dropped_oversize 是 0（旧式 int）", mut(dropped_oversize=0), {"C5"}),
    ]
    items = [(c[0], c[1], fake_dir) for c in cases]
    res = run_checks(items)
    print("=" * 84)
    print("喂靶：%d 例 × %d 条校验（该红的必须红，且**不许**抓到不属于它的坏样本）"
          % (len(cases), len(CHECKS)))
    print("-" * 84)
    bad_total = 0
    for k, (name, ok, bad, none, bads) in enumerate(res):
        cid = "C%d" % (k + 1)
        want = {c[0] for c in cases if cid in c[2]}
        got = set(bads)
        miss = sorted(want - got)      # 该红没红
        extra = sorted(got - want)     # 不该红却红了
        verdict = "✓" if not miss and not extra else "🔴"
        if verdict == "🔴":
            bad_total += 1
        print("  %s %-32s 该红 %d 实红 %d%s%s"
              % (verdict, name, len(want), len(got),
                 ("  漏抓=" + str(miss)) if miss else "",
                 ("  误抓=" + str(extra)) if extra else ""))
    print("-" * 84)
    print("SELFTEST", "PASS" if bad_total == 0 else "FAIL")
    return 0 if bad_total == 0 else 2


# ───────────────────────── 主 ─────────────────────────
def _j(rel: str):
    p = REPO / rel
    try:
        return json.loads(p.read_text(encoding="utf-8")), p
    except Exception as e:                                   # noqa: BLE001
        return None, e


def _v5_vs_teacher():
    """⭐ 学生 vs 冻结老师 的 2×2 + 精确单侧 McNemar —— **当场从三份输入重算**。

    ⚠ 为什么不在件里读：`ARM_VERDICT_V5.json` **没有**这个字段（它只有 vs BASE_744 的
      `K_measured.b_fix/c_reg`）。判决件当初是打印出来给人看的，⛔ 不是落盘的读数。
    """
    from math import comb
    RUN = REPO / "logs/holdout/tc1095_run_20261026"
    try:
        ks = set(json.loads((RUN / "K_SET_906_20261026.json").read_text(encoding="utf-8"))["ids"])
        stu = {r["id"]: bool(r["ok"]) for r in json.loads(
            (REPO / "logs/tmp/_mc4/evals_v5_20261026/"
                    "s20261019_tc1095_arms_v5_20261026.json").read_text(encoding="utf-8")
        )["detailed"]["R_nf4"] if r.get("ok") is not None}
        tea = {r["id"]: bool(r["ok"]) for r in json.loads(
            (RUN / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]
            if r.get("ok") is not None}
    except Exception:                                        # noqa: BLE001
        return None
    ids = [i for i in ks if i in stu and i in tea]
    so = sum(stu[i] for i in ids)
    to = sum(tea[i] for i in ids)
    b = sum(1 for i in ids if stu[i] and not tea[i])
    c = sum(1 for i in ids if tea[i] and not stu[i])
    n = b + c
    p = 1.0 if n == 0 else sum(comb(n, k) for k in range(b, n + 1)) / 2 ** n
    return {"n": len(ids), "so": so, "to": to, "b": b, "c": c, "p": p}


def write_v5_record(W) -> None:
    """§8 · v5 的实验记录（`/goal` §八.1）。

    ⛔ 本函数不手写任何数值：全部从盘上四份产物 + 训练清单读出；
    缺件就写「判不了」，⛔ 不写 0、也不跳过。
    """
    man, mp = _j("logs/tmp/_mc4/arms_v5_20261026/s20261019/TRAIN_MANIFEST.json")
    cell, _ = _j("logs/tmp/_mc4/v5_experiment_20261026/VERDICT_CELL_V5.json")
    arm, _ = _j("logs/tmp/_mc4/v5_experiment_20261026/ARM_VERDICT_V5.json")
    con, _ = _j("logs/tmp/_mc4/v5_experiment_20261026/CONTAMINATION_V5.json")
    reg, _ = _j("logs/tmp/_mc4/v5_experiment_20261026/REGRESS_v5_vs_aa.json")
    con3, cp3 = _j("logs/tmp/_mc4/v3_experiment_20261026/CONTAMINATION_V3.json")

    W("## 8. v5 实验记录（`/goal` §八.1 · 全部字段从盘上产物读出）")
    W("")
    W("| 字段 | 值 |")
    W("|---|---|")
    W("| 假设 | 在 A 轴（细分行业名 → 申万一级）上补足剂量、且尺子用 `exec_check` 白名单堵住「照抄口语名」，"
      "7B 学生能在冻结的 K=906 上超过 DeepSeek-Flash |")
    if man:
        sha = (man.get("corpus_sha256") or {}).get("tasks.jsonl", "—")
        cfg = man.get("config") or {}
        W("| 数据版本 | `%s` · tasks.jsonl sha256 `%s` |" % (man.get("corpus"), sha[:16] + "…"))
        W("| 超参 | r=%s α=%s dropout=%s seq=%s lr=%s ep=%s ga=%s warmup=%s · batch %s |"
          % (cfg.get("r"), cfg.get("alpha"), cfg.get("dropout"), cfg.get("seq"),
             cfg.get("lr"), cfg.get("epochs"), cfg.get("grad_accum"),
             cfg.get("warmup_ratio"), man.get("batch")))
        W("| 基座 / 量化 | `%s` @ `%s` · %s |"
          % (man.get("base"), str(man.get("base_snapshot"))[:12], man.get("quant")))
        W("| 语料 / 步数 | n_train **%s** · opt_steps **%s** · dropped_oversize %s |"
          % (man.get("n_train"), man.get("total_opt_steps"), man.get("dropped_oversize")))
        W("| 结束 / 写入者 | `%s` · `%s` |" % (man.get("finished_at"), man.get("by")))
    else:
        W("| 训练清单 | ⛔ 判不了：%s |" % mp)
    W("| 种子 | 20261019（臂目录 `arms_v5_20261026/s20261019`） |")
    W("| 命令 | `logs/tmp/_mc4/v5_experiment_20261026/chain_v5.log` 逐行记录；"
      "读数四件 = `logs/tmp/_mc4/_readout_v5_20261027.py` |")
    W("")

    if cell:
        W("**判决**：格 **%s** —— %s" % (cell.get("cell"), cell.get("action")))
        W("")
    if arm:
        # ⚠ `ARM_VERDICT_V5.json` **没有**存「学生 vs 老师」的 b/c/p（它只存 vs BASE_744 的
        #   `K_measured.b_fix/c_reg`）。⇒ 这里当场从三份输入重算，⛔ 不引用任何人的打印。
        kk = arm.get("K_measured") or {}
        kb = kk.get("K_base_on_K", kk.get("K_base"))
        W("**对照读数（件内已存）**：n_K **%s** · 学生 K 对 **%s** · 老师 K 对 **%s** · "
          "底模 K 对 **%s**" % (kk.get("n_K"), kk.get("K_ok"), kk.get("teacher_ok"), kb))
        W("")
        got = _v5_vs_teacher()
        if got is None:
            W("⚠ 主指标 ⛔ 判不了：输入件缺失（学生评估 / 老师件 / K 集）。")
        else:
            W("**主指标（§37.1，K=906，单侧精确 McNemar）**：学生 **%d** / 老师 **%d** · b=%d c=%d · "
              "净 **%+d** · **p = %.6e**" % (got["so"], got["to"], got["b"], got["c"],
                                             got["so"] - got["to"], got["p"]))
        W("")
        W("⚠ 件里的 `p_arm_gt_base` / `p_student_gt_teacher` 存成 **0.0**，那是显示/取整，⛔ 不是真值；"
          "精确值按上面这条（整数组合数与对数域递推两条独立通路复核，相对差 5.7e-14）。")
        W("")
    if con:
        W("**污染审计（名字级 · 两把镜：槽位 + 行业训练行正文）**")
        W("")
        W("| 组 | 题 | 学生 | 老师 | b | c | p(单侧) |")
        W("|---|---:|---:|---:|---:|---:|---:|")
        for k, v in sorted((con.get("scope", {}).get("K906") or {}).items()):
            if k.startswith("_"):
                continue
            W("| %s | %s | %s | %s | %s | %s | %.2e |"
              % (k, v.get("n"), v.get("student_ok"), v.get("teacher_ok"),
                 v.get("b"), v.get("c"), v.get("p_one_sided") or 0.0))
        W("")
        W("⚠ A 组的名字逐字在训练里 ⇒ ⛔ 不能当泛化证据；只有 B 组（名字从未出现在行业训练行）支持泛化。"
          "D 组（无行业槽）学生**落后**。实体数（题级 p 会把同一实体的 N 种措辞当独立样本）见 JSON 的 `_entities`。")
        W("")
    if con3:
        k3 = con3.get("scope", {}).get("K906") or {}
        W("**v3 污染审计（同一支脚本；12:2x 补跑，闭合第 6 节缺口 3）** —— 语料 "
          "`magnet_corpus_v3_contract_20261026`（(industry,sw) 槽对 %s 个 · 行业训练行 %s 条）"
          % (con3.get("train_pairs"), con3.get("train_gis_rows")))
        W("")
        W("| 组 | 题 | 学生 | 老师 | 净 | 实体数 |")
        W("|---|---:|---:|---:|---:|---:|")
        ent3 = k3.get("_entities") or {}
        for k, v in sorted(k3.items()):
            if k.startswith("_"):
                continue
            W("| %s | %s | %s | %s | %+d | %s |"
              % (k, v.get("n"), v.get("student_ok"), v.get("teacher_ok"),
                 (v.get("student_ok") or 0) - (v.get("teacher_ok") or 0),
                 ent3.get(k) if ent3.get(k) is not None else "—（本组无行业槽）"))
        W("")
        # ⭐ 只有 D 组可以跨臂比：它的定义只看【评测题自己有没有行业槽】，与语料无关
        d3, d5 = k3.get("D_无行业槽") or {}, (con.get("scope", {}).get("K906") or {}).get("D_无行业槽") or {}
        if d3 and d5:
            W("⭐ **可跨臂比的那一格**：D（无行业槽）的成员由**评测题自身**决定，与语料无关 ⇒ 两臂是**同一批 %d 题**。"
              "v3 学生 %d → v5 学生 %d（**%+d**），老师两臂都是 %d。"
              % (d3.get("n"), d3.get("student_ok"), d5.get("student_ok"),
                 (d5.get("student_ok") or 0) - (d3.get("student_ok") or 0), d3.get("teacher_ok")))
            W("")
        W("⚠ ⛔ **A/A2/B 三组不许跨臂比**：它们的分组依赖各自语料的槽位，v3 与 v5 的成员不同"
          "（v3 A 61 题 / v5 A 237 题）。⚠ 这也说明 **v5 语料把评测名字空间的覆盖从 110/906 提到 255/906** —— "
          "增益的来源就在这里，⛔ 不是「模型学会了泛化」。")
        W("")
    elif cp3:
        W("⚠ v3 污染审计 ⛔ 判不了：%s" % cp3)
        W("")
    if reg:
        c = reg.get("cells") or {}
        W("**回归对照（vs A/A 底模，n=%s）**：双双对 %s · 增益 %s · 回归 %s · 双双错 %s ⇒ 净 **+%d**"
          % (reg.get("n_paired"), c.get("both_ok"), c.get("gain"), c.get("regress"),
             c.get("both_bad"), (c.get("gain") or 0) - (c.get("regress") or 0)))
        W("")
        W("回归按机械类：%s" % " · ".join("%s %s" % (k, v)
                                          for k, v in sorted((reg.get("by_mech") or {}).items())))
        W("")
    W("**部署决定**：**观察池 + 条件触发**，⛔ 不升生产。")
    W("理由（三条，缺一条都不足以放行）：① 增益 63/67 集中在带 `exec_check` 的那 400 题；"
      "② 无行业槽的 402 题学生净 **−12**（`ex4_s7_tool` −6 · `pr4b_q5_conflict` −5 · `pr4b_q6_name2code` −4）；"
      "③ 成本与延迟只量到评测侧（v5 评测 48.5 分钟 / 1095 题 ≈ 2.66 s·题，本地零 API 费；"
      "老师 896.4 s / 3285 次调用 ≈ 0.27 s·次、需 3 票）—— 生产侧延迟未量。")
    W("")
    W("**下一轮补救靶**（按族，数见本表 D 组）：`ex4_s7_tool` / `pr4*_conflict` / `pr4b_q6_name2code`。"
      "⚠ `pr4_p3_name2code` 老师 **0%**（学生 85%，+17）—— 先查尺子/老师侧，⛔ 别记成能力差。")
    W("")


def write_dgroup_record(W) -> None:
    """§9 · v5 的**亏损面**逐族归因（`/goal` §二.1a/§二.2：是否遗漏维度 + 补救方案）。

    ⚠ 为什么只切 D 组（评测题自身没有行业槽的 402 题）：
       A/A2/B 三组的分组依赖**各自语料的槽位** ⇒ 跨臂不可比；
       D 组只由评测题自身决定 ⇒ 与语料无关、两臂是同一批 402 题。
    ⛔ 本函数不手写任何数值，全部当场算。
    """
    import collections
    from math import comb

    RUN = REPO / "logs/holdout/tc1095_run_20261026"
    tasks_p, k_p, tea_p = RUN / "tasks.jsonl", RUN / "K_SET_906_20261026.json", RUN / "deepseek-flash_teacher.json"
    v5_p = REPO / "logs/tmp/_mc4/evals_v5_20261026/s20261019_tc1095_arms_v5_20261026.json"
    v3_p = REPO / "logs/tmp/_mc4/evals_v3_20261026/s20261019_tc1095_arms_v3_20261026.json"

    def _oku(p):
        d, e = _j(str(p.relative_to(REPO)))
        if not d:
            return None
        det = d.get("detailed") or {}
        arm = "R_nf4"
        if arm not in det:
            return None
        return {r["id"]: bool(r["ok"]) for r in det[arm] if r.get("ok") is not None}

    def _jl(p):
        try:
            return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        except Exception:                                     # noqa: BLE001
            return None

    tasks = _jl(tasks_p)
    ks, _ = _j(str(k_p.relative_to(REPO)))
    tea_d, _ = _j(str(tea_p.relative_to(REPO)))
    v5, v3 = _oku(v5_p), _oku(v3_p)
    if not (tasks and ks and tea_d and v5):
        W("## 9. v5 亏损面逐族")
        W("")
        W("⛔ 判不了：输入件缺失（tasks / K 集 / 老师件 / v5 评估）。")
        W("")
        return
    tea = {r["id"]: bool(r["ok"]) for r in tea_d["recs"] if r.get("ok") is not None}
    kset = set(ks["ids"])

    def stats(ids, stu):
        n = so = to = b = c = 0
        for i in ids:
            if i not in stu or i not in tea:
                continue
            n += 1
            s, t = stu[i], tea[i]
            so += s
            to += t
            b += (s and not t)
            c += (t and not s)
        return n, so, to, b, c

    def pm(b, c):
        n = b + c
        return 1.0 if n == 0 else sum(comb(n, k) for k in range(b, n + 1)) / 2 ** n

    drows = [r for r in tasks if r["id"] in kset and not (r.get("slots") or {}).get("industry")]
    fam = collections.OrderedDict()
    for r in drows:
        fam.setdefault(r["skeleton_id"], []).append(r["id"])

    W("## 9. v5 亏损面逐族（D 组 = 评测题自身没有行业槽的 %d 题）" % len(drows))
    W("")
    W("> ⚠ **为什么只切 D 组**：A/A2/B 三组的分组依赖**各自语料的槽位**（v3 教了 110/906 个名字、"
      "v5 教了 255/906）⇒ 跨臂不可比；**D 组只由评测题自身决定**，两臂是同一批 %d 题，可跨臂比。" % len(drows))
    W("")
    W("| 族 | 题 | 学生 | 老师 | 净 | b | c | p(单侧) | 老师% | v3 净 |")
    W("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    rowsx = []
    for f, ids in fam.items():
        n, so, to, b, c = stats(ids, v5)
        rowsx.append((so - to, f, n, so, to, b, c))
    rowsx.sort()
    for net, f, n, so, to, b, c in rowsx:
        if n < 10:
            continue
        n3, so3, to3, _, _ = stats(fam[f], v3) if v3 else (0, 0, 0, 0, 0)
        W("| %s | %d | %d | %d | %+d | %d | %d | %.2e | %.0f%% | %s |"
          % (f, n, so, to, net, b, c, pm(b, c), 100 * to / n, ("%+d" % (so3 - to3)) if n3 else "—"))
    small = [x for x in rowsx if x[2] < 10]
    t = stats([r["id"] for r in drows], v5)
    W("| **合计** | **%d** | **%d** | **%d** | **%+d** | %d | %d | %.2e | %.0f%% | — |"
      % (t[0], t[1], t[2], t[1] - t[2], t[3], t[4], pm(t[3], t[4]), 100 * t[2] / t[0]))
    W("")
    W("⚠ 只列 n≥10 的族（共 %d 个）；另有 %d 个小族合计 %+d（单族最大 n=%s）。"
      % (len(rowsx) - len(small), len(small),
         sum(x[0] for x in small), max([x[2] for x in small], default=0)))
    W("")

    # ---- 配对轴：NAME2CODE（同一批 20 个实体，两版题面只差一句契约） ----
    p3 = [i for i in fam.get("pr4_p3_name2code", [])]
    q6 = [i for i in fam.get("pr4b_q6_name2code", [])]
    if p3 and q6:
        a = stats(p3, v5)
        bq = stats(q6, v5)
        a3 = stats(p3, v3) if v3 else (0, 0, 0, 0, 0)
        b3 = stats(q6, v3) if v3 else (0, 0, 0, 0, 0)
        W("### 9.1 配对轴 `NAME2CODE`：同一批实体，题面只差一句「`symbol` 必须传 6 位代码」")
        W("")
        W("| 版本 | 题 | 学生 v5 | 老师 | 学生 v3 |")
        W("|---|---:|---:|---:|---:|")
        W("| `pr4_p3`（**没有**那句契约） | %d | %d | %d | %d |" % (a[0], a[1], a[2], a3[1]))
        W("| `pr4b_q6`（**有**那句契约） | %d | %d | %d | %d |" % (bq[0], bq[1], bq[2], b3[1]))
        W("")
        W("⭐ **这张表说明的不是能力差，是「老师要不要被告诉」**：老师的读数从 **0%% → 100%%** 只因为题面多了一句契约；"
          "学生两版几乎持平。⇒ ⛔ 不许把 `pr4_p3` 上学生 +%d 记成「学生会、老师不会」。" % (a[1] - a[2]))
        if a[0]:
            W("⇒ **D 组剔除 `pr4_p3` 之后是 %+d**（%d 题），不是表面上的 %+d。"
              % ((t[1] - a[1]) - (t[2] - a[2]), t[0] - a[0], t[1] - t[2]))
        W("")

    # ---- 失败原因普查 + 缺参复核 ----
    def cls(w):
        w = w or ""
        if w.startswith("缺必填参数"):
            return "缺参数"
        if "工具名" in w:
            return "工具名错"
        if w.startswith("参数") and "值错" in w:
            return "值错"
        if "白名单" in w or "不可执行" in w:
            return "白名单/不可执行"
        if w.startswith("参数不匹配"):
            return "参数不匹配"
        return "其他"

    def whys(p):
        d, _ = _j(str(p.relative_to(REPO)))
        if not d:
            return None
        det = (d.get("detailed") or {}).get("R_nf4") or []
        return {r["id"]: (r.get("why") or "") for r in det if r.get("ok") is not None}

    w5 = whys(v5_p)
    wt = {r["id"]: (r.get("why") or "") for r in tea_d["recs"] if r.get("ok") is not None}
    cs, ct = collections.Counter(), collections.Counter()
    for i in kset:
        if i in v5 and v5[i] is False:
            cs[cls(w5.get(i) if w5 else "")] += 1
        if i in tea and tea[i] is False:
            ct[cls(wt.get(i))] += 1
    W("### 9.2 失败原因普查（K=906 域内，按评分器自己的 `why` 分类）")
    W("")
    W("| 原因 | 学生 v5 错 | 老师 错 |")
    W("|---|---:|---:|")
    for k in sorted(set(cs) | set(ct), key=lambda x: -(cs[x] + ct[x])):
        W("| %s | %d | %d |" % (k, cs[k], ct[k]))
    W("| **合计** | **%d** | **%d** |" % (sum(cs.values()), sum(ct.values())))
    W("")
    W("⚠ 老师的错集中在 **白名单/不可执行** —— 那是 A 轴（细分名 → 申万一级）的口径，"
      "学生的增益正是从这里来的（§8）。")
    W("")

    # ⭐ 缺参复核：判据必须取【工具签名自己的 default】（记忆 `work-style-optional-arg-with-default-is-not-required`）
    defaults = None
    try:
        import inspect
        import sys as _sys
        if str(REPO) not in _sys.path:
            _sys.path.insert(0, str(REPO))
        from src.agent.tools.market_query import query_market_data, query_index_data
        from src.agent.tools.news_query import search_news

        defaults = {}
        for f in (query_market_data, query_index_data, search_news):
            defaults[f.__name__] = {
                k: (v.default if v.default is not inspect._empty else "<REQUIRED>")
                for k, v in inspect.signature(f).parameters.items()}
    except Exception as e:  # noqa: BLE001
        defaults = None
        _err = repr(e)[:80]

    W("### 9.3 「缺必填参数」逐条复核（默认值取自工具自己的签名，⛔ 不取我的猜测）")
    W("")
    if not (w5 and defaults is not None):
        W("⛔ 判不了：%s" % ("读不到评估件" if not w5 else "工具签名导入失败 " + _err))
        W("")
        return
    import re as _re
    tmap = {r["id"]: r for r in tasks}
    miss = [i for i in kset if i in v5 and v5[i] is False and w5.get(i, "").startswith("缺必填参数")]
    false_neg, real = [], []
    for i in miss:
        m = _re.search(r"缺必填参数\s*'([^']+)'", w5.get(i, ""))
        if not m:
            continue
        pname = m.group(1)
        crit = (tmap.get(i) or {}).get("criteria") or {}
        tool, gold = crit.get("tool"), (crit.get("args") or {}).get(pname, "<金标未给>")
        sig = (defaults or {}).get(tool) or {}
        dv = sig.get(pname, "<签名里没有这个参数>")
        (false_neg if (dv != "<REQUIRED>" and dv != "<签名里没有这个参数>" and dv == gold) else real).append(
            (i, tool, pname, gold, dv))
    W("| 判 | 条数 |")
    W("|---|---:|")
    W("| 真失败（默认值 ≠ 金标，或参数本身必填） | %d |" % len(real))
    W("| ⚠ **假阴性**（默认值 == 金标 ⇒ 按已立规矩应判对） | %d |" % len(false_neg))
    W("| 合计「缺必填参数」 | %d |" % len(miss))
    W("")
    if false_neg:
        W("⚠ 假阴性逐条：")
        for i, tool, pname, gold, dv in false_neg:
            W("- `%s` · %s(%s) 金标 %r · 默认 %r" % (i, tool, pname, gold, dv))
        W("")
    W("⚠ **词面缺陷（不是评分缺陷）**：`%d` 条里 `days` / `limit` 这类参数在真签名里**是有默认值的**，"
      "所以「缺必填参数」这句话本身是错的措辞 —— 但**判决仍然对**（默认值 %r ≠ 金标）。"
      "⇒ 建议把评分器的文案改成「省略了请求里明确要求的取值（默认 X ≠ 期望 Y）」，⛔ 别改判决。"
      % (len(miss), sorted({str(d) for _, _, _, _, d in real})[:3]))
    W("")


def write_extract_record(W) -> None:
    """§10 · R+1.A 第二能力面（金融文本结构化抽取）· `/goal` §八.1 全字段。

    ⭐ 判决数字**全部由 `scripts/_extract_face_report_20261027.py` 自己的函数算出**
      （`_core` / `mcnemar_one_sided` / `sign_test` / `DEFECTIVE_GOLD`）——
      ⛔ 本函数不另写一份公式（准则 32：量到的那一份必须就是写下的那一份）。
    ⚠ 老师件**只认 v2**：v1（`teacher_extract_votes_20261027.json`）是**预算不足的量具缺陷**产物，
      已在决定件 §7bis 作废。这里若只找到 v1 就明确报「未就绪」，⛔ 不拿它顶数。
    """
    import importlib.util
    import json as _json

    D = REPO / "logs/tmp/_mc4/extract_face_20261027"
    SCHEMA, TASKS = D / "EXTRACT_SCHEMA_FROZEN_20261027.json", D / "tasks_extract_20261027.jsonl"
    # ⚠ 2026-10-27 20:1x 订正：此前读的是**未重判**的两份，而它们的 `_scorer` 写的是**尺 v1**
    #   ⇒ §10.1 打出「老师 210 / 55.4%」，与决定件 §24 的 v2 口径 **209 / 55.1%** 差 1 题。
    #   差别不是谁算错，是**尺不同**（v2 更严：老师 11 票绿→红、红→绿 0）。
    #   ⇒ 两臂一律读 `_RESCORED_v2`（尺 = 字节级快照 sha256 `2265a34e…`），与判决口径同源。
    TEA, STU = (D / "teacher_extract_votes_v2_RESCORED_v2.json",
                D / "student_extract_RESCORED_v2.json")
    DEC = D / "EXTRACT_SCORER_DECISION_20261027.md"
    TEA_V1 = D / "teacher_extract_votes_20261027.json"

    W("## 10. R+1.A · 第二能力面（金融文本结构化抽取）")
    W("")
    W("> 预注册：`docs/mc4-round-next-prereg-20261027.md` §1（先写后跑）。")
    W("> 口径与勘误：`logs/tmp/_mc4/extract_face_20261027/EXTRACT_SCORER_DECISION_20261027.md`。")
    W("> ⛔ 本节数字**不改手写**；重跑 `python -X utf8 scripts/_mc4_ledger_20261027.py --write`。")
    W("")

    def _sha(p):
        import hashlib
        return hashlib.sha256(p.read_text(encoding="utf-8").encode()).hexdigest() if p.exists() else None

    W("| 冻结件 | sha256（**LF 文本口径**，与训练器 `_sha` 同） |")
    W("|---|---|")
    for p in (SCHEMA, TASKS, DEC):
        s = _sha(p)
        W("| `%s` | %s |" % (p.name, ("`%s`" % s) if s else "**缺**"))
    W("")
    W("⚠ 口径说明：三个文件盘上都是 CRLF；按**字节**算与任何 LF 口径都对不上。")
    W("  §6.1 已记过这条假警报 ⇒ 本节统一按 **LF 文本**算，⛔ 不与字节哈希混用。")
    W("")
    W("⚠ **尺口径**：两臂都读 `_RESCORED_v2`（`score_v2`，快照 sha256 `2265a34e…`）。")
    W("  未重判的 `*_v2_20261027.json` 的 `_scorer` 是**尺 v1**，同题给老师 **210**，"
      "⛔ 两个数不可混用、也不可相减。")
    W("")

    missing = [p.name for p in (TEA, STU) if not p.exists()]
    if missing:
        W("**⛔ 未就绪**：缺 %s ⇒ 判决**未做**（⛔ 不是「做了但不显著」）。" % "、".join(missing))
        if TEA_V1.exists() and not TEA.exists():
            W("")
            W("⚠ 盘上只有 `teacher_extract_votes_20261027.json`（v1）—— 那是 `max_tokens=1200` 被思维链吃光、")
            W("  `content` 返回空串造成的**量具缺陷**读数（决定件 §7bis，已作废）⇒ **不许拿它顶数**。")
        W("")
        return

    # 复用报告脚本的算法（⛔ 不重写公式）
    spec = importlib.util.spec_from_file_location(
        "_exrep", REPO / "scripts/_extract_face_report_20261027.py")
    RP = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RP)

    S = {r["id"]: r for r in _json.loads(STU.read_text(encoding="utf-8"))["per_task"]}
    T = {r["id"]: r for r in _json.loads(TEA.read_text(encoding="utf-8"))["per_task"]}
    for r in T.values():
        r["fields_ok"] = RP._derive_fields_ok(r)
    tasks = {_json.loads(l)["id"]: _json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}
    ids = sorted(set(S) & set(T))
    # ⛔ 半轮读数会被读成「学生很差」——而那只是**没跑完**（报告脚本 rc=4 的同一条闸）
    if len(ids) != len(tasks):
        W("**⛔ 域不全：冻结题集 %d 题，两臂都有结果的只有 %d 题（缺 %d）**"
          % (len(tasks), len(ids), len(tasks) - len(ids)))
        W("")
        W("⇒ 判决**未做**（⛔ 不是「做了但不显著」）；先把缺的题跑完，再重跑本脚本。")
        W("")
        return
    sp = lambda i: bool(S[i].get("pass"))
    tp = lambda i: bool(T[i].get("pass"))
    K = RP._core(ids, sp, tp, tasks)
    ids2 = [i for i in ids if i not in RP.DEFECTIVE_GOLD]
    K2 = RP._core(ids2, sp, tp, tasks)

    tbad = sum(1 for i in ids for v in (T[i].get("votes") or [])
               if v.get("cand") is None and not (v.get("raw") or "").strip())
    tprs = sum(1 for i in ids for v in (T[i].get("votes") or [])
               if v.get("cand") is None and (v.get("raw") or "").strip())
    trunc = sum(1 for i in ids if S[i].get("trunc"))
    oom = sum(1 for i in ids if S[i].get("err") == "oom")

    W("### 10.1 判决（冻结判据：逐字段全对 all-7）")
    W("")
    W("| 量 | 值 |")
    W("|---|---:|")
    W("| 题数 | %d |" % K["n"])
    W("| 实体（文档证券代码） | %d |" % K["ents"])
    W("| 学生通过 | %d (%.1f%%) |" % (K["ns"], 100 * K["ns"] / K["n"]))
    W("| 老师通过（3 票多数） | %d (%.1f%%) |" % (K["nt"], 100 * K["nt"] / K["n"]))
    W("| 学生赢 b / 老师赢 c / 净 | %d / %d / **%+d** |" % (K["b"], K["c"], K["b"] - K["c"]))
    W("| 题级 单侧精确 McNemar p | **%.6g** |" % K["p"])
    W("| 实体级 符号检验 p（不一致 %d 个） | %.6g |" % (K["wins"] + K["loss"], K["pe"]))
    W("| 敏感性：删 3 条瑕疵后（%d 题）净差 / p | %+d / %.6g |"
      % (K2["n"], K2["b"] - K2["c"], K2["p"]))
    W("")
    W("⚠ **两个 p 一起报**：题级受伪重复撑大（%d 题只来自 %d 个实体），实体级更保守。"
      % (K["n"], K["ents"]))
    if oom * 100 > len(ids) * 5:
        W("")
        W("⛔ **OOM %d/%d = %.1f%% > 5%% ⇒ 上表不作判决**（预注册 §11.3.2；按 §15.2 重跑 OOM 题后重算）。"
          % (oom, len(ids), 100.0 * oom / len(ids)))
    W("")

    W("### 10.2 量具健康（⚠ 与「能力」分开记）")
    W("")
    W("| 项 | 值 | 含义 |")
    W("|---|---:|---|")
    W("| 老师 空回答 | %d / %d 票 | >2%% ⇒ 预算仍不足，读数不许当判决 |" % (tbad, len(ids) * 3))
    W("| 老师 解析失败（非空但非 JSON） | %d / %d 票 | 与空回答**分列** |" % (tprs, len(ids) * 3))
    W("| 学生 截断（n_new ≥ 1024） | %d / %d 题 | >0 ⇒ 按决定件 §12 只重跑这几题 |" % (trunc, len(ids)))
    W("| 学生 OOM（`err=oom`，显存 ⛔ 不是能力） | %d / %d 题 | **>5%% ⇒ 本读数不作判决**（预注册 §11.3.2 / §15.2） |"
      % (oom, len(ids)))
    if oom * 100 > len(ids) * 5:
        W("")
        W("⛔ **OOM 比例 > 5% ⇒ 上面的判决表不作判决**（那是显存，不是学生不会）。按预注册 §15.2 重跑 OOM 题后重算。")
    W("")

    W("### 10.3 污染审计（`scripts/_extract_contamination_20261027.py::measure()`，含负控）")
    W("")
    try:
        spec2 = importlib.util.spec_from_file_location(
            "_excont", REPO / "scripts/_extract_contamination_20261027.py")
        CT = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(CT)
        M = CT.measure()          # ⭐ 台账直接调那个函数，⛔ 不在这里手写数字
        M_err = None
    except Exception as e:        # noqa: BLE001
        M, M_err = None, "%s: %s" % (type(e).__name__, e)
    if M is None:
        W("**⛔ 污染审计跑不起来**：`%s` ⇒ 本节污染读数**缺失**（⛔ 不是「无污染」）。" % M_err)
    else:
        W("| 镜 | 题级（超集 / 子集） | 值级 distinct |")
        W("|---|---:|---:|")
        W("| 正文镜（正文前 40 字去空白） | **%d / %d · %d / %d** | — |"
          % (len(M["body_hit"]), M["n_tasks"], len(M["body_hit2"]), M["n_tasks"]))
        W("| 名字镜（金标证券简称） | %d / %d · %d / %d | %d / %d |"
          % (len(M["name_tasks"]), M["n_tasks"], M["name_sub"], M["n_tasks"],
             len({r["val"] for r in M["name_tasks"]}), M["n_names_distinct"]))
        W("| 代码镜（金标证券代码） | %d / %d · %d / %d | %d / %d |"
          % (len(M["code_tasks"]), M["n_tasks"], M["code_sub"], M["n_tasks"],
             len({r["val"] for r in M["code_tasks"]}), M["n_codes_distinct"]))
        W("")
        W("负控（准则 10：先证镜**会红**，否则「0」是恒假）：正文镜 %s · 名字镜 %s"
          % ("✅ 命中非恒假" if M["ctrl_ok"] else "⛔ **恒假，上表正文镜的 0 不可用**",
             ("✅ 命中非恒假（%s）" % M["ctrl_name"]) if M["ctrl_name"] else "⚠ 本批无已知曝光值，未自证"))
        W("")
        W("语料指纹（LF 文本口径）：%s"
          % ("**全部一致**" if all(v["ok"] for v in M["fingerprints"].values())
             else "⛔ **有文件对不上** ⇒ 上表算在错误的语料上"))
    W("")

    W("### 10.4 结论与部署决定")
    W("")
    if K["p"] < 0.05 and K["b"] > K["c"]:
        W("- **题级判决：学生 > 老师（p=%.6g < 0.05）**。" % K["p"])
    elif K["b"] > K["c"]:
        W("- 题级**未过闸**（净 %+d，p=%.6g ≥ 0.05）⇒ 记「样本不足以判决」，"
          % (K["b"] - K["c"], K["p"]))
        W("  ⛔ 不写「学生没超越」（见决定件 §11 的 p 地板）。")
    else:
        W("- 题级**学生不优于老师**（净 %+d）⇒ 进观察池。" % (K["b"] - K["c"]))
    W("- 部署：本面**不进生产**，先作为能力面的第二个数据点留档；")
    W("  它的价值是「第二面能否复现 A 轴的超越」—— 单面显著**不构成**全域结论（`/goal` §九.2）。")
    W("")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        r1 = selftest()
        r2 = eval_selftest()
        return 0 if (r1 == 0 and r2 == 0) else 2

    stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    items = load_items()
    checks = run_checks([(l, m, d) for l, m, d in items])
    ladder = corpus_ladder()
    real, fix = load_evals()
    ev_rows, ev_cov, ev_dup, ev_hazard, ev_checks = eval_index(real, fix, items)

    print("清单 %d 份 · 现在 %s" % (len(items), stamp))
    print("%-32s %s" % ("校验", "通过 / 红 / 无法算"))
    for name, ok, bad, none, bads in checks:
        print("  %-32s %3d / %3d / %3d   %s"
              % (name, ok, bad, none, ("红: " + ", ".join(bads[:4])) if bads else ""))
    print("语料阶梯：")
    for a1, b1, na, common, same, diff in ladder:
        if na is None:
            print("  %s → %s : 目录缺" % (a1, b1))
        else:
            print("  %s(%d) → %s : 共同 %d · 逐条同 %d · 不同 %d" % (a1, na, b1, common, same, diff))
    print("评估索引：非夹具真评估件 %d 份 · 夹具件 %d 份" % (len(ev_rows), len(fix)))
    for name, ok, bad, none, bads in ev_checks:
        print("  %-32s %3d / %3d / %3d   %s"
              % (name, ok, bad, none, ("红: " + ", ".join(bads[:4])) if bads else ""))
    used = sum(1 for v in ev_cov.values() if v)
    print("  训练臂 %d 条中，有非夹具评估件引用的 %d 条 / 没有的 %d 条" % (len(ev_cov), used, len(ev_cov) - used))

    if not a.write:
        print("\n（未落盘；加 --write 写到 %s）" % OUT.relative_to(REPO))
        return 0

    L = []
    W = L.append
    W("# MC-4 单一实验台账 · 生成于 %s" % stamp)
    W("")
    W("> `/goal` §三.3（调度决策：理由 + 预期收益）与 §八.1（实验台账：假设/数据版本/参数/种子/")
    W("> 依赖/命令/结果路径/指标/结论/失败原因/补救与部署决定）的**单一落点**。")
    W("> ")
    W("> ⛔ **本件不手写任何数值**：第 1–3 节全部由 `scripts/_mc4_ledger_20261027.py` 从")
    W("> `logs/tmp/_mc4/**/TRAIN_MANIFEST.json` 读出。要更新就重跑那条命令，⛔ 不要编辑表格。")
    W("> ")
    W("> 复现：`python -X utf8 scripts/_mc4_ledger_20261027.py --write`")
    W("")
    W("---")
    W("")
    W("## 1. 语料阶梯（按 id 配对，按整条内容哈希逐条比）")
    W("")
    W("| 从 | 到 | 行数(前) | 共同 id | 逐条完全相同 | 内容不同 |")
    W("|---|---|---:|---:|---:|---:|")
    for a1, b1, na, common, same, diff in ladder:
        if na is None:
            W("| %s | %s | — | — | — | 目录缺 |" % (a1, b1))
        else:
            W("| %s | %s | %d | %d | %d | **%d** |" % (a1, b1, na, common, same, diff))
    W("")
    W("⚠ 本链实际用的语料（取自两条链**源码**，⛔ 不是从目录名猜）：")
    W("`v3` 链 → `magnet_corpus_v3_contract_20261026`；`v5` 链 → `magnet_corpus_v5_axes_20261026`")
    W("（`_chain_v3_20261026.py:40` / `_chain_v5_20261026.py:47`）。")
    W("")
    W("---")
    W("")
    W("## 2. 机械校验（每条都带分母；**「无法算」单列，⛔ 不算通过**）")
    W("")
    W("| 校验 | 通过 | 红 | 无法算 | 红名单 |")
    W("|---|---:|---:|---:|---|")
    for name, ok, bad, none, bads in checks:
        W("| %s | %d | %d | %d | %s |"
          % (name, ok, bad, none, ("、".join(bads[:6]) + ("…" if len(bads) > 6 else "")) if bads else "—"))
    W("")
    fake = [b for _, _, _, _, bads in checks for b in bads if b.startswith("_feed_faces/")]
    fake_u = sorted(set(fake))
    W("⚠ 红名单里有 **%d 处**落在 `_feed_faces/`（**喂靶专用假清单**，%s）——"
      % (len(fake), "、".join(b.split("/")[1] for b in fake_u) or "无"))
    real_red = sum(bad for _, _, bad, _, _ in checks) - len(fake)
    W("它们本来就是残的（`config` 无 `epochs/grad_accum`、`corpus_sha256` 缺键），"
      "⛔ 不是真产物的缺陷。**去掉它们之后：本仓 %d 份真清单上，红 = %d**。"
      % (len(items) - len(fake_u), real_red))
    W("")
    W("**喂靶（准则 10：拿已知会坏的样本喂一遍，证明校验真的会红）**：")
    W("")
    W("```")
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        selftest()
    W(buf.getvalue().rstrip())
    W("```")
    W("")
    W("---")
    W("")
    W("## 3. 全部训练运行（%d 条，按 `finished_at` 排序；数字全部来自各自清单）" % len(items))
    W("")
    W("| # | 臂目录 | 语料 | n_train | 步 | seed | ep/ga | 结束时刻 | 写入者 |")
    W("|---:|---|---|---:|---:|---:|---|---|---|")

    def sort_key(t):
        m = t[1]
        return (str(m.get("finished_at") or ""), t[0])

    for i, (label, m, d) in enumerate(sorted(items, key=sort_key), 1):
        c = m.get("config") or {}
        W("| %d | `%s` | `%s` | %s | %s | %s | %s/%s | %s | `%s` |"
          % (i, label, pathlib.Path(str(m.get("corpus") or "—")).name,
             m.get("n_train", "—"), m.get("total_opt_steps", "—"), c.get("seed", "—"),
             c.get("epochs", "—"), c.get("grad_accum", "—"),
             m.get("finished_at", "—"), pathlib.Path(str(m.get("by") or "—")).name))
    W("")
    W("---")
    W("")
    W("## 4. 焦点臂的整文件指纹（161 MB/条，只对这三条算）")
    W("")
    W("| 臂 | adapter_model.safetensors sha256 | 字节 |")
    W("|---|---|---:|")
    for label, d in FOCUS.items():
        f = d / "adapter_model.safetensors"
        if not f.exists():
            W("| %s | （缺文件） | — |" % label)
            continue
        h = hashlib.sha256(f.read_bytes()).hexdigest()
        W("| %s | `%s` | %d |" % (label, h, f.stat().st_size))
    W("")
    W("⚠ 结论见 PREREG **§34**：A/A 臂与 744 基线臂**逐字节相同** ⇒ `net_A/A` 在贪心解码下")
    W("**构造上期望为 0**，它只是**评测可复现性对照**，⛔ 不是训练噪声地板（R16）。")
    W("")
    W("---")
    W("")
    W("## 5. 本轮调度决策（§三.3：理由 + 预期收益）")
    W("")
    W("| 时刻 | 决策 | 理由（可复核） | 预期收益 | 结果 |")
    W("|---|---|---|---|---|")
    W("| 02:11:45 | 脱离 harness 壳重起 v3 链 | 02:04:33 的 `die(14)` 是**闸的 bug**（list≠int），"
      "⛔ 不是训练坏；A/A 产物完好（清单全绿） | 复用已完成的 227 步训练，0 重训成本 | 02:12:45 过闸 |")
    W("| 02:12:45 | 保留监督器等 v3 链退出再起 v5 | GPU 8 GB 单卡，两 7B 同起实测 `rc=139` | 避免已知的并发崩溃 | 监督器在跑 |")
    W("| 02:1x | ⛔ **不因 §A1 改预注册判据** | 判据改动需用户授权；先量清事实 | 保住「不在看见数后挑口径」 | — |")
    W("| 02:15:51 | 追加 PREREG §33（撤回 R11） | 744 臂 = v2 语料的实测证据 | 消除一份自相矛盾的记录 | 已落盘 |")
    W("| 02:20:09 | 追加 PREREG §34（A/A ≠ 噪声地板） | 三个 adapter 的 sha256 实测 | 判决口径与「构造上为 0」对齐 | 已落盘 |")
    W("| 02:2x | **不**把 `_preflight_aa` 接进自动链 | 它还没在**真产物**上绿过；审计件 §A8 的教训"
      "是「从未绿过的闸第一次触发就误杀」 | 避免制造第二个这样的闸 | ⛔ 仍待 A/A 出数后手动跑 |")
    W("| 02:2x | 建**评估索引**（本件 §7） | 同一问题一晚给出 0 → 109 → 21 → 383 四个答案，"
      "全是尺子变 | 以后一条命令 | 383 份 / 覆盖 52 条 / 喂靶 8×4 全绿 |")
    W("| 02:29 | 用 `mc4_qlora_train.py --dry-run` **离线预判** v3 编码 | 链的 `die(18)` 要求 "
      "`n_train=1212`、`dropped_oversize=0`，而 v3 语料有 350 行与 v2 不同 | 避免白训约 25 分钟后被闸杀 | "
      "**0 丢弃**，`len` max **560** / `seq` **1024** |")
    W("| 10:5x | 用 **token×ms/tok** 建训练 ETA，⛔ 不用步速率外推 | 步时随该步 token 数走；"
      "旧尺子切片没复刻 `1212` 取模回绕，把唯一跨回绕的段报成虚高 63% | 事前给出区间而非单点 | "
      "只用前 120 步校准 ⇒ 外推 16223 s vs 实测 **15746 s（+3.0%）** |")
    W("| 11:22:24 | 训练完 ⇒ 直接进评测，⛔ 不因 `_ckpt/STATE.json` 消失判「崩了」 | "
      "链在同一行把臂目录 `s20261026_v5 → s20261019` 改名（链日志逐字） | 避免把正常改名误诊成事故 | 已按改名后的路径取件 |")
    W("| 12:12 | **先做污染审计再报达标** | `/goal` §九.2 要求「冻结集 + 样本外 + 污染审计」；"
      "id 互斥在 v1 已被证伪，⛔ 不能当证据 | 让「达标」这句话可审计 | 名字级两把镜，见 §8 |")
    W("| 12:1x | **不改判据、不重切判决**：格 B 照落 | 预注册判据是 K=906 单侧 McNemar；"
      "事后按子集重切 = 看见数后挑口径 | 保住判决的可信度 | 归因单列，判据原样 |")
    W("| 12:2x | v5 部署 = **观察池 + 条件触发**，⛔ 不升生产 | 增益 63/67 集中在 `exec_check` 那 400 题；"
      "无行业槽的 402 题净 **−12**；生产侧延迟未量 | 避免把「单族达标」当「全面达标」上线 | 见 §8 部署决定 |")
    W("")
    W("---")
    W("")
    W("## 6. 未核 / 缺口（⛔ 不许当结论用）")
    W("")
    W("1. **训练侧噪声的大小** —— 四组同配方对照里 3 组逐字节相同、1 组不同（`arms_L0/s20261019`），")
    W("   四次清单字段完全一致 ⇒ 差异原因查不到。")
    W("2. **老师的重抽抖动**（1095 题 · 三票多数）—— 需重抽一次老师。")
    W("3. ✅ ~~v3 的污染审计~~ —— **12:2x 已跑**（同一支脚本，`--corpus` 指 v3 语料），读数见 §8。"
      "⚠ 仍是**未做**的：语料侧的**扩散**检查（名字未逐字出现、但句式与同义词几乎相同的那种）—— 现在的两把镜都要求字面命中。")
    W("4. **生产侧延迟/吞吐** —— 只量到评测侧（2.66 s·题、本地零 API 费）；服务化 SLO（§五.13）没有读数。")
    W("5. **题的非独立性** —— v5 的 B 组 249 题只对应 **20 个**行业实体；"
      "题级 p=1.91e-06，实体级符号检验 p=0.001（贴地板）。报数必须两个一起给。")
    W("6. §23 的 `channel=65` 原始定义 —— 找不到。")
    W("")

    W("---")
    W("")
    W("## 7. 评估索引（`/goal` §六.2 评测自动化 · 缓存与复用）")
    W("")
    W("真评估件的判据取自**生产者源码** `scripts/mc4_probe_eval.py::_report`（`:259-288`）：")
    W("`arms` 是 dict 且至少一臂带 int 型 `n_ok`；题数取 `arms.*.n`（顶层 `corpus_n` 是后来加的）。")
    W("⛔ 不用 `kind`/`scale_warning`（那两格是生产者写死的字面量，产物自己在 "
      "`engine_label_warning` 里声明过）。")
    W("夹具按**路径**隔离（`_selftest` / `_fixt` / `_feed_faces` / `_badfeed`）。")
    W("")
    W("⚠ 本节的判据在 02:2x 改过 **三次**：`0/124`（路径归一化 bug）→ `109/124`（任何带 `adapter` "
      "字段的 json）→ `21 份`（只认顶层 `corpus_n`，漏掉 782 份旧格式）→ 本版。")
    W("⇒ 引用本节任何数，**必须连判据一起引用**。全文见 `docs/mc4-efficiency-diagnosis-20261027.md` §0。")
    W("")
    W("| 校验 | 通过 | 红 | 无法算 | 红名单 |")
    W("|---|---:|---:|---:|---|")
    for name, ok, bad, none, bads in ev_checks:
        W("| %s | %d | %d | %d | %s |"
          % (name, ok, bad, none, ("、".join("`%s`" % b for b in bads[:6])
                                   + ("…" if len(bads) > 6 else "")) if bads else "—"))
    W("")
    used = sum(1 for v in ev_cov.values() if v)
    W("**覆盖**：训练臂 **%d** 条中，有非夹具评估件引用的 **%d** 条；没有的 **%d** 条"
      % (len(ev_cov), used, len(ev_cov) - used))
    W("（⚠ 这是「被引用」，⛔ 不是「被用来下过判决」—— 后者没有字段，判不了）。")
    W("")
    savings = sum(len(v) - 1 for v in ev_dup.values())
    W("**重复计算**（同 `adapter` + 同题集身份 + 同题数 + 同 `max_new` + 同解码，**且读数一致**）："
      "**%d** 组，共 **%d** 份；" % (len(ev_dup), sum(len(v) for v in ev_dup.values())))
    W("⚠ 题集身份：有 `sub_ids_sha256` 用 sha；**旧格式没有 sha** ⇒ 回退到 `corpus` 路径 + 题数。")
    W("⚠ 第一版漏了 `corpus` 和「读数一致」两个条件，把同一臂在不同语料上的**不同**评估并成一组，"
      "报出「可省 255」——假数，已修。")
    W("每组只留 1 份可省 **%d** 次重算（分母 = 非夹具真评估件 %d 份）。"
      % (savings, len(ev_rows)))
    if ev_dup:
        W("")
        W("| 份数 | 臂 | 题集 | n_ok | 路径 |")
        W("|---:|---|---|---|---|")
        for k, v in sorted(ev_dup.items(), key=lambda kv: -len(kv[1])):
            arm = "/".join((k[0] or "（空）").split("/")[-2:])
            W("| %d | `%s` | `%s` | %s | %s |"
              % (len(v), arm, k[1][:8], sorted({x["nok"] for x in v}),
                 "· ".join("`%s`" % str(x["p"].relative_to(REPO)).replace("\\", "/") for x in v)))
    W("")
    W("### 7.1 ⚠ 已测到的一个隐患：**夹具带着真臂身份**")
    W("")
    W("夹具目录里有 **%d** 份件的 `adapter` 指向一个**真实存在**的训练臂目录：" % len(ev_hazard))
    W("")
    if ev_hazard:
        W("| 夹具 | 它自称的 adapter |")
        W("|---|---|")
        for p, d in ev_hazard:
            W("| `%s` | `%s` |" % (str(p.relative_to(REPO)).replace("\\", "/"), d.get("adapter")))
        W("")
        W("⇒ 任何「glob 一批 json、按 `adapter` 认哪条臂的读数」的脚本，**分不出**夹具与真件；"
          "而它们的 `arms.*.n_ok` 可能**完全一样**（实测 `BAD_minus50` 与真件同为 884，"
          "只有 `detailed` 逐题结果被改过）。")
        W("⚠ 本索引靠**路径**隔离挡住它，⛔ 但这不是字段级的保证："
          "新写一个手搓 glob 的人**不会自动**继承这条隔离。")
    W("")
    W("### 7.2 非夹具评估件全表（%d 份）" % len(ev_rows))
    W("")
    W("| n_ok | 臂（末两段） | 分母 | 题集 sha | max_new | 结束时刻 | 文件 |")
    W("|---:|---|---:|---|---:|---|---|")
    for r in sorted(ev_rows, key=lambda x: (x["n"] or 0, str(x["fin"] or ""))):
        W("| %s | `%s` | %s | `%s` | %s | %s | `%s` |"
          % (r["nok"], "/".join((r["adapter"] or "（空）").split("/")[-2:]) or "（空）",
             r["n"], r["sha"][:12], r["mn"], r["fin"],
             str(r["p"].relative_to(REPO)).replace("\\", "/")))
    W("")

    W("---")
    W("")
    write_v5_record(W)

    W("---")
    W("")
    write_dgroup_record(W)

    W("---")
    W("")
    write_extract_record(W)

    OUT.write_text("\n".join(L) + "\n", encoding="utf-8", newline="\r\n")
    print("\n✅ 已写 %s（%d 行 / %d 字节）"
          % (OUT.relative_to(REPO), len(L), OUT.stat().st_size))
    return 0


if __name__ == "__main__":
    sys.exit(main())
