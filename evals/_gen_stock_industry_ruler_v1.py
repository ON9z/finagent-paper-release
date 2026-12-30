# -*- coding: utf-8 -*-
"""尺子 v10：**股票名 → 申万一级行业**（金标直接取自数据库，⛔ 不经过老师）。

## 为什么造这把（结构理由，⛔ 不是「再多一把尺子」）
F18：契约只要能写进提示，就没有靶子。剩下三条逃逸里，本尺子打的是**第一条**——
**知识库大到装不进上下文**：
  · 学生（3B，`max_position_embeddings=32768`）**装不下**整张表 ⇒ 只能用**权重**；
  · 老师（deepseek-flash）装得下 ⇒ 必须**从上下文里找那一行**。
⇒ 两边**信息相同、取法不同**，这是唯一一条「权重天生可能赢」的结构。

## 两条子轴（同一池、同一名字级留出）
  ① `stock_l1_single`：问 1 只 ⇒ 答 1 个行业。量**单条**检索正确率。
  ② `stock_l1_batch10`：一次问 10 只 ⇒ **10 个字段全对**才算对。量**批量部署形状**。
     ⭐ 为什么要有 ②：单条 95% 的老师，在 10 条全对的严格口径下就是 0.95^10 ≈ 60%。
     这不是把题变难，这是**把真实用法放进判据**（一次请求问一批是部署常态）。

## 金标与过滤（每一条都能对回数据库）
  · 源：`market_data.db::stocks`（`name` / `industry_sw_l1` / `industry_sw_l3` / `code`）
  · ⛔ **剔除 `待分类`**（1551 条，22.5%）—— 那不是行业，是缺失值的占位符；
    留着它，尺子量的就是「模型会不会猜缺失」。
  · ⛔ **剔除名字里直接含行业名的**（166 条，2.5%）—— 那是**读题**不是**记忆**，标 `trivial`
    并**不入主分母**。
  · 同名多条只留一条（6716 → 去重）。

## 契约
  `T_full` = **全表**（含 ev 行 —— 老师必须有这份信息，否则比的不是取法而是有无线索）
  `T_none` = 空（老师从**记忆**里答；用来分开「表有没有用」与「表够不够大」）

## 划分
  `split_of(name)`：`sha256("si1_" + name)[:8] % 8 < 3 ⇒ ev`（按**名字**留出，⛔ 不按顺序切）
"""
from __future__ import annotations

import collections
import hashlib
import json
import pathlib
import random
import re
import sqlite3
import time

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
OUT = ROOT / "logs" / "tmp" / "_mc4" / "stock_industry_v1"
BATCH = 10
SEED = 20261023

# ⛔ 缺失值占位符：不是行业
JUNK = {"待分类", "暂无分类", "", None}


def split_of(name: str) -> str:
    h = int(hashlib.sha256(("si1_" + name).encode()).hexdigest()[:8], 16) % 8
    return "ev" if h < 3 else "ex"


def load_pool() -> tuple[list[dict], dict]:
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("SELECT name, industry_sw_l1, industry_sw_l3, code FROM stocks")
    rows = cur.fetchall()
    con.close()

    seen: set[str] = set()
    pool, dropped = [], collections.Counter()
    for name, l1, l3, code in rows:
        name = (name or "").strip()
        if not name:
            dropped["无名"] += 1
            continue
        if l1 in JUNK:
            dropped["无L1/待分类"] += 1
            continue
        if name in seen:
            dropped["同名重复"] += 1
            continue
        seen.add(name)
        # ⛔ 名字里直接含行业名 ⇒ 读题就能答，不算记忆
        trivial = bool(l1) and (l1 in name)
        pool.append({"name": name, "l1": l1, "l3": (l3 or ""), "code": code,
                     "trivial": trivial, "split": split_of(name)})
    meta = {"source": "market_data.db::stocks", "db_rows": len(rows),
            "dropped": dict(dropped), "pool": len(pool),
            "pool_nontrivial": sum(1 for p in pool if not p["trivial"]),
            "l1_classes": len({p["l1"] for p in pool})}
    return pool, meta


