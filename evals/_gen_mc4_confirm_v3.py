# -*- coding: utf-8 -*-
"""MC-4 **四类确认集 v3** 生成器（round-34 Q3 的落地）。

为什么另建：round-34 Q3 逐字「确认集必须覆盖四类；类占比按最终 203 尺子的宏平均口径」。
旧确认集（`mc4_contract_v2/confirm_tasks.jsonl`，288 行，**无 format**）⇒ 结构性看不见 format 伤害，
其上的 v2 结果一律标 `post_hoc`，⛔ 不参与任何筛选/阈值/早停。

冻结公式（Q3）：`n_c = round(N_conf * n_c^203 / 203)`，取 `N_conf=288`，203 尺子 `53/50/50/50`
⇒ `tool_call 75 / classify 71 / extract 71 / format 71`。

⛔ 纯离线：不联网、不连生产库、不执行 DDL。⛔ 判据照抄 `evals/run.py`。
⚠ 顺序：本集**在**任何据此的 v3 训练**之前**冻结（Q3 第 4 步）。
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import _gen_mc4_corpus_v1 as G                                    # noqa: E402
import _gen_mc4_corpus_v2 as V2                                   # noqa: E402
from run import SCORERS, load_tasks, build_prompt                 # noqa: E402

FROZEN = G.FROZEN
V3DIR = FROZEN / "mc4_contract_v3"
N_CONF = 288
QUOTA = {"tool_call": 75, "classify": 71, "extract": 71, "format": 71}


# ══════════════════════════════════════════════════════════════ format 家族（新面）
# 形态 = `输出<名>：k1(类型) k2(类型)…。` + `k1=v1, k2=v2…。`（与 203/v1 的 format 同形）
# ⚠ 字符串值 **⛔ 不含逗号**（分隔符会重新分栏，准则 22）。
def _fmt_family(sid: str, name: str, cols, slots) -> dict:
    """cols = [(key, 中文类型, json 类型)]；slots = {key: [python 值]}。"""
    decl = "输出" + name + "：" + " ".join(f"{k}({ct})" for k, ct, _ in cols) + "。"
    schema = {k: jt for k, _, jt in cols}

    def _render(jt, v):
        if jt == "boolean":
            return "true" if v else "false"
        if jt == "array":
            return "[" + ", ".join(str(x) for x in v) + "]"
        if jt == "object":
            return "{}"
        if jt == "number":
            return str(v)
        return str(v)

    def _inp(sv):
        vals = ", ".join(f"{k}={_render(jt, sv[k])}" for k, _, jt in cols)
        return decl + "\n" + vals + "。"

    return dict(sid=sid, type="format", name=name, cols=cols, schema=schema,
                slots=slots, make=_inp)


def format_families() -> list[dict]:
    F = []
    F.append(_fmt_family(
        "sk3_fm_risk", "风控快照",
        [("symbol", "字符串", "string"), ("level", "字符串", "string"),
         ("exposure_pct", "数字", "number"), ("blocked", "布尔", "boolean")],
        {"symbol": ["600030", "000858", "300750", "601398", "002415", "600887"],
         "level": ["info", "warn", "block"],
         "exposure_pct": [6.4, 11.2, 18.5, 24.9],
         "blocked": [True, False]}))
    F.append(_fmt_family(
        "sk3_fm_pipeline", "管线状态",
        [("stage", "字符串", "string"), ("ok", "布尔", "boolean"),
         ("rows", "数字", "number"), ("elapsed_s", "数字", "number")],
        {"stage": ["ingest", "feature", "backtest", "report"],
         "ok": [True, False],
         "rows": [0, 2521, 12045],
         "elapsed_s": [0.8, 12.3, 305.6]}))
    F.append(_fmt_family(
        "sk3_fm_note", "研究笔记",
        [("topic", "字符串", "string"), ("hypothesis", "字符串", "string"),
         ("ic", "数字", "number"), ("n_obs", "数字", "number")],
        {"topic": ["reversal", "size", "volatility", "liquidity"],
         "hypothesis": ["正向", "反向", "不显著"],
         "ic": [0.041, -0.028, 0.007],
         "n_obs": [1200, 4800, 9600]}))
    F.append(_fmt_family(
        "sk3_fm_route", "路由决策",
        [("tier", "字符串", "string"), ("model", "字符串", "string"),
         ("reason", "字符串", "string"), ("cached", "布尔", "boolean")],
        {"tier": ["cloud", "local", "fallback"],
         "model": ["deepseek-flash", "qwen-local", "rule"],
         "reason": ["默认档", "超时降级", "预算耗尽"],
         "cached": [True, False]}))
    F.append(_fmt_family(
        "sk3_fm_audit", "巡检记录",
        [("check", "字符串", "string"), ("passed", "布尔", "boolean"),
         ("detail", "字符串", "string"), ("ts", "字符串", "string")],
        {"check": ["calendar", "schema", "freshness"],
         "passed": [True, False],
         "detail": ["ok", "缺列", "陈旧"],
         "ts": ["2026-10-09T08:00:00", "2026-10-10T20:30:00"]}))
    F.append(_fmt_family(
        "sk3_fm_cover", "覆盖统计",
        [("universe", "字符串", "string"), ("covered", "数字", "number"),
         ("missing", "数字", "number"), ("pct", "数字", "number")],
        {"universe": ["hs300", "zz500", "all_a"],
         "covered": [298, 486, 5102],
         "missing": [2, 14, 0],
         "pct": [99.3, 97.2, 100.0]}))
    return F


# ══════════════════════════════════════════════════════════════ 造实例（四类）
def _build_side4(fams: list[dict], per_type: dict, fmt_fams: list[dict]) -> list[dict]:
    out: list[dict] = []
    for typ, want in per_type.items():
        if typ == "format":
            fs = fmt_fams
            caps = {f["sid"]: len(G._combos({"slots": f["slots"]}, 4096)) for f in fs}
            alloc = G._allocate(caps, want)
            got = 0
            for f in fs:
                for sv in G._sample(G._combos({"slots": f["slots"]}, 4096), alloc[f["sid"]]):
                    inp = f["make"](sv)
                    rec = {"id": f"cf3_fm_{got + 1:04d}", "type": "format", "input": inp,
                           "criteria": {"schema": f["schema"]},
                           "expect_values": {k: sv[k] for k, _, _ in f["cols"]},
                           "skeleton_id": f["sid"], "slots": sv}
                    out.append(rec)
                    got += 1
            if got != want:
                raise SystemExit(f"⛔ confirm/format 造出 {got} 条，需要 {want} 条")
        else:
            part = V2._build_side(fams, "confirm", {typ: want})
            out.extend(part)
    return out


def _write_jsonl(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    V3DIR.mkdir(parents=True, exist_ok=True)
    r203 = load_tasks(G.TC203)
    forbid = {(t["type"], G.contract_of(t["input"], t["type"])) for t in r203}

    fams = V2.families()
    fmtf = format_families()
    conf = _build_side4(fams, QUOTA, fmtf)

    # ① 好答案必绿（format 用 good_of 的真源 = expect_values）
    bad = []
    for t in conf:
        ok, why = SCORERS[t["type"]](G.good_of(t), t["criteria"])
        if not ok:
            bad.append((t["id"], why))
    if bad:
        raise SystemExit("⛔ 好答案不绿 %d 条：%s" % (len(bad), bad[:5]))

    # ② 契约行 ∉ 203（format 的契约行 = 声明行）
    coll = [(t["id"], G.contract_of(t["input"], t["type"])) for t in conf
            if (t["type"], G.contract_of(t["input"], t["type"])) in forbid]
    if coll:
        raise SystemExit("⛔ 契约行撞 203 %d 条：%s" % (len(coll), coll[:5]))

    # ③ 类配额
    from collections import Counter
    cnt = Counter(t["type"] for t in conf)
    assert dict(cnt) == QUOTA, "⛔ 配额不符：%s" % dict(cnt)

    _write_jsonl(V3DIR / "confirm_tasks.jsonl", conf)

    # ④ 读回复核（准则 32）
    back = [json.loads(l) for l in (V3DIR / "confirm_tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(back) == N_CONF, "⛔ 读回 %d ≠ %d" % (len(back), N_CONF)
    for t in back:
        ok, why = SCORERS[t["type"]](G.good_of(t), t["criteria"])
        assert ok, "⛔ 读回后不绿 %s: %s" % (t["id"], why)

    man = {"frozen_at": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "role": "四类确认集 v3（round-34 Q3：类占比按 203 宏平均口径）",
           "N": N_CONF, "quota": QUOTA,
           "formula": "n_c = round(N_conf * n_c^203 / 203)，203 = 53/50/50/50",
           "sha256": _sha_file(V3DIR / "confirm_tasks.jsonl"),
           "forbidden": "203 的契约行",
           "scorer_hash": "evals/run.py（字节冻结，未改）",
           "note": "本集在据此的任何 v3 训练【之前】冻结；旧确认集(mc4_contract_v2)结果一律标 post_hoc"}
    (V3DIR / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")
    print("落盘:", V3DIR / "confirm_tasks.jsonl", "n =", len(conf), dict(cnt))
    print("sha256 =", man["sha256"])
    # 示例（format 一条，看形状）
    ex = next(t for t in conf if t["type"] == "format")
    print("format 示例:", json.dumps(ex["input"], ensure_ascii=False))
    print("            schema:", json.dumps(ex["criteria"]["schema"], ensure_ascii=False),
          "vals:", json.dumps(ex["expect_values"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
