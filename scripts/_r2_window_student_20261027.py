# -*- coding: utf-8 -*-
"""R+2 · 设计 D 的**对照臂 `D0`**：完全不训练，只用「滑窗 + 跨窗聚合」跑现有 v5 学生。

⭐ 为什么先跑 D0（`docs/mc4-r2-extract-prereg-20261027.md` §10.4 逐字）：
   「`D0` | **无**（现有 v5 adapter） | 滑窗 + 聚合 | ⭐ **对照**：单靠滑窗/聚合能拿多少」
   且「**必要判据**：`D0` 相对单次全文（学生现状 39/379 = 10.3%）的方向 ——
   若滑窗/聚合**本来就降**，先报这个。」
⇒ 若不先量 D0 就去训 D1，涨了也分不清「训练」与「聚合」。

⚠ 窗口几何**必须**与 `_r2_window_ceiling_20261027.py` 逐字相同（否则 `C_D` 不再是本件的上界）：
   正文前 200 字(表头) + 换行 + 正文[i : i+440]，步长 376，i 从 0 起、到末尾为止。
⚠ 聚合规则 = §10.4 预注册的那几条，⛔ 不许跑完再挑：
   证券代码 / 证券简称 / 公告类型 / 是否关联交易 = **跨窗众数**，并列取**最早**的窗；
   首个金额_元 + 金额单位原文 = **最早的非空窗**（两者取同一窗）；
   依据语句 = **与金额同窗**；该窗为空则取最早的非空窗。
⚠ 判分器 = `_extract_ruler_20261027.py::score`（与老师/学生那两臂**同一把尺**）。
⚠ 单卡 8 GB ⇒ 不与其他 GPU 任务并发；逐窗追加落盘，崩了不丢已跑的窗。

用法：
  python -X utf8 scripts/_r2_window_student_20261027.py --dry
  python -X utf8 scripts/_r2_window_student_20261027.py --probe --limit 2  # 单窗 vs 批窗的速度与逐字一致
  python -X utf8 scripts/_r2_window_student_20261027.py --run --limit 2   # 先量速度
  python -X utf8 scripts/_r2_window_student_20261027.py --run --batch 4
  python -X utf8 scripts/_r2_window_student_20261027.py --agg-only        # 只用已落盘的窗做聚合

⚠ 实测成本（2026-10-27 21:2x，3 题 9 窗）：**~11 s/窗** ⇒ 全量 3,651 窗 ≈ **11 小时**。
  ⇒ 加 `--batch`（左填充）把同一次 generate 塞多条窗；`--probe` 验「批量输出与单窗逐字相同」
    （⛔ 不是只看速度：判据只认**判分相同 + 逐字相同**，不同就退回单窗）。
"""
from __future__ import annotations

import argparse
import collections
import glob
import importlib.util
import json
import os
import pathlib
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
SNAP7B_GLOB = r"D:\hf-cache\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\*"
ADAPTER = REPO / "logs/tmp/_mc4/arms_v5_20261026/s20261019"
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = FACE / "tasks_extract_20261027.jsonl"
MAX_NEW = 1024                                  # = 学生单次全文臂的同一预算

# ⚠ 与 `_r2_window_ceiling_20261027.py` 的默认参数逐字一致
# ⚠⚠ 2026-10-27 21:5x 改几何：200/440/376 **训不动**（87% 的训练行会被左砍掉 system+规则，见预注册 §13）
#    ⇒ 换成 120/280/220：全语料 100% 放得下 seq=1024，且重算的 `C_D` 仍是 379/379 = 100%
HEAD_CHARS = 120
WIN_CHARS = 280
STRIDE = 220

GEO_TAG = "geo%d-%d-%d" % (HEAD_CHARS, WIN_CHARS, STRIDE)
# ⚠ 产物名带**臂标签**：D1 的评测走同一个脚本、同一种几何，⛔ 不许覆盖 D0 的产物
OUT_TMPL = "window_%s_%s_20261027.json"
PART_TMPL = "window_%s_%s_20261027.jsonl"                 # 逐窗追加（断点）

MARK_T = "=== 公告标题 ==="
MARK_B = "=== 公告正文 ==="

MODE_FIELDS = ("证券代码", "证券简称", "公告类型", "是否关联交易")
AMOUNT_FIELDS = ("首个金额_元", "金额单位原文")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def resolve_snap() -> str:
    c = [d for d in glob.glob(SNAP7B_GLOB) if os.path.isfile(os.path.join(d, "config.json"))]
    if not c:
        raise SystemExit("⛔ 未找到 7B snapshot：%s" % SNAP7B_GLOB)
    c.sort(key=lambda d: os.path.getmtime(os.path.join(d, "config.json")))
    return c[-1]