def task_single(p: dict) -> dict:
    return {
        "id": "si1s_%s" % p["code"],
        "type": "extract",
        # ⚠ 2026-10-23 改：原来这里还有一句「只回行业名，不要解释。」
        #   ⇒ 它与 `build_prompt` 追加的 `输出契约（必须严格遵守）：{"fields": {<字段名>: <值>}}`
        #   **互相矛盾**（一个要裸字符串、一个要 JSON 包一层）⇒ 模型照前一句做就会被判「无解析」，
        #   那是**格式失败**却被记成**知识失败** ⇒ **制造假靶子**（S 格唯一要防的方向）。
        #   格式归契约管，题面只留问题本身。
        "input": "用户问：「%s」属于申万一级行业中的哪一个？" % p["name"],
        "criteria": {"fields": {"industry": p["l1"]}},
        "slots": {"name": p["name"], "code": p["code"], "l1": p["l1"],
                  "trivial": p["trivial"], "split": p["split"]},
        "pair": "P_stock_l1", "sub_axis": "stock_l1_single",
    }


def task_batch(group: list[dict], k: int) -> dict:
    lines = "\n".join("%d. %s" % (i + 1, p["name"]) for i, p in enumerate(group))
    # ⚠ 字段名用「股1..股k」而不是数组：`_score_extract` 逐字段精确比，数组会被归一成整串
    #   ⇒ 一处错和十处错都只算「一个字段错」，批量口径就没了。
    fields = {"股%d" % (i + 1): p["l1"] for i, p in enumerate(group)}
    return {
        "id": "si1b_%s" % ("_".join(p["code"] for p in group)),
        "type": "extract",
        # ⚠ 同 `task_single`：删掉「⛔ 不要解释」（与输出契约冲突，会把格式失败记成知识失败）。
        # ⚠ 必须显式说「编号 N ⇒ 字段 股N」：不然模型要靠猜键映射，而**猜不中会被记成知识错**
        #   （同 `build_prompt:292` 那条注释的老坑：别让模型猜一个没展示过的契约）。
        "input": ("下面 %d 只股票各属于申万一级行业中的哪一个？\n%s\n"
                  "编号 N 的股票对应输出字段 股N。" % (len(group), lines)),
        "criteria": {"fields": fields},
        "slots": {"names": [p["name"] for p in group],
                  "codes": [p["code"] for p in group],
                  "l1s": [p["l1"] for p in group],
                  "trivial": all(p["trivial"] for p in group),
                  "split": group[0]["split"]},
        "pair": "P_stock_l1", "sub_axis": "stock_l1_batch%d" % k,
    }


def contract_full(pool: list[dict]) -> str:
    rows = "\n".join("%s → %s" % (p["name"], p["l1"]) for p in pool)
    return ("以下是股票名称到申万一级行业的对照表（共 %d 条）：\n%s" % (len(pool), rows))


