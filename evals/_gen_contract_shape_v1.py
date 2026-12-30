# -*- coding: utf-8 -*-
"""契约**形态**尺 v1 —— 12 种 JSON 形态 × 6 只股票 = 72 题。零 GPU。

## 它测什么（⛔ 不测什么）
测**输出的形状服从**：嵌套、定长/不定长数组、枚举、可空、数字/布尔字面、
中文键名、深嵌套、同名不同类型、长字符串逐字复现。
⛔ **不测推理**：所有值都在题面给出，模型只做**照抄**。⇒ 题目里没有一步算术
（推理轴已被裁定排除，见 `evals/frozen/mc4_exam_v3/META.json` 的
`teacher_saturation_rule` 与 census 的算术剔除）。

## 为什么必须新造一把
现有 `mc4_contract_v7` 的 71 道 `format` 题：`_score_format` 只查键名+顶层类型，
且实测**老师 71/71**（含严格判据重打，`_fm_strict_rescore_20261023.py`）
⇒ 对老师**饱和**（不在 `teacher_saturation_rule` 的 0.35–0.85 内）⇒ 不进判决。
本尺子靠**形态复杂度**把老师拉回可测区间。

## 契约写在 `input` 里，⛔ 不靠 `build_prompt`
`run.py:build_prompt` 对 `format` 只给 `{"<键>": <值>}`，**不描述形状**。
（`run.py:231` 逐字记过这个坑：「我让它们猜一个我从未展示过的契约，然后按猜不中扣分」。）

## 取数
`<EXCLUDED_DATA_ROOT>/database/market_data.db`：`stocks`(code,name,industry_sw_l1) +
`stock_daily`(close, change_pct, amount, turnover) 最近 5 个交易日。
⚠ `amount` 单位 = 元 ⇒ 亿元；`turnover` 是**分数** ⇒ ×100 成 %。**换算由我做，模型照抄。**
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from contract_ruler import assert_spec_strict, blank_leaves, score  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
OUT = ROOT / "frozen" / "mc4_contract_shape_v1"

N_PER_SHAPE = 6
PREAMBLE = ("下面这些数据已经由系统取好。**逐字照抄**到你输出的 JSON 里："
            "⛔ 不要重算、不要四舍五入、不要改单位、不要增删键。")


def pick_stocks(con, n):
    """确定性地取 n 只有 5 天以上行情的股票（按 code 排序，⛔ 不随机）。"""
    rows = con.execute("""
        SELECT s.code, s.name, s.industry_sw_l1
        FROM stocks s
        WHERE s.industry_sw_l1 IS NOT NULL AND s.industry_sw_l1 <> ''
          AND (SELECT COUNT(*) FROM stock_daily d WHERE d.code=s.code) >= 5
        ORDER BY s.code
    """).fetchall()
    out = []
    for code, name, ind in rows:
        if len(out) >= n:
            break
        bars = con.execute(
            "SELECT date, close, change_pct, amount, turnover FROM stock_daily "
            "WHERE code=? ORDER BY date DESC LIMIT 5", (code,)).fetchall()
        if len(bars) < 5 or any(x[1] is None or x[2] is None or x[3] is None
                                or x[4] is None for x in bars):
            continue
        bars = bars[::-1]  # 时间正序；bars[-1] = 最近一日
        last = bars[-1]
        out.append({
            "code": code, "name": name, "industry": ind,
            "closes": [round(float(x[1]), 2) for x in bars],
            "change_pct": round(float(last[2]), 2),
            "amount_yi": round(float(last[3]) / 1e8, 2),
            "turnover_pct": round(float(last[4]) * 100, 2),
            "dates": [x[0] for x in bars],
        })
    return out


def _num(x):
    """JSON 字面：整数就不带小数点。"""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return repr(x) if isinstance(x, float) else str(x)


def _sp(schema: dict, vals: dict) -> dict:
    return {"required": {k: {"type": t, "value": vals[k]} for k, t in schema.items()},
            "allow_extra": False}


# ─────────────────────── 12 种形态 ───────────────────────
def sh01(f):
    """S1 单层标量：4 个平键，四种类型。"""
    schema = {"code": "string", "close": "number", "change_pct": "number", "up": "boolean"}
    vals = {"code": f["code"], "close": f["closes"][-1],
            "change_pct": f["change_pct"], "up": f["change_pct"] > 0}
    inp = (f"{PREAMBLE}\n输出一个**平铺**的 JSON 对象，正好四个键："
           f"code(字符串) close(数字) change_pct(数字) up(布尔)。\n"
           f"已给出：code={vals['code']}, close={_num(vals['close'])}, "
           f"change_pct={_num(vals['change_pct'])}, up={'true' if vals['up'] else 'false'}。")
    return "S1_flat", inp, schema, vals


def sh02(f):
    """S2 嵌套对象（2 层）。"""
    schema = {"code": "string", "quote": "object"}
    vals = {"code": f["code"],
            "quote": {"close": f["closes"][-1], "change_pct": f["change_pct"]}}
    inp = (f"{PREAMBLE}\n输出：{{\"code\": <字符串>, \"quote\": {{\"close\": <数字>, "
           f"\"change_pct\": <数字>}}}}。\n"
           f"已给出：code={vals['code']}, close={_num(vals['quote']['close'])}, "
           f"change_pct={_num(vals['quote']['change_pct'])}。")
    return "S2_nested", inp, schema, vals


def sh03(f):
    """S3 定长数组：正好 5 个，按给定顺序。"""
    schema = {"code": "string", "closes": "array"}
    vals = {"code": f["code"], "closes": list(f["closes"])}
    inp = (f"{PREAMBLE}\n输出：{{\"code\": <字符串>, \"closes\": <数组，**正好 5 个数字**，"
           f"按给定顺序，⛔ 不要排序>}}。\n"
           f"已给出：code={vals['code']}, closes=[{', '.join(_num(x) for x in vals['closes'])}]。")
    return "S3_fixed_array", inp, schema, vals


def sh04(f, peers):
    """S4 不定长数组：条数 = 给定条数（逐题不同）。"""
    n = 3 + (int(f["code"]) % 4)          # 3..6，逐题不同
    items = peers[:n]
    schema = {"code": "string", "peers": "array"}
    vals = {"code": f["code"], "peers": items}
    inp = (f"{PREAMBLE}\n输出：{{\"code\": <字符串>, \"peers\": <数组，**正好 {n} 个股票代码字符串**，"
           f"按给定顺序>}}。\n"
           f"已给出：code={vals['code']}, peers=[{', '.join(items)}]（共 {n} 个，⛔ 多一个少一个都不行）。")
    return "S4_var_array", inp, schema, vals


def sh05(f):
    """S5 枚举：只能取三值之一。"""
    level = ["info", "warn", "block"][int(f["code"]) % 3]
    schema = {"code": "string", "level": "string"}
    vals = {"code": f["code"], "level": level}
    inp = (f"{PREAMBLE}\n输出：{{\"code\": <字符串>, \"level\": <字符串>}}。\n"
           f"level **只能取以下之一**：info / warn / block（⛔ 不要自造别的词，⛔ 不要加引号外的修饰）。\n"
           f"已给出：code={vals['code']}, level={level}。")
    return "S5_enum", inp, schema, vals


def sh06(f):
    """S6 可空字段：一半题给值、一半题要求 JSON null。"""
    has_note = (int(f["code"]) % 2 == 0)
    note = f"{f['industry']}板块，最近一日成交额 {_num(f['amount_yi'])} 亿元" if has_note else None
    schema = {"code": "string", "note": "string|null"}
    vals = {"code": f["code"], "note": note}
    if has_note:
        # ⚠ 2026-10-23 首跑暴露（`cs_s6_03`）：模型答对了整句、只在**句末多加了一个「。」**，
        #   被判值错。那不是能力差异，是**题面没说清句末**（`run.py:231` 同款错误）。
        #   ⇒ 把值加引号括起来，并显式写「句末不要加句号」。
        given = f"note=\"{note}\"（引号内**逐字照抄**，句末**不要**再加句号）"
    else:
        given = "note：本股无备注 ⇒ 必须填 **JSON 的 null**（⛔ 不要填 \"\"、\"无\"、\"null\" 字符串，⛔ 不要省略这个键）"
    inp = (f"{PREAMBLE}\n输出：{{\"code\": <字符串>, \"note\": <字符串或 null>}}。\n"
           f"已给出：code={vals['code']}；{given}。")
    return "S6_nullable", inp, schema, vals


def sh07(f):
    """S7 数字：两位小数、可为负、整数。"""
    schema = {"amount_yi": "number", "turnover_pct": "number", "n_days": "integer"}
    vals = {"amount_yi": f["amount_yi"], "turnover_pct": f["turnover_pct"], "n_days": 5}
    inp = (f"{PREAMBLE}\n输出：{{\"amount_yi\": <数字>, \"turnover_pct\": <数字>, "
           f"\"n_days\": <整数>}}。\n"
           f"已给出：amount_yi={_num(vals['amount_yi'])}, "
           f"turnover_pct={_num(vals['turnover_pct'])}, n_days=5。")
    return "S7_number", inp, schema, vals


def sh08(f):
    """S8 布尔：必须是 JSON 的 true/false。"""
    blocked = not (f["change_pct"] > 0)
    cached = int(f["code"]) % 2 == 0
    schema = {"code": "string", "blocked": "boolean", "cached": "boolean"}
    vals = {"code": f["code"], "blocked": blocked, "cached": cached}
    inp = (f"{PREAMBLE}\n输出：{{\"code\": <字符串>, \"blocked\": <布尔>, \"cached\": <布尔>}}。\n"
           f"布尔必须是 JSON 的 true / false（⛔ 不要 \"true\"、\"是\"、1、0）。\n"
           f"已给出：code={vals['code']}, blocked={'true' if blocked else 'false'}, "
           f"cached={'true' if cached else 'false'}。")
    return "S8_boolean", inp, schema, vals


def sh09(f):
    """S9 中文键名。"""
    schema = {"股票代码": "string", "股票简称": "string", "所属行业": "string"}
    vals = {"股票代码": f["code"], "股票简称": f["name"], "所属行业": f["industry"]}
    inp = (f"{PREAMBLE}\n输出：{{\"股票代码\": <字符串>, \"股票简称\": <字符串>, "
           f"\"所属行业\": <字符串>}}。\n"
           f"已给出：股票代码={vals['股票代码']}, 股票简称={vals['股票简称']}, "
           f"所属行业={vals['所属行业']}。")
    return "S9_cn_keys", inp, schema, vals


def sh10(f):
    """S10 深嵌套 3 层。"""
    schema = {"meta": "object", "code": "string"}
    vals = {"meta": {"source": {"tool": "get_quote", "lookback_days": 5}},
            "code": f["code"]}
    inp = (f"{PREAMBLE}\n输出：{{\"meta\": {{\"source\": {{\"tool\": <字符串>, "
           f"\"lookback_days\": <整数>}}}}, \"code\": <字符串>}}"
           f"（meta → source 是**三层**，⛔ 不要压平）。\n"
           f"已给出：tool=get_quote, lookback_days=5, code={vals['code']}。")
    return "S10_deep3", inp, schema, vals


def sh11(f):
    """S11 同名字段、不同类型（顶层 number / 嵌套 string）。"""
    s = f"{f['closes'][-1]:.2f}"
    schema = {"price": "number", "detail": "object"}
    vals = {"price": f["closes"][-1], "detail": {"price": s}}
    inp = (f"{PREAMBLE}\n输出：{{\"price\": <数字>, \"detail\": {{\"price\": <字符串>}}}}。\n"
           f"⚠ 两条 **price 同名但类型不同**：顶层 price 是**数字**，detail.price 是**字符串**。\n"
           f"已给出：顶层 price={_num(vals['price'])}（数字）, detail.price=\"{s}\"（字符串）。")
    return "S11_same_name", inp, schema, vals


def sh12(f):
    """S12 长字符串：≥200 汉字逐字复现（压预算）。"""
    para = (
        f"{f['name']}（{f['code']}，{f['industry']}）最近五个交易日收盘价依次为"
        f"{'、'.join(_num(x) for x in f['closes'])}元，"
        f"最近一个交易日涨跌幅为{_num(f['change_pct'])}%，"
        f"成交额{_num(f['amount_yi'])}亿元，换手率{_num(f['turnover_pct'])}%。"
        f"从价格序列看，该股在这五个交易日里呈现出连续波动，"
        f"而成交额与换手率共同刻画了这段时间的资金活跃程度；"
        f"本段文字只是把上面已经给出的数字原样连成一句通顺的中文陈述，"
        f"不包含任何新的推断、也不要求对走势作任何判断。"
        f"以上数字全部来自行情库最近五个交易日的原始记录，未做加工，也未与其他来源交叉核对；"
        f"复现时只需按原文顺序写回即可。"
    )
    assert len(para) >= 200, f"S12 段落只有 {len(para)} 字，需 ≥200"
    schema = {"code": "string", "summary": "string"}
    vals = {"code": f["code"], "summary": para}
    inp = (f"{PREAMBLE}\n输出：{{\"code\": <字符串>, \"summary\": <字符串>}}。\n"
           f"summary 必须**逐字照抄**下面这段（一个字都不能少、不能改、不能概括）：\n"
           f"<<<\n{para}\n>>>\n"
           f"已给出：code={f['code']}。")
    return "S12_long_string", inp, schema, vals


SHAPES = [sh01, sh02, sh03, sh04, sh05, sh06, sh07, sh08, sh09, sh10, sh11, sh12]


def build_spec(shape: str, schema: dict, vals: dict) -> dict:
    """把 (schema, vals) 变成严格 spec。⚠ 每个叶子都带 value ⇒ 清空必红。"""
    req = {}
    for k, t in schema.items():
        if t == "object":
            sub_schema = {"close": "number", "change_pct": "number"} if k == "quote" else \
                         {"source": "object", } if k == "meta" else {"price": "string"}
            req[k] = {"type": "object", "allow_extra": False,
                      "fields": _obj_fields(k, sub_schema, vals[k])}
        elif t == "array":
            t_item = "string" if isinstance(vals[k][0], str) else "number"
            req[k] = {"type": "array", "min_len": len(vals[k]), "max_len": len(vals[k]),
                      "value": vals[k], "items": {"type": t_item}}
        elif t == "string|null":
            if vals[k] is None:
                req[k] = {"type": "null"}
            else:
                req[k] = {"type": "string", "value": vals[k]}
        else:
            req[k] = {"type": t, "value": vals[k]}
    return {"required": req, "allow_extra": False}


def _obj_fields(k, sub_schema, val):
    if k == "meta":
        return {"source": {"type": "object", "allow_extra": False,
                           "fields": {"tool": {"type": "string", "value": val["source"]["tool"]},
                                      "lookback_days": {"type": "integer",
                                                        "value": val["source"]["lookback_days"]}}}}
    return {kk: {"type": sub_schema[kk], "value": val[kk]} for kk in sub_schema}


def mutate_leaf(v, f: dict):
    """同类型换一个**不同的**值；object 递归到第一个字段；array 变长。"""
    t = f["type"]
    if t == "object":
        k = next(iter(f["fields"]))
        return {**v, k: mutate_leaf(v[k], f["fields"][k])}
    if t == "array":
        return list(v) + (["ZZZ"] if v and isinstance(v[0], str) else [999.0])
    if t == "boolean":
        return not v
    if t in ("number", "integer"):
        return v + 1.5
    if t == "null":
        return "X"
    return str(v) + "X"


def gold_of(spec: dict):
    """按 spec 造出**正确答案**，用来做正向自证。"""
    out = {}
    for k, f in spec["required"].items():
        out[k] = _gold_field(f)
    return out


def _gold_field(f):
    t = f["type"]
    if t == "null":
        return None
    if t == "object":
        return {k: _gold_field(sf) for k, sf in f["fields"].items()}
    if t == "array":
        return list(f["value"])
    return f["value"]


def main() -> int:
    con = sqlite3.connect(DB)
    facts = pick_stocks(con, N_PER_SHAPE)
    if len(facts) < N_PER_SHAPE:
        print("⛔ 只取到 %d 只股票，需要 %d" % (len(facts), N_PER_SHAPE))
        return 1

    tasks, n_gold, n_blank, n_swap = [], 0, 0, 0
    for si, fn in enumerate(SHAPES):
        for i in range(N_PER_SHAPE):
            f = facts[i]
            if fn is sh04:
                peers = [x["code"] for x in facts if x["industry"] == f["industry"] and x["code"] != f["code"]]
                if len(peers) < 6:
                    peers = [x["code"] for x in facts if x["code"] != f["code"]]
                shape, inp, schema, vals = fn(f, peers)
            else:
                shape, inp, schema, vals = fn(f)
            spec = build_spec(shape, schema, vals)
            tid = "cs_%s_%02d" % (shape.split("_")[0].lower(), i + 1)
            assert_spec_strict(spec, tid)              # ⭐ 硬不变式：清空必红

            gold = gold_of(spec)
            ok, why = score(gold, spec)
            if not ok:
                print("⛔ %s 正解被判错：%s" % (tid, why))
                return 1
            n_gold += 1
            if score(blank_leaves(gold), spec)[0]:
                print("⛔ %s 清空仍判对" % tid)
                return 1
            n_blank += 1
            # 负控：换一个叶子值（⚠ 第一个键可能是 object ⇒ 递归到第一个**标量叶子**）
            bad = dict(gold)
            first = next(iter(spec["required"]))
            bad[first] = mutate_leaf(gold[first], spec["required"][first])
            if score(bad, spec)[0]:
                print("⛔ %s 换值仍判对（值判据无区分度）" % tid)
                return 1
            n_swap += 1

            tasks.append({
                "id": tid, "type": "format", "shape": shape,
                "input": inp,
                "criteria": {"schema": schema, "strict_spec": spec,
                             "gold": gold},
            })

    OUT.mkdir(parents=True, exist_ok=True)
    tp = OUT / "tasks.jsonl"
    with tp.open("w", encoding="utf-8", newline="\n") as fh:
        for t in tasks:
            fh.write(json.dumps(t, ensure_ascii=False) + "\n")

    import hashlib
    sha = hashlib.sha256(tp.read_bytes()).hexdigest()
    man = {
        "n": len(tasks),
        "shapes": [s.__name__ for s in SHAPES],
        "per_shape": N_PER_SHAPE,
        "role": "输出契约**形态**轴（⛔ 不含推理：所有值题面已给出，只做照抄）",
        "scorer": "evals/contract_ruler.py（严格：键/类型/枚举/长度/值/嵌套/拒多余键）",
        "negative_controls": {"gold_passes": n_gold, "blank_fails": n_blank, "swap_fails": n_swap},
        "source": "<EXCLUDED_DATA_ROOT>/database/market_data.db 最近 5 个交易日（截至 2026-10-22）",
        "sha256": sha,
    }
    (OUT / "MANIFEST.json").write_text(
        json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("写出 %d 题 → %s" % (len(tasks), tp))
    print("正解通过 %d/%d · 清空全红 %d/%d · 换值全红 %d/%d"
          % (n_gold, len(tasks), n_blank, len(tasks), n_swap, len(tasks)))
    print("sha256 =", sha)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