def split_doc(inp: str):
    title = inp.split(MARK_T, 1)[-1].split(MARK_B, 1)[0].strip("\n").strip()
    body = inp.split(MARK_B, 1)[-1].lstrip("\n")
    return title, body


def windows_of(body: str):
    """⛔ 逐字照抄 ceiling 脚本；改这里 = `C_D` 不再是上界。"""
    head = body[:HEAD_CHARS]
    wins, i = [], 0
    while i < len(body):
        wins.append(head + "\n" + body[i:i + WIN_CHARS])
        if i + WIN_CHARS >= len(body):
            break
        i += STRIDE
    return wins


def window_task(task: dict, win_text: str) -> dict:
    """只换正文；题目/契约/字段名单全不动（= 评测题面，⛔ 不另造一个题面）。"""
    prefix = task["input"].split(MARK_B, 1)[0]
    t = dict(task)
    t["input"] = prefix + MARK_B + "\n" + win_text
    return t


def _key(v):
    """众数比较用的归一键（只用于**计数**；输出仍用学生原样值）。"""
    if v is None:
        return None
    if isinstance(v, bool):
        return ("b", v)
    if isinstance(v, (int, float)):
        return ("n", repr(float(v)))
    s = str(v).strip().lower()
    try:
        return ("n", repr(float(s.replace(",", "").replace("%", ""))))
    except Exception:
        return ("s", s)