def selftest(tasks_single, tasks_batch, contracts, pool) -> int:
    bad = 0
    ev = [p for p in pool if p["split"] == "ev"]
    ex = [p for p in pool if p["split"] == "ex"]
    print("[1] 池 %d · ev %d + ex %d = %d（必须相等）" % (len(pool), len(ev), len(ex), len(ev) + len(ex)))
    bad += (len(ev) + len(ex) != len(pool))
    print("[2] split 取值只有两种：%s" % sorted({p["split"] for p in pool}))
    bad += (sorted({p["split"] for p in pool}) != ["ev", "ex"])
    print("[3] 待分类 0 条 · 名字含标签的 %d 条（都标了 trivial）"
          % sum(1 for p in pool if p["trivial"]))
    bad += sum(1 for p in pool if p["l1"] in JUNK)
    # ① 单条：criteria 与 slots 一致，名字唯一
    ids = [t["id"] for t in tasks_single]
    print("[4] 单条题 %d · id 去重 %d" % (len(ids), len(set(ids))))
    bad += (len(ids) != len(set(ids))) + (len(ids) != len(pool))
    mism = sum(1 for t in tasks_single if t["criteria"]["fields"]["industry"] != t["slots"]["l1"])
    print("[5] 单条题 criteria 与 slots 不一致：%d（必须 0）" % mism)
    bad += mism
    # ② 批量：每题 10 个字段，字段名连续，值来自 slots
    kset, kbad = set(), 0
    for t in tasks_batch:
        f = t["criteria"]["fields"]
        kset.add(len(f))
        want = {"股%d" % (i + 1): v for i, v in enumerate(t["slots"]["l1s"])}
        if f != want:
            kbad += 1
        if [t["slots"]["names"][int(k[1:]) - 1] for k in f] != t["slots"]["names"]:
            kbad += 1
    print("[6] 批量题 %d · 每题字段数 %s（必须 = {%d}）· 字段与 slots 不符 %d"
          % (len(tasks_batch), sorted(kset), BATCH, kbad))
    bad += kbad + (kset != {BATCH})
    # ③ 批量组的 split 单一（⛔ 不许一题里混 ev/ex，否则留出被稀释）
    mixed = sum(1 for t in tasks_batch if any(p["split"] != t["slots"]["split"] for p in pool
                                              if p["name"] in t["slots"]["names"]))
    print("[7] 批量题里混了两种 split：%d（必须 0）" % mixed)
    bad += mixed
    # ④ 批量题之间、以及与单条题之间，同 split 内**不重复用同一只股票**
    used = collections.Counter()
    for t in tasks_batch:
        for n in t["slots"]["names"]:
            used[n] += 1
    dup = sum(1 for n, c in used.items() if c > 1)
    print("[8] 批量题内部重复使用的股票：%d（必须 0）" % dup)
    bad += dup
    # ⑤ 契约：T_full 覆盖**全池**（含 ev —— 老师必须有这份信息）
    cf = contracts["T_full"]["text"]
    miss = [p["name"] for p in pool if ("%s → %s" % (p["name"], p["l1"])) not in cf]
    print("[9] 契约缺行：%d（必须 0）· 契约 %d 字" % (len(miss), len(cf)))
    bad += len(miss)
    print("[10] T_none 为空：%s" % (contracts["T_none"]["text"] == ""))
    bad += (contracts["T_none"]["text"] != "")
    print("\n%s" % ("✅ 自证通过" if bad == 0 else "⛔ 自证失败 %d 项" % bad))
    return 0 if bad == 0 else 3


def main() -> int:
    pool, meta = load_pool()
    print("[0] 源 %d 行 ⇒ 池 %d（剔除 %s）· L1 类别 %d"
          % (meta["db_rows"], meta["pool"], meta["dropped"], meta["l1_classes"]))
    if len(pool) < 500:
        print("⛔ 池太小，拒绝落盘")
        return 2

    single = [task_single(p) for p in pool]

    # 批量：**在每个 split 内**按固定 seed 打乱后切成 10 只一组；凑不满的尾组丢弃（不掺 split）
    rng = random.Random(SEED)
    batch = []
    for sp in ("ev", "ex"):
        grp = [p for p in pool if p["split"] == sp]
        rng.shuffle(grp)
        for i in range(0, len(grp) - BATCH + 1, BATCH):
            batch.append(task_batch(grp[i:i + BATCH], BATCH))

    contracts = {"T_full": {"text": contract_full(pool)},
                 "T_none": {"text": ""}}
    for k, v in contracts.items():
        v["sha256"] = hashlib.sha256(v["text"].encode()).hexdigest()
        v["chars"] = len(v["text"])

    rc = selftest(single, batch, contracts, pool)
    if rc:
        print("⛔ 自证没过 ⇒ 不落盘")
        return rc

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tasks_single.jsonl").write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in single) + "\n", encoding="utf-8")
    (OUT / "tasks_batch10.jsonl").write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in batch) + "\n", encoding="utf-8")
    (OUT / "contracts.json").write_text(json.dumps(contracts, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    (OUT / "MANIFEST.json").write_text(json.dumps({
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "generator": "evals/_gen_stock_industry_ruler_v1.py",
        "seed": SEED, "batch": BATCH,
        **meta,
        "n_single": len(single), "n_batch": len(batch),
        "contracts": {k: {"chars": v["chars"], "sha256": v["sha256"]} for k, v in contracts.items()},
        "sha256": {"tasks_single.jsonl": hashlib.sha256(
                       (OUT / "tasks_single.jsonl").read_bytes()).hexdigest(),
                   "tasks_batch10.jsonl": hashlib.sha256(
                       (OUT / "tasks_batch10.jsonl").read_bytes()).hexdigest()},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘 %s" % OUT)
    print("  单条 %d 题 · 批量 %d 题 · 契约 %d 字" % (len(single), len(batch), len(contracts["T_full"]["text"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
