# -*- coding: utf-8 -*-
"""生产侧**确定性参数透传**后处理器 —— 候选件（⛔ 不进 K 层判据，见台账 §203.11/A 轴归一判例）。

## 它修什么
K 层 906 里 18 道「缺必填参数」的失败（§203.12.3）：
  A 组 **15** 道只缺 `days`/`limit` —— 题面里**字面写着**，或契约自带换算表；
  B 组 3 道缺 `symbol`/`index_code` —— 要「名称→代码」，⛔ 本件不做（那不是照抄）。

## 安全判据（⛔ 这是本件唯一的承重断言）
⚠ 判据的口径必须取自**真正下判决的那个函数** `evals/run.py::_score_tool_call`（已逐行读过）：
  它**只**比对 `criteria.args` 里列出的键；**多给的参数不判错**（除非 `criteria.forbid_args`）。
  ⇒ 所以「多填一个 days」在 K 层**不造成扣分**；真正的危险方向只有一个：**把本来对的改成错的**。

规则必须满足两向夹逼：
  (S1a) **正向·误伤 = 0**：金标含 `days`/`limit` 的题，本规则一旦提取出值，该值必须 == 金标值。
        —— 不等 ⇒ 本规则会把**本来对的答案改错** ⇒ 一票否决。
  (S1b) **正向·覆盖率**（⛔ 不是安全判据，是收益上界）：其中规则提不出值的算**漏**，不算错。
  (S2) **反向·禁止参数 = 0**：金标声明了 `forbid_args` 含 `days`/`limit` 的题，
        本规则不得注入该键。

## 用法
  python -X utf8 scripts/_param_passthrough_20261030.py --selftest-on-gold
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
RUN = REPO / "logs/holdout/tc1095_run_20261026"

# 契约自己给的换算表（§203.12.2 逐字：一周=5 个交易日，两周=10，一个月=20，一个季度=60，一年=240）
UNIT_DAYS = [
    ("一个季度", 60), ("一季度", 60), ("3个月", 60), ("三个月", 60),
    ("一年", 240), ("1年", 240), ("半年", 120),
    ("一个月", 20), ("1个月", 20), ("一月", 20),
    ("两周", 10), ("2周", 10), ("两个星期", 10),
    ("一周", 5), ("1周", 5), ("一个星期", 5),
]

# ⚠ 只认**紧贴单位**的数字 ⇒ 6 位代码里的数字不会被读成天数（§203.15 那次假通过的教训）
DAYS_PAT = re.compile(r"(\d+)\s*(?:个)?\s*(?:交易日|日线|根|天)")
# ⚠ `个` **不进** limit 的单位集：`取 5 个交易日` 会被读成 limit=5（金标 204 个实例里 limit 从不用「个」）
LIMIT_PAT = re.compile(
    r"(?:最多|上限|不超过|别超过|控制在|返回|最近|前|取|挑|只要)\s*(?:取\s*)?"
    r"(\d+)\s*(?:条|家|只|项)")

# ⚠⚠ 2026-10-30 实伤：题面**自己带着换算表**「一周=5 个交易日，两周=10…」
#   ⇒ 在**全文**上跑正则会读到那句例句里的 `5 个交易日`，把金标 20/10/60 读成 5。
#   实测（906 金标 · 204 个含 days/limit 的实例）：全文域 **提错 14 个**；按契约块起点截断 **提错 0 个**。
#   ⇒ 提取域 = **用户那句话为止**：截到第一行**以括号块开头**（`[契约…]` / `〔…〕` / `【…】`）之前。
MARK_BOL = ("[", "〔", "【", "「")


def request_span(text: str) -> str:
    """只保留**用户请求段**，砍掉后面挂的契约块。⛔ 若第一行就是块开头 ⇒ 不砍（防砍空）。"""
    s = text or ""
    lines = s.split("\n")
    for i, ln in enumerate(lines):
        if i > 0 and ln.startswith(MARK_BOL):
            return "\n".join(lines[:i])
    return s


def extract_days(text: str):
    """题面里的交易日数；取**最靠前**的一个显式值。⛔ 不做任何猜测。"""
    s = request_span(text)
    m = DAYS_PAT.search(s)
    if m:
        return int(m.group(1))
    for k, v in UNIT_DAYS:
        if k in s:
            return v
    return None


def extract_limit(text: str):
    m = LIMIT_PAT.search(request_span(text))
    return int(m.group(1)) if m else None


def passthrough(tool: str, args: dict, text: str, props: dict) -> tuple:
    """补全缺失的 `days`/`limit`。返回 (新 args, 改动列表)。

    ⚠ 只在三种条件**同时**成立时改：
      ① 该键**不在** args 里（⛔ 不覆盖模型自己给的值）；
      ② 目标工具的 schema **声明了这个 property**（⛔ 不凭空加）；
      ③ 题面有**显式**值（⛔ 不猜）。

    ⚠⚠ 2026-10-30 实伤订正：第一版把 ② 写成「该键在该工具的 **required** 里」——
       而 13 个工具的 schema 里**没有任何一个**把 `days`/`limit` 列为 required
       （`query_market_data` 只以 `symbol` 为必填，`search_news` 只以 `keyword` 为必填）。
       ⇒ 那样写出来的后处理器**永远不动**，且每一次都「跑成功 · 改动 0」。
       判据必须是**声明了这个 property**，⛔ 不是「必填」。
    """
    out = dict(args or {})
    changes = []
    have = set(props.get(tool) or ())
    for key, fn in (("days", extract_days), ("limit", extract_limit)):
        if key in out or key not in have:
            continue
        v = fn(text)
        if v is not None:
            out[key] = v
            changes.append((key, v))
    return out, changes


def _props_map() -> dict:
    """从**评分器与题面产出者用的同一个来源**取 schema：`registry.schemas()`。

    ⚠ 必须用 venv 的 3.11（`C:/Users/<USER>/venvs/train-qlora/...`）：3.14 缺 `structlog`
      ⇒ `import src.agent.tools.registry` 直接 ModuleNotFoundError。
    """
    from src.agent.tools.registry import get_tool_registry
    props = {}
    for s in get_tool_registry().schemas():
        fn = (s or {}).get("function") or {}
        name = fn.get("name")
        if name:
            props[name] = list(((fn.get("parameters") or {}).get("properties") or {}).keys())
    return props


def counterfactual() -> int:
    """**确定性反事实**：v5 的 15 道「缺 days/limit」里，有几道补上就一定会翻。

    依据（读自 `evals/run.py::_score_tool_call`，⛔ 不是猜）：
      `for k, v in (crit.get("args") or {}).items():`
        若 `k not in args` ⇒ **立刻 return False**（`缺必填参数`）
      ⇒ 出现「缺 k」这句 ⇒ **k 之前的每一个键都已验过相等**；
      ⇒ 若 k 是**键序最后一个**，且 `forbid_args` / `exec_check` 都不存在
        ⇒ 补对 k 之后**没有任何还能失败的检查** ⇒ **这一道必翻**。
    ⚠ 若 k 不是最后一个，后面还有未验的键 ⇒ 判不了（⛔ 不许写成「也会翻」）。
    ⚠ 前提：补的值必须对 —— 由 `--selftest-on-gold` 的 S1a（204/204 提对）保证。
    """
    import re as _re
    K = json.loads((RUN / "K_SET_906_20261026.json").read_text(encoding="utf-8"))
    kids = set(K["ids"])
    T = {}
    for l in (RUN / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            t = json.loads(l)
            T[t["id"]] = t
    EV = REPO / "logs/tmp/_mc4/evals_v5_20261026/s20261019_tc1095_arms_v5_20261026.json"
    d = json.loads(EV.read_text(encoding="utf-8"))
    det = [r for r in d["detailed"]["R_nf4"] if r["id"] in kids]
    base = sum(1 for r in det if r["ok"])
    bad = [r for r in det if not r["ok"]]
    pat = _re.compile(r"^缺必填参数 '(days|limit)'$")
    sure, unsure = [], []
    for r in bad:
        m = pat.match(r["why"])
        if not m:
            continue
        key = m.group(1)
        c = T[r["id"]]["criteria"]
        if c.get("args_any") or c.get("forbid_args") or c.get("exec_check"):
            unsure.append((r["id"], key, "有 args_any/forbid/exec_check ⇒ 不适用本推理"))
            continue
        ks = list((c.get("args") or {}).keys())
        (sure if ks and ks[-1] == key else unsure).append((r["id"], key, "key序=%s" % ks))
    print("v5 实测：K-906 对 %d / %d" % (base, len(det)))
    print("失败原因恰为「缺 days/limit」的：%d 道" % (len(sure) + len(unsure)))
    print("\n⭐ **必翻**（缺的键是键序末尾，无 forbid/exec_check）：%d 道" % len(sure))
    for r in sure:
        print("   ✓ %-14s %-5s %s" % r)
    print("\n⚠ **判不了**（⛔ 不许写成会翻）：%d 道" % len(unsure))
    for r in unsure:
        print("   ? %-14s %-5s %s" % r)
    print("\n⇒ 确定性下界：%d / %d = %.4f  ⇒ 上界：%d / %d = %.4f"
          % (base + len(sure), len(det), (base + len(sure)) / len(det),
             base + len(sure) + len(unsure), len(det),
             (base + len(sure) + len(unsure)) / len(det)))
    print("⚠ 这是**生产侧后处理器**的收益，⛔ 不是模型能力提升；⛔ 不进 K 层判据。")
    return 0


def replay() -> int:
    """**真测**：v5 的原始回复 → 后处理前/后各判一次。

    ⚠ 量具自证（⛔ 少了这一步，after 不算数）：「后处理前」的判决必须与存档的
      `detailed.R_nf4[].ok` **逐条一致**；不一致 ⇒ 我的重放管线与评测管线不是同一条 ⇒ 停。
    """
    import sys as _s
    _s.path.insert(0, str(REPO))
    from evals.run import parse_json_reply, _score_tool_call

    props = _props_map()
    K = json.loads((RUN / "K_SET_906_20261026.json").read_text(encoding="utf-8"))
    kids = set(K["ids"])
    T = {}
    for l in (RUN / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            t = json.loads(l)
            T[t["id"]] = t
    EV = REPO / "logs/tmp/_mc4/evals_v5_20261026/s20261019_tc1095_arms_v5_20261026.json"
    stored = {r["id"]: r["ok"] for r in json.loads(EV.read_text(encoding="utf-8"))["detailed"]["R_nf4"]}
    RAW = (REPO / "logs/tmp/_mc4/_raw/s20261019_tc1095_arms_v5_20261026/details_raw.jsonl")
    rows = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if r["id"] in kids]

    mism, cmp_n = [], 0
    before = after = 0
    flips_ok, flips_bad = [], []
    for r in rows:
        t = T[r["id"]]
        if t["type"] != "tool_call":
            continue
        crit = t["criteria"]
        resp = parse_json_reply(r["raw"])
        if resp is None:
            continue
        b, _w = _score_tool_call(resp, crit)
        cmp_n += 1
        before += int(b)
        if stored.get(r["id"]) is not None and stored[r["id"]] != b:
            mism.append((r["id"], stored[r["id"]], b))
        a = resp.get("args") if isinstance(resp.get("args"), dict) else {}
        tool = resp.get("tool")
        if not isinstance(tool, str):
            newargs, ch = a, []
        else:
            newargs, ch = passthrough(tool, a, t.get("input") or "", props)
        r2 = dict(resp)
        r2["args"] = newargs
        ok2, _w2 = _score_tool_call(r2, crit)
        after += int(ok2)
        if ok2 and not b:
            flips_ok.append((r["id"], ch))
        if b and not ok2:
            flips_bad.append((r["id"], ch, _w2))

    print("tool_call 题 %d · 重放 before 对 %d" % (cmp_n, before))
    print("[量具自证] 与存档逐条不一致：%d 条（必须 0）" % len(mism))
    for m in mism[:10]:
        print("   ✗ %s  存档=%s 重放=%s" % m)
    if mism:
        print("\n⛔ 重放管线 ≠ 评测管线 ⇒ **拒绝报告 after**")
        return 1
    print("\n[重放] after 对 %d（%+.0f 题）" % (after, after - before))
    print("[翻正 %d]" % len(flips_ok))
    for x in flips_ok:
        print("   ↑ %-14s 补 %s" % x)
    print("[**翻负** %d]（必须 0 —— 后处理器把对的改错）" % len(flips_bad))
    for x in flips_bad:
        print("   ↓ %-14s 补 %s · %s" % x)
    print("\n⚠ 这是**生产侧后处理器**在 K-906 上的读数，⛔ 不是模型能力提升；⛔ 不进 K 层判据。")
    return 0 if not flips_bad else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest-on-gold", action="store_true",
                    help="⭐ 在 906 金标上跑 S1/S2 两向夹逼（⛔ 不碰 GPU、不碰模型）")
    ap.add_argument("--counterfactual", action="store_true",
                    help="⭐ 拿 v5 的实测失败面算**确定性反事实**（只看键序，⛔ 不猜模型输出）")
    ap.add_argument("--replay", action="store_true",
                    help="⭐⭐ 用 v5 的**原始输出**离线重放：后处理前/后各判一次（⭐ 真测，不是上界）")
    a = ap.parse_args()
    if a.replay:
        return replay()
    if a.counterfactual:
        return counterfactual()
    if not a.selftest_on_gold:
        print("用法：--selftest-on-gold | --counterfactual"); return 2

    sys.path.insert(0, str(REPO))
    from evals.run import _norm        # ⭐ 评分器**自己**的归一函数
    props = _props_map()
    K = json.loads((RUN / "K_SET_906_20261026.json").read_text(encoding="utf-8"))
    kids = set(K["ids"])
    tasks = [json.loads(l) for l in (RUN / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
    kt = [t for t in tasks if t["id"] in kids]
    print("K 集 %d 题 · schema props 表 %d 个工具" % (len(kt), len(props)))

    def gargs(t):
        c = t.get("criteria") or {}
        v = c.get("args") or (c.get("args_any") or [{}])
        if isinstance(v, list):
            v = v[0] if v else {}
        return c.get("tool") or c.get("gold_tool"), (v or {})

    # ── S1a/S1b：金标含 days/limit 的，规则提出来的**非 None 值**必须逐条相等
    s1_n = 0
    s1_wrong, s1_none, s1_hit = [], [], 0
    for t in kt:
        tool, args = gargs(t)
        for key, fn in (("days", extract_days), ("limit", extract_limit)):
            if key not in args:
                continue
            s1_n += 1
            got = fn(t.get("input") or "")
            if got is None:
                s1_none.append((t["id"], key, args[key]))
            elif got != args[key]:
                s1_wrong.append((t["id"], key, args[key], got))
            else:
                s1_hit += 1
    print("\n[S1a 误伤] 金标含 days/limit 的实例 %d 个 · **提错 %d 个**（必须 0）"
          % (s1_n, len(s1_wrong)))
    for r in s1_wrong[:15]:
        print("   ✗ %s  %s  金标=%r  规则=%r" % r)
    print("[S1b 覆盖] 提对 %d · 提不出 %d（漏，⛔ 不算错）" % (s1_hit, len(s1_none)))
    for r in s1_none[:10]:
        print("   - %s  %s  金标=%r" % r)

    # ── S2a **删-恢复负控**：把金标里的 days/limit **删掉**再交给规则，必须 1:1 恢复原值。
    #    ⚠ 拿带键的金标直接跑是**恒真**的（「不覆盖已有值」那条闸永不触发）—— 准则 06。
    #      必须先把键删掉，那条通路才真的被走一遍，它才有机会为假。
    restored = broken = 0
    bad_rows = []
    for t in kt:
        tool, args = gargs(t)
        if not tool:
            continue
        for key in ("days", "limit"):
            if key not in args:
                continue
            cut = {k: v for k, v in args.items() if k != key}
            got, ch = passthrough(tool, cut, t.get("input") or "", props)
            if got.get(key) == args[key] and ch:
                restored += 1
            else:
                broken += 1
                bad_rows.append((t["id"], key, args[key], cut, got, ch))
    print("[S2a 删-恢复] 删掉该键再让规则补：恢复 %d 个 · **恢复失败 %d 个**（必须 0）"
          % (restored, broken))
    for r in bad_rows[:15]:
        print("   ✗ %s  %s  金标=%r  删后=%s  补后=%s  改动=%s" % r)

    # ── S2b **注入面**（生产侧行为改动面，⛔ 不是判错 —— 评分器不看未声明的键）
    inj = 0
    for t in kt:
        tool, args = gargs(t)
        if not tool:
            continue
        if any(k in args for k in ("days", "limit")):
            continue
        _got, ch = passthrough(tool, args, t.get("input") or "", props)
        inj += int(bool(ch))
    print("[S2b 注入面] 金标**不含** days/limit 的题里，规则会新增参数的：%d 题"
          "（⚠ 评分器不扣分；这是生产侧行为改动，必须披露）" % inj)

    ok = (len(s1_wrong) == 0 and broken == 0)
    print("\n%s" % ("✅ S1a/S2a 两向夹逼通过 ⇒ 该规则不会把对的改错，且删掉能原样补回"
                    if ok else "⛔ 不通过 ⇒ 拒绝上线（逐条见上）"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
