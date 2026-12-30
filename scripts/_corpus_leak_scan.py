# -*- coding: utf-8 -*-
"""**语料/评测重文扫描**（生产者）—— 铁律 `T-e` 的唯一生产者。

═══ 它判什么（四层，逐级更松，⛔ 不合并成一个数）═══
  L1   逐字节相等
  L2   剥掉共享脚手架（「输出契约」之后 + 任何以 `[契约` 开头的行）+ 归一空白/标点/全半角后相等
  L2b  再只取「任务：」之后的**真任务句**（检验「套了个干扰外壳」的族）
  L3   归一后单向子串（len ≥ 8）
  L4   **按 gold（tool + args）判「是不是同一任务」** —— 只对 L1/L2/L2b/L3 的候选算
       ⚠ 2026-10-26 实伤：我先按**字面**把 4 条 L3 命中判成「假阳性」（`电子` ⊂ `消费电子`、
         `饮料` ⊂ `食品饮料`），核 gold 后发现**全错**：训练题 gold = `{"industry":"电子"}`，
         评测题老师答案也是 `{"industry":"电子"}` ⇒ 同一工具同一参数 = **同一任务**。
       ⇒ **「同一任务」的粒度是 (tool, args)，⛔ 不是字符串包含**（准则 29）。
       ⇒ L3 只能产**候选**；L4 才是**计数**。未判的候选必须显式列 `undecided`，⛔ 不许当 0。
⚠ `L1 == 0` 与 `L2 == 0` **不是同一句话**：hv2 实测过「逐字比被共享脚手架骗过」。
⚠ 本件**不**覆盖**同义改写 / 同槽位不同措辞** —— 那一层仍未闭，产物里显式写 `synonym_layer: "open"`。

═══ 三个控制（⛔ 缺一个，这份 0 就不算数；准则 10）═══
  正控：拿一条训练题面原样冒充评测题 ⇒ L1/L2 都必须命中
  负控1：同模板不同槽位（白酒/饮料）⇒ L2 必须不等、L3 必须不互含
  负控2：同一句 + **后缀**脚手架 ⇒ L2 必须命中（v1 就是死在只剥前缀）
任一控制不成立 ⇒ **rc=2，读数作废**（⛔ 不许降级成 0）

用法：
  python -X utf8 scripts/_corpus_leak_scan.py \
      --train logs/tmp/_mc4/magnet_corpus_v2/train_prompts.jsonl \
      --eval  logs/holdout/tc1095_run_20261026/tasks.jsonl \
      --subsets S2=logs/holdout/.../sub_S2_magnet.txt \
      --subsets S3=logs/holdout/.../sub_S3_magnet_heldout_name.txt \
      --out   logs/holdout/tc1095_run_20261026/leak_scan.json
退出码：0 = 扫完且三控制成立；2 = 控制不成立或输入不合法
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import pathlib
import re
import sys

PUNCT = "，。、；：？！“”‘’（）【】《》〈〉…—～·「」『』,.;:?!\"'()[]{}<>-_/\\|`~@#$%^&*+="
MIN_SUB = 8


def strip_scaffold(text: str) -> str:
    """去共享脚手架：「输出契约」及之后 + 任何以 `[契约` 开头的行（⛔ 不只剥前缀）。"""
    t = text.split("输出契约")[0]
    return "\n".join(ln for ln in t.splitlines() if not ln.lstrip().startswith("[契约"))


def task_sentence(text: str) -> str:
    t = strip_scaffold(text)
    if "任务：" in t:
        t = t.rsplit("任务：", 1)[1]
    return t


def norm(text: str) -> str:
    t = re.sub(r"\s+", "", text)
    for ch in PUNCT:
        t = t.replace(ch, "")
    out = []
    for ch in t:
        o = ord(ch)
        out.append(chr(o - 0xFEE0) if 0xFF01 <= o <= 0xFF5E else ch)
    return "".join(out)


def _text_of(row: dict) -> str:
    return row.get("prompt") or row.get("input") or ""


def _sha8(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:8]


def canon(obj) -> str | None:
    """把 `{"tool":..,"args":{..}}` 规整成可比较的串。取不到 ⇒ None（⛔ 不当相等）。"""
    if not isinstance(obj, dict):
        return None
    t = obj.get("tool")
    a = obj.get("args")
    if not isinstance(t, str) or not isinstance(a, dict):
        return None
    return t + "|" + json.dumps(a, ensure_ascii=False, sort_keys=True)


def load_train_gold(path: pathlib.Path) -> dict[str, str]:
    out = {}
    for ln in path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        c = canon(r.get("y_hard"))
        if c:
            out[r["id"]] = c
    return out


def load_eval_gold(path: pathlib.Path) -> tuple[dict[str, str | None], dict[str, bool]]:
    """返回 (id → 规整后的答案, id → 该答案是多数票且判对)。取不到 ⇒ None。"""
    d = json.loads(path.read_text(encoding="utf-8"))
    ans, firm = {}, {}
    for r in (d.get("recs") or d.get("results") or []):
        rid = r.get("id")
        if rid is None:
            continue
        raw = r.get("raw")
        try:
            ans[rid] = canon(json.loads(raw)) if isinstance(raw, str) else canon(raw)
        except Exception:  # noqa: BLE001
            ans[rid] = None
        v = r.get("ok_votes")
        firm[rid] = bool(r.get("ok")) and isinstance(v, list) and bool(v) and all(v)
    return ans, firm


def controls(train_texts: list[str]) -> dict:
    """三控制。⛔ 用**本条训练语料自己的**一条当正控，而不是编一句。"""
    t_l1 = set(train_texts)
    t_l2 = {norm(strip_scaffold(v)) for v in train_texts}
    cp = train_texts[0]
    pos = (cp in t_l1, norm(strip_scaffold(cp)) in t_l2)

    a, b = "列出白酒行业的所有成分股。", "列出饮料行业的所有成分股。"
    na, nb = norm(strip_scaffold(a)), norm(strip_scaffold(b))
    neg1 = (na != nb, not (na in nb or nb in na))

    suffix = "在问财里检索『高股息 破净 央企』的公告。\n[契约补充] 参数 channel 的取值必须是英文枚举。"
    neg2 = norm(strip_scaffold(suffix)) == norm(strip_scaffold("在问财里检索『高股息 破净 央企』的公告。"))
    return {
        "正控_L1_L2": list(pos), "负控1_L2不等_L3不互含": list(neg1), "负控2_后缀脚手架": neg2,
        "all_ok": bool(all(pos) and all(neg1) and neg2),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--eval", required=True)
    ap.add_argument("--subsets", action="append", default=[], metavar="NAME=IDS_TXT")
    ap.add_argument("--train-gold", default=None, help="y_hard.jsonl（id → y_hard.tool/args）")
    ap.add_argument("--eval-gold", default=None, help="老师件 JSON（recs[].raw / ok_votes）")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    tr_p, ev_p = pathlib.Path(a.train), pathlib.Path(a.eval)
    tr_raw, ev_raw = tr_p.read_bytes(), ev_p.read_bytes()
    train = [json.loads(l) for l in tr_raw.decode("utf-8").splitlines() if l.strip()]
    evals = [json.loads(l) for l in ev_raw.decode("utf-8").splitlines() if l.strip()]
    if not train or not evals:
        print("⛔ 输入为空：train %d / eval %d" % (len(train), len(evals)))
        return 2
    tr_texts = [_text_of(r) for r in train]
    if not all(tr_texts):
        print("⛔ 训练件里有空题面（取不到 prompt/input）")
        return 2

    ctl = controls(tr_texts)
    print("[ctl] 正控 L1/L2=%s  负控1 L2≠/L3不互含=%s  负控2 后缀脚手架=%s"
          % (tuple(ctl["正控_L1_L2"]), tuple(ctl["负控1_L2不等_L3不互含"]), ctl["负控2_后缀脚手架"]))
    if not ctl["all_ok"]:
        print("⛔ 控制不成立 ⇒ 读数作废（rc=2，⛔ 不塌成 0）")
        return 2

    t_l1_by: dict[str, list[str]] = collections.defaultdict(list)
    t_l2_by: dict[str, list[str]] = collections.defaultdict(list)
    t_l2b_by: dict[str, list[str]] = collections.defaultdict(list)
    for r, txt in zip(train, tr_texts):
        t_l1_by[txt].append(r["id"])
        t_l2_by[norm(strip_scaffold(txt))].append(r["id"])
        t_l2b_by[norm(task_sentence(txt))].append(r["id"])
    t_l2_sorted = sorted(t_l2_by)

    hits = {"L1": [], "L2": [], "L2b": [], "L3": []}
    detail = []
    matched: dict[str, set[str]] = {}
    for r in evals:
        rid, raw = r["id"], _text_of(r)
        if not raw:
            print("⛔ 评测件 %s 没有题面字段" % rid)
            return 2
        n2 = norm(strip_scaffold(raw))
        if raw in t_l1_by:
            hits["L1"].append(rid)
            matched.setdefault(rid, set()).update(t_l1_by[raw])
            detail.append({"id": rid, "level": "L1", "train_ids": t_l1_by[raw][:3]})
        if n2 in t_l2_by:
            hits["L2"].append(rid)
            matched.setdefault(rid, set()).update(t_l2_by[n2])
            detail.append({"id": rid, "level": "L2", "train_ids": t_l2_by[n2][:3]})
        key_b = norm(task_sentence(raw))
        if key_b in t_l2b_by:
            hits["L2b"].append(rid)
            matched.setdefault(rid, set()).update(t_l2b_by[key_b])
            detail.append({"id": rid, "level": "L2b", "train_ids": t_l2b_by[key_b][:3]})
        if len(n2) >= MIN_SUB:
            for tv in t_l2_sorted:
                if len(tv) >= MIN_SUB and (n2 in tv or tv in n2):
                    hits["L3"].append(rid)
                    matched.setdefault(rid, set()).update(t_l2_by[tv])
                    detail.append({"id": rid, "level": "L3", "train_ids": t_l2_by[tv][:3]})
                    break

    # ── L4：对每个候选按 gold 判「是不是同一任务」（准则 29：L3 只能出候选）──
    l4: dict[str, list[str]] = {"confirmed": [], "different": [], "undecided": []}
    l4_detail = []
    if a.train_gold and a.eval_gold:
        tg = load_train_gold(pathlib.Path(a.train_gold))
        eg, firm = load_eval_gold(pathlib.Path(a.eval_gold))
        for rid in sorted(matched):
            tra = [tg[t] for t in matched[rid] if t in tg]
            eva = eg.get(rid)
            if eva is None or not firm.get(rid) or not tra:
                l4["undecided"].append(rid)
                l4_detail.append({"id": rid, "verdict": "undecided",
                                  "why": "评测答案取不到/非多数票，或训练 gold 缺"})
            elif eva in tra:
                l4["confirmed"].append(rid)
                l4_detail.append({"id": rid, "verdict": "same_task", "gold": eva,
                                  "via_train": [t for t in matched[rid] if tg.get(t) == eva][:3]})
            else:
                l4["different"].append(rid)
                l4_detail.append({"id": rid, "verdict": "different_task",
                                  "eval_gold": eva, "train_gold": sorted(set(tra))[:3]})
    else:
        l4 = {"confirmed": [], "different": [], "undecided": sorted(matched),
              "note": "⛔ 未给 --train-gold/--eval-gold ⇒ L4 全部 unjudged，⛔ 不许当 0"} if matched else \
             {"confirmed": [], "different": [], "undecided": []}

    subsets: dict[str, dict] = {}
    for spec in a.subsets:
        name, _, path = spec.partition("=")
        ids = {x.strip() for x in pathlib.Path(path).read_text(encoding="utf-8").splitlines() if x.strip()}
        cand = set()
        for v in hits.values():
            cand |= set(v) & ids
        subsets[name] = {
            "ids_file": path, "n": len(ids),
            "hits": {lv: len(set(v) & ids) for lv, v in hits.items()},
            # ⭐ 判决器要的**候选 id 清单**（⛔ 不是计数）—— 每一条都必须被评审文件覆盖
            "candidate_ids": sorted(cand),
            "gold_hint": {"same_task": len(set(l4["confirmed"]) & ids),
                          "different": len(set(l4["different"]) & ids)},
        }

    art = {
        "asof": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "rule": "T-e 语料/评测重文四层扫描",
        "synonym_layer": "open",          # ⛔ 本件不覆盖同义改写
        "inputs": {
            "train": {"path": a.train, "n": len(train), "sha8": _sha8(tr_raw)},
            "eval": {"path": a.eval, "n": len(evals), "sha8": _sha8(ev_raw)},
        },
        "controls": ctl,
        "levels": {lv: {"n_hits": len(v), "ids": v[:200]} for lv, v in hits.items()},
        "gold_level": {
            "n_confirmed": len(l4["confirmed"]), "confirmed_ids": l4["confirmed"][:200],
            "n_different": len(l4["different"]), "different_ids": l4["different"][:200],
            "n_undecided": len(l4["undecided"]), "undecided_ids": l4["undecided"][:200],
            **({"note": l4["note"]} if "note" in l4 else {}),
        },
        "detail": detail[:300],
        "gold_detail": l4_detail[:300],
        "subsets": subsets,
        "producer": {"script": str(pathlib.Path(__file__).name), "min_sub": MIN_SUB},
    }
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(art, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    print("train %d · eval %d" % (len(train), len(evals)))
    for lv in ("L1", "L2", "L2b", "L3"):
        print("  %-4s %3d / %d  (候选)" % (lv, len(hits[lv]), len(evals)))
    print("  L4   same_task=%d · different_task=%d · undecided=%d  (按 gold 判，唯一的计数层)"
          % (len(l4["confirmed"]), len(l4["different"]), len(l4["undecided"])))
    for d in l4_detail:
        print("    %-13s %-24s %s" % (d["verdict"], d["id"], d.get("gold") or d.get("eval_gold") or d.get("why", "")))
    for name, s in subsets.items():
        print("  子集 %-4s n=%d  分层=%s  候选=%d  gold提示=%s"
              % (name, s["n"], s["hits"], len(s["candidate_ids"]), s["gold_hint"]))
    print("落盘 %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