def aggregate(win_fields: list[dict], rel_or: bool = True) -> tuple[dict, dict]:
    """跨窗聚合。返回 (候选 fields, 逐字段来源窗号)。

    ⚠ `rel_or` 两个口径**都要报**（预注册 §12.4：修订会让读数变高，⛔ 不许只报高的那列）：
      - `True`  = §12 修订：`是否关联交易` = **OR**（任何一个窗出现 ⇒ true；与字段自己的定义同形）
      - `False` = §10.4 原预注册：`是否关联交易` = **众数**
    其余字段两个口径**完全相同**。
    """
    n = len(win_fields)
    src = {}
    agg = {}

    # ① 众数类：并列取最早的窗
    for f in MODE_FIELDS:
        if f == "是否关联交易" and rel_or:
            # ⭐ 定义是「标题或正文出现『关联交易』= true」⇒ 文档级 = OR。众数会把只出现在 1–2 个窗里的
            #    true 投成 false（自证实测：oracle 逐窗字段下 9/96 题因此被判错）。OR 与定义同形。
            hit = [i for i, wf in enumerate(win_fields) if wf.get(f) is True]
            if hit:
                agg[f], src[f] = True, hit[0]
            else:
                vals = [(i, wf.get(f)) for i, wf in enumerate(win_fields) if wf.get(f) is not None]
                agg[f], src[f] = (False, None) if not vals else (vals[0][1], vals[0][0])
            continue
        cnt, rep, first = collections.Counter(), {}, {}
        for i, wf in enumerate(win_fields):
            v = wf.get(f)
            k = _key(v)
            if k is None:
                continue
            cnt[k] += 1
            rep.setdefault(k, (v, i))
            first.setdefault(k, i)
        if not cnt:
            agg[f] = None
            src[f] = None
            continue
        best = max(cnt.items(), key=lambda kv: (kv[1], -first[kv[0]]))   # 次数高者胜；并列取最早
        agg[f] = rep[best[0]][0]
        src[f] = rep[best[0]][1]

    # ② 金额组：最早的非空金额窗；单位取同一窗
    j = None
    for i, wf in enumerate(win_fields):
        if wf.get("首个金额_元") is not None:
            j = i
            break
    if j is None:
        agg["首个金额_元"] = None
        agg["金额单位原文"] = None
        src["首个金额_元"] = src["金额单位原文"] = None
    else:
        agg["首个金额_元"] = win_fields[j].get("首个金额_元")
        agg["金额单位原文"] = win_fields[j].get("金额单位原文")
        src["首个金额_元"] = src["金额单位原文"] = j

    # ③ 依据语句：与金额同窗；该窗为空 ⇒ 最早的非空窗
    order = ([j] if j is not None else []) + [i for i in range(n) if i != j]
    agg["依据语句"] = None
    src["依据语句"] = None
    for i in order:
        if win_fields[i].get("依据语句") is not None:
            agg["依据语句"] = win_fields[i]["依据语句"]
            src["依据语句"] = i
            break
    return agg, src


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--agg-only", action="store_true")
    ap.add_argument("--probe", action="store_true",
                    help="单窗 vs 批窗：速度 + 逐字一致（⛔ 不一致就不许用批量）")
    ap.add_argument("--batch", type=int, default=1)
    ap.add_argument("--sample", type=int, default=0,
                    help="按固定 seed 抽 N 题（⭐ 只用于「必要判据」的方向读；全量 379 留给主判据）")
    ap.add_argument("--seed", type=int, default=20261019)
    ap.add_argument("--max-windows", type=int, default=0,
                    help="本次最多跑多少窗（⭐ 前台分块用：一次 ≤65 窗 ≈ 9 分钟，崩了只丢一块）")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--adapter", default="",
                    help="默认 = v5 臂（D0）；D1 评测传 arms_d1_*/s20261019（⛔ 不传就还是 D0 的权重）")
    ap.add_argument("--tag", default="D0",
                    help="产物名里的臂标签（D1 用 `--tag D1`；⛔ 不换标签会覆盖 D0 的产物）")
    a = ap.parse_args()

    adapter_dir = (REPO / a.adapter).resolve() if a.adapter else ADAPTER
    out_path = FACE / (OUT_TMPL % (a.tag, GEO_TAG))
    part_path = FACE / (PART_TMPL % (a.tag, GEO_TAG))
    if a.tag != "D0" and part_path.exists():
        print("⚠ 臂 %s 已有 %d 窗断点（继续追加）" % (a.tag, len(part_path.read_text(encoding='utf-8').splitlines())))
    print("[臂] tag=%s · adapter=%s · 产物=%s" % (a.tag, adapter_dir, out_path.name))

    sys.path.insert(0, str(REPO / "scripts"))
    M = _load("mc4_probe_eval", REPO / "scripts/mc4_probe_eval.py")
    R = _load("extract_ruler", REPO / "scripts/_extract_ruler_20261027.py")

    tasks = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    plan = []
    for t in tasks:
        _, body = split_doc(t["input"])
        plan.append((t, windows_of(body)))
    n_win_total = sum(len(w) for _, w in plan)
    print("[计划] %d 题 · 窗总数 %d · 平均 %.2f（几何：表头 %d + 窗 %d / 步长 %d）"
          % (len(plan), n_win_total, n_win_total / len(plan), HEAD_CHARS, WIN_CHARS, STRIDE))

    if a.sample:
        import random
        idx = sorted(random.Random(a.seed).sample(range(len(plan)), a.sample))
        plan = [plan[i] for i in idx]
        n_win_total = sum(len(w) for _, w in plan)
        print("[抽样] seed=%d 抽 %d 题 ⇒ %d 窗 · id=%s"
              % (a.seed, len(plan), n_win_total,
                 ",".join(t["id"] for t, _ in plan[:6]) + "…"))
    if a.limit:
        plan = plan[:a.limit]
        n_win_total = sum(len(w) for _, w in plan)
        print("[限流] 只跑前 %d 题 ⇒ %d 窗" % (len(plan), n_win_total))

    # ── 已落盘的窗（断点）──
    rows = []
    if part_path.exists():
        for line in part_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        print("[断点] 已有 %d 窗" % len(rows))
    have = {(r["id"], r["wi"]) for r in rows}

    if a.dry:
        t, wins = plan[0]
        print("[dry] 题 %s 共 %d 窗；第 0 窗题面尾部：" % (t["id"], len(wins)))
        print(window_task(t, wins[0])["input"][-520:])
        return 0

    agg_only = a.agg_only or not (a.run or a.probe)

    if not agg_only:
        M.SNAP = resolve_snap()
        M.MAX_NEW = MAX_NEW
        print("[eval] SNAP=%s" % M.SNAP, flush=True)
        if not (adapter_dir / "adapter_model.safetensors").exists():
            print("⛔ adapter 缺：%s" % adapter_dir)
            return 2

        from transformers import AutoTokenizer, BitsAndBytesConfig
        import torch
        m = M.build_arm("R_nf4", str(adapter_dir), torch, BitsAndBytesConfig)
        tok = AutoTokenizer.from_pretrained(M.SNAP)
        if tok.pad_token is None:
            tok.pad_token = tok.eos_token
        from torch.nn.attention import SDPBackend, sdpa_kernel
        tok.padding_side = "left"                 # ⚠ 左填充：右填充会把 pad 掺进生成位

        def gen_many(prompts: list[str], bsz: int) -> list[str]:
            """批量生成（bsz=1 时就是 `M.gen_reply` 的同一条路，只是不逐条重建模板）。"""
            outs = []
            for s in range(0, len(prompts), bsz):
                chunk = prompts[s:s + bsz]
                if bsz == 1:
                    with sdpa_kernel([SDPBackend.CUDNN_ATTENTION, SDPBackend.MATH]):
                        outs.append(M.gen_reply(m, tok, chunk[0]))
                    continue
                texts = [tok.apply_chat_template(
                    [{"role": "system", "content": M.SYSTEM}, {"role": "user", "content": p}],
                    tokenize=False, add_generation_prompt=True) for p in chunk]
                enc = tok(texts, add_special_tokens=False, return_tensors="pt", padding=True).to(m.device)
                n_in = enc.input_ids.shape[1]
                with torch.no_grad():
                    with sdpa_kernel([SDPBackend.CUDNN_ATTENTION, SDPBackend.MATH]):
                        out = m.generate(**enc, do_sample=False, max_new_tokens=MAX_NEW,
                                         pad_token_id=tok.pad_token_id or tok.eos_token_id)
                for i in range(len(chunk)):
                    outs.append(tok.decode(out[i][n_in:], skip_special_tokens=True))
            return outs

        if a.probe:
            K = 8
            probe = [(t, wi, w) for t, wins in plan for wi, w in enumerate(wins)][:K]
            prompts = [M.build_prompt(window_task(t, w)) for t, _, w in probe]
            print("[probe] 单窗 ×%d …" % len(prompts), flush=True)
            t0 = time.time()
            single = gen_many(prompts, 1)
            dt1 = time.time() - t0
            print("[probe] 单窗 %.2f s/窗" % (dt1 / len(prompts)), flush=True)
            for bsz in (a.batch if a.batch > 1 else 4,):
                print("[probe] 批窗 batch=%d …" % bsz, flush=True)
                torch.cuda.empty_cache()
                t0 = time.time()
                try:
                    batched = gen_many(prompts, bsz)
                except RuntimeError as e:
                    print("[probe] ⛔ 批量 OOM：%s" % str(e).splitlines()[0][:160])
                    batched = None
                if batched is None:
                    continue
                dtb = time.time() - t0
                same_raw = sum(1 for x, y in zip(single, batched) if x == y)
                same_fld = sum(1 for x, y in zip(single, batched)
                               if M.parse_json_reply(x) == M.parse_json_reply(y))
                print("[probe] 批窗 %.2f s/窗（×%.2f）· 逐字相同 %d/%d · 解析后相同 %d/%d"
                      % (dtb / len(prompts), dt1 / dtb, same_raw, len(prompts), same_fld, len(prompts)),
                      flush=True)
                if same_raw != len(prompts):
                    print("[probe] ⚠ 逐字不同 ⇒ 只许用「解析后相同」来决定能不能批量；"
                          "若解析也不同，批量这条路作废（⛔ 不许拿它冒充单窗读数）")
            return 0

        todo = [(t, wi, w) for t, wins in plan
                for wi, w in enumerate(wins) if (t["id"], wi) not in have]
        if a.max_windows:
            todo = todo[:a.max_windows]
        print("[断点] 本次要跑 %d 窗（已完成 %d）" % (len(todo), len(have)), flush=True)

        t0 = time.time()
        fp = part_path.open("a", encoding="utf-8")
        n_done = 0
        for s in range(0, len(todo), a.batch):
            chunk = todo[s:s + a.batch]
            prompts = [M.build_prompt(window_task(t, w)) for t, _, w in chunk]
            try:
                raws = gen_many(prompts, a.batch)
                errs = [None] * len(chunk)
            except RuntimeError as e:
                if "out of memory" not in str(e).lower():
                    raise
                import gc
                gc.collect()
                torch.cuda.empty_cache()
                print("  ⚠ 批窗 OOM（batch=%d）⇒ 本块退回单窗重试" % a.batch, flush=True)
                raws, errs = [], []
                for p in prompts:
                    try:
                        raws += gen_many([p], 1)
                        errs.append(None)
                    except RuntimeError as e2:
                        if "out of memory" not in str(e2).lower():
                            raise
                        gc.collect()
                        torch.cuda.empty_cache()
                        raws.append("")
                        errs.append("oom")
            for (t, wi, _w), raw, err in zip(chunk, raws, errs):
                cand = M.parse_json_reply(raw)
                flds = cand.get("fields") if isinstance(cand, dict) else None
                row = {"id": t["id"], "wi": wi,
                       "n_win": len(windows_of(split_doc(t["input"])[1])),
                       "fields": flds if isinstance(flds, dict) else None,
                       "raw": raw, "err": err}
                rows.append(row)
                fp.write(json.dumps(row, ensure_ascii=False) + "\n")
                n_done += 1
                if err == "oom":
                    print("  ⚠ OOM @ %s#%d（记 oom，继续）" % (t["id"], wi), flush=True)
            fp.flush()
            if n_done % 50 < a.batch:
                el = time.time() - t0
                print("  %d/%d 窗 · %.1f s/窗 · 预计剩余 %.1f 分钟"
                      % (n_done, len(todo), el / n_done, el / n_done * (len(todo) - n_done) / 60),
                      flush=True)
        fp.close()

    # ── 聚合 + 判分（只用**窗已齐全**的题）──
    by_task = collections.defaultdict(dict)
    for r in rows:
        by_task[r["id"]][r["wi"]] = r
    res, incomplete = [], 0
    for t, wins in plan:
        d = by_task.get(t["id"], {})
        if len(d) < len(wins) or any(i not in d for i in range(len(wins))):
            incomplete += 1
            continue
        win_fields = [d[i]["fields"] if isinstance(d[i]["fields"], dict) else {} for i in range(len(wins))]
        # ⚠ 两套口径**同一批窗**上各算一次（§12.4：修订会让读数变高 ⇒ 必须两列都报）
        agg, src = aggregate(win_fields, rel_or=True)
        ok, why = R.score(t["criteria"]["fields"], {"fields": agg}, R.doc_of(t["input"]))
        agg0, _src0 = aggregate(win_fields, rel_or=False)
        ok0, _why0 = R.score(t["criteria"]["fields"], {"fields": agg0}, R.doc_of(t["input"]))
        res.append({"id": t["id"], "pass": ok, "pass_prereg": ok0, "fields_ok": why,
                    "n_win": len(wins), "agg": agg, "agg_prereg": agg0, "src_win": src,
                    "n_null_win": sum(1 for wf in win_fields if not wf),
                    "n_oom_win": sum(1 for i in range(len(wins)) if d[i].get("err") == "oom")})

    n = len(res)
    npass = sum(r["pass"] for r in res)
    npass0 = sum(r["pass_prereg"] for r in res)
    print()
    if n == 0:
        print("⛔ 还没有任何一题窗齐全 ⇒ 无读数（⛔ 这不是 0 分）")
        return 3
    # ⚠ 2026-10-29 实伤订正：这里原写死 "D0（**未训练**）"，D1 评测也打印同一句
    #   ⇒ 链日志里 D1 的读数被挂上 D0 的名字（§十 虚假归因）。改为由 --tag 驱动。
    print("★ %s（滑窗+聚合%s）：%d/%d = %.1f%%（§12 修订：关联交易=OR）  未齐全 %d 题"
          % (a.tag, "，**未训练**" if a.tag == "D0" else "",
             npass, n, 100.0 * npass / n, incomplete))
    print("  ⚠ 同一批窗、§10.4 原预注册（关联交易=众数）：%d/%d = %.1f%%"
          % (npass0, n, 100.0 * npass0 / n))
    print("  对照 · 学生单次全文：39/379 = 10.3%（上界 70/379 = 18.5%）· 老师 209/379 = 55.1%")
    print("  窗内 OOM 合计 %d" % sum(r["n_oom_win"] for r in res))
    # ⚠ 同上：`_what` 原来也写死 D0 ⇒ **身份字段撒谎**（产物里 `_adapter` 却是 D1 的）。
    payload = {"_what": "R+2 设计 D · 臂 %s：滑窗 + 跨窗聚合%s"
                        % (a.tag, "（⛔ 无训练）" if a.tag == "D0" else ""),
               "_adapter": str(adapter_dir), "_quant": "R_nf4", "_max_new": MAX_NEW,
               "_geometry": {"head": HEAD_CHARS, "win": WIN_CHARS, "stride": STRIDE},
               "_sample": a.sample, "_seed": a.seed,
               "_task_ids": [t["id"] for t, _ in plan],
               "_aggregation": "§12 修订：关联交易=OR；代码/简称/类型=众数(并列取最早)；"
                               "金额组取最早非空窗；依据语句与金额同窗",
               "_aggregation_prereg": "§10.4 原样：**关联交易=众数**，其余同上 ⇒ `_n_pass_prereg` 那一列",
               "_scorer": "scripts/_extract_ruler_20261027.py::score",
               "_n_tasks_scored": n, "_n_pass": npass, "_n_pass_prereg": npass0,
               "_n_incomplete": incomplete,
               "per_task": res}
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("落盘:", out_path.name, out_path.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
