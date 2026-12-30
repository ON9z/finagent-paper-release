# -*- coding: utf-8 -*-
"""**财报数字面**的执行件：同一个题面函数喂两臂（老师 API / 学生 7B），⛔ 差异不来自 prompt。

## 为什么另起一件（⛔ 不是重造轮子）
`evals/run.py::build_prompt` 是**旧抽取面**的题面产出者，它按 `task['type']=='extract'` 追加一串
**有条件的**契约句（`direction` 映射、`no_evidence` 之类）。本面的输出契约与那些句子无关，
硬塞进去会让两臂的题面里出现**与本题无关的规则** ⇒ 另立一个产出者，但**只有这一个**。

## 两处必须写进契约、否则测的是「猜格式」
1. **口径**：四个都是**本报告期（1–6 月累计）**；总资产是**本报告期末**（时点）——两者不是同一列。
2. **格式**：只要数字（可带小数），⛔ 不要单位、⛔ 不要千分位逗号、⛔ 不要文字。

## 判分（预注册）
四格**全部** |Δ| ≤ 0.005 元才算这题对；另报逐格命中率与 A/B 两半。

用法：
  python -X utf8 scripts/_finface_arm_20261030.py --arm teacher --pilot 3
  python -X utf8 scripts/_finface_arm_20261030.py --arm teacher --all --workers 8
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = pathlib.Path(__file__).resolve().parents[1]
TASKS = REPO / "logs/tmp/_mc4/finface_20261030/tasks_finface_20261030.jsonl"
OUTDIR = REPO / "logs/tmp/_mc4/finface_20261030"
MODEL = "deepseek-flash"
TEMP = 0.0          # ⚠ 跑前定死，⛔ 不许看结果再调
MAX_TOKENS = 4000   # ⚠ 老师是推理模型，reasoning_tokens 计入 max_tokens（2026-10-27 实伤）
FIELDS = ("营业收入_元", "归母净利润_元", "经营现金流净额_元", "总资产_元")

SYSTEM = ("你是 FinAgent 的机械任务执行器。**只输出一个 JSON 对象**："
          "不要解释、不要客套、不要 markdown 代码围栏、不要在 JSON 前后加任何字。")


def user_prompt(task: dict) -> str:
    """⭐ **两臂共用这一个函数** —— 任何改动都会同时作用在两臂上。"""
    keys = ", ".join('"%s": <数字>' % f for f in FIELDS)
    return "\n".join([
        task["input"],
        "",
        "从上面这份半年度报告正文里读出四个数，输出：",
        '{"fields": {%s}}' % keys,
        "口径：营业收入/归母净利润/经营现金流净额 取**本报告期（1–6 月累计）**；"
        "总资产 取**本报告期末**。",
        "四项单位都是**元**，只填数字（可带小数），⛔ 不要写单位、⛔ 不要千分位逗号、⛔ 不要写文字。",
    ])


def half(i: str) -> bool:
    return hashlib.md5(i.encode()).hexdigest()[-1] in "0123456789abcdef"[::2]


def score(gold: dict, cand: dict) -> dict:
    why, ok = {}, True
    for f in FIELDS:
        g, c = gold.get(f), (cand or {}).get(f)
        if not isinstance(c, (int, float)) or isinstance(c, bool):
            why[f] = "缺/非数字"; ok = False
        elif abs(float(g) - float(c)) > 0.005:
            why[f] = "≠（金标 %.2f 实得 %.2f）" % (g, c); ok = False
        else:
            why[f] = "ok"
    return {"pass": ok, "why": why}


def load_env() -> dict:
    env = {}
    for line in (REPO / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env


def ask(key: str, prompt: str) -> dict:
    body = {"model": MODEL, "max_tokens": MAX_TOKENS, "temperature": TEMP,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": prompt}]}
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode())
    msg = (d.get("choices") or [{}])[0].get("message") or {}
    return {"content": msg.get("content") or "", "usage": d.get("usage") or {},
            "finish": (d.get("choices") or [{}])[0].get("finish_reason"), "dt": time.time() - t0}


def parse(text: str):
    t = (text or "").strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[-1] if "\n" in t else t
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    t = t.strip()
    if not t.startswith("{"):
        i, j = t.find("{"), t.rfind("}")
        if i >= 0 and j > i:
            t = t[i:j + 1]
    try:
        o = json.loads(t)
        return o if isinstance(o, dict) else None
    except Exception:
        return None


def summarize(out: pathlib.Path, tasks: list, label: str) -> int:
    """读**整个**产出文件算分 —— 两臂共用这一个量具（准则 32：⛔ 别用两处各自计算去预测相等）。"""
    rows = {}
    for l in out.read_text(encoding="utf-8").splitlines():
        if l.strip():
            try:
                r = json.loads(l)
                if "pass" in r:
                    rows[r["id"]] = r["pass"]
            except Exception:
                pass
    ids = [t["id"] for t in tasks if t["id"] in rows]
    A = [i for i in ids if half(i)]
    B = [i for i in ids if not half(i)]
    print("[得分·%s] 全 %d/%d · A %d/%d · B %d/%d"
          % (label, sum(rows[i] for i in ids), len(ids), sum(rows[i] for i in A), len(A),
             sum(rows[i] for i in B), len(B)))
    return 0


ADAPTER = REPO / "logs/tmp/_mc4/arms_d2_20261029/s20261019"
MAX_NEW = 256


def run_student(tasks: list, todo: list, out: pathlib.Path, max_new: int = MAX_NEW,
                base_only: bool = False) -> int:
    """学生臂：本地 7B + LoRA，**贪心**。⚠ 与老师**同一个** SYSTEM 与 `user_prompt`（⛔ 差异不许来自题面）。"""
    import importlib.util
    import torch
    from transformers import AutoTokenizer, BitsAndBytesConfig

    spec = importlib.util.spec_from_file_location("M", REPO / "scripts/mc4_probe_eval.py")
    M = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(M)
    if not (ADAPTER / "adapter_model.safetensors").exists():
        print("⛔ adapter 缺：%s" % ADAPTER)
        return 2
    # ⚠ `mc4_probe_eval.SNAP` 指向 **3B**（hidden 2048），而本 adapter 的 TRAIN_MANIFEST 写着
    #   `base = Qwen2.5-7B-Instruct`（hidden **3584**）⇒ 直接用它加载会 shape mismatch。
    #   ⇒ 快照路径从**训练器自己的** `SNAP_SPEC` 派生，⛔ 不自己拼字符串。
    tspec = importlib.util.spec_from_file_location("T", REPO / "scripts/mc4_qlora_train.py")
    T = importlib.util.module_from_spec(tspec)
    tspec.loader.exec_module(T)
    man = json.loads((ADAPTER / "TRAIN_MANIFEST.json").read_text(encoding="utf-8"))
    if man.get("base") != T.SNAP_SPEC["7b"][0] or man.get("base_snapshot") != T.SNAP_SPEC["7b"][1]:
        print("⛔ adapter 的底座 %r@%s 与训练器的 7b 规格 %r 不一致 ⇒ 停"
              % (man.get("base"), man.get("base_snapshot"), T.SNAP_SPEC["7b"]))
        return 2
    root = pathlib.Path("D:/hf-cache/hub") / ("models--Qwen--" + T.SNAP_SPEC["7b"][0]) / "snapshots"
    hit = [c for c in root.glob("*") if c.name.startswith(T.SNAP_SPEC["7b"][1])]
    if len(hit) != 1:
        print("⛔ 7B 快照目录命中 %d 个（要 1）：%s" % (len(hit), root))
        return 2
    M.SNAP = str(hit[0])
    print("[底座] %s（与 TRAIN_MANIFEST 逐字一致）" % M.SNAP)
    # ⚠ `base_only` = **负控**：同一底座、⛔ 不挂 adapter。
    #   没有这一臂，「95%」就分不清是 adapter 学来的还是基座本来就有。
    model = (M._load("M_nf4", torch, BitsAndBytesConfig) if base_only
             else M.build_arm("R_nf4", str(ADAPTER), torch, BitsAndBytesConfig))
    tok = AutoTokenizer.from_pretrained(M.SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    print("[学生] adapter=%s · max_new=%d · 待跑 %d" % (ADAPTER.name, max_new, len(todo)), flush=True)

    t0 = time.time()
    stats = {"ok": 0, "bad": 0, "trunc": 0, "in_tok": 0}
    with out.open("a", encoding="utf-8") as fh:
        for i, t in enumerate(todo, 1):
            msgs = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": user_prompt(t)}]
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            ids = tok(text, add_special_tokens=False, return_tensors="pt").input_ids.to(model.device)
            with torch.no_grad():   # ⚠ 2026-10-30：SDPBackend.EFFICIENT_ATTENTION 在本机
                                    #   报 "No available kernel"（10-27 还能跑）⇒ 用默认后端
                g = model.generate(input_ids=ids, do_sample=False, max_new_tokens=max_new,
                                   pad_token_id=tok.pad_token_id)
            n_new = int(g.shape[1] - ids.shape[1])
            raw = tok.decode(g[0][ids.shape[1]:], skip_special_tokens=True)
            cand = parse(raw)
            rec = score(t["criteria"]["fields"], (cand or {}).get("fields") or {})
            trunc = n_new >= max_new
            stats["ok" if rec["pass"] else "bad"] += 1
            stats["trunc"] += int(trunc)
            stats["in_tok"] += int(ids.shape[1])
            fh.write(json.dumps({"id": t["id"], "pass": rec["pass"], "why": rec["why"],
                                 "raw": raw[:1500], "n_new": n_new, "trunc": trunc,
                                 "in_tok": int(ids.shape[1]), "max_new": max_new},
                                ensure_ascii=False) + "\n")
            fh.flush()
            if i % 10 == 0:
                print("  %d/%d · ok %d · %.0fs" % (i, len(todo), stats["ok"], time.time() - t0), flush=True)
    n = len(todo)
    print("\n[学生结果] 对 %d · 错 %d · 截断 %d · 输入 %d tok · %.0fs · %.2f s/题"
          % (stats["ok"], stats["bad"], stats["trunc"], stats["in_tok"],
             time.time() - t0, (time.time() - t0) / max(1, n)))
    return summarize(out, tasks, "student")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="teacher", choices=("teacher", "student"))
    ap.add_argument("--pilot", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--base-only", action="store_true",
                    help="负控：同底座但⛔不挂 adapter")
    ap.add_argument("--tasks", default=str(TASKS),
                    help="题库；默认 = 2000 字切片那道面（⛔ 别静默改默认）")
    ap.add_argument("--adapter", default=None,
                    help="⭐ 覆盖 adapter 目录（默认 = 上面硬编码的那条 ⇒ ⛔ 旧臂的可复现性不变）。"
                         "⚠ 覆盖时产物名会带上 adapter 目录名，⛔ 不与默认臂的文件混")
    a = ap.parse_args()
    if a.adapter:
        global ADAPTER
        ADAPTER = pathlib.Path(a.adapter)

    tp = pathlib.Path(a.tasks)
    tasks = [json.loads(l) for l in tp.read_text(encoding="utf-8").splitlines() if l.strip()]
    tag = "" if tp.resolve() == TASKS.resolve() else "_" + tp.stem.replace("tasks_finface_", "")
    if a.pilot:
        tasks = tasks[:a.pilot]
    elif not a.all:
        print("用法：--pilot N 或 --all"); return 2

    arm_tag = a.arm + ("_base" if getattr(a, "base_only", False) else "")
    if a.adapter:                     # ⚠ 只有显式覆盖时才加后缀 ⇒ 旧臂文件名逐字不变
        # ⚠ 取**末两级**目录名：所有臂都叫 `s<seed>` ⇒ 只用 parent.name 会让 v5/v6 **同名相撞**
        parts = ADAPTER.parts
        arm_tag += "_" + "_".join(parts[-2:])
    out = OUTDIR / ("%s_%s%s.jsonl" % (arm_tag, "pilot" if a.pilot else "all", tag))
    done = set()
    if out.exists():
        for l in out.read_text(encoding="utf-8").splitlines():
            if l.strip():
                try:
                    done.add(json.loads(l)["id"])
                except Exception:
                    pass
    todo = [t for t in tasks if t["id"] not in done]
    print("[时间] %s" % time.strftime("%Y-%m-%d %H:%M:%S"))
    print("[域] %d 题 · 已完成 %d · 本次要跑 %d" % (len(tasks), len(done & {t['id'] for t in tasks}), len(todo)))

    if a.arm == "student":                       # ⚠ 学生吃本地 GPU，⛔ 不需要也不许读 API key
        return run_student(tasks, todo, out, base_only=a.base_only)

    env = load_env()
    key = env.get("DEEPSEEK_API_KEY") or ""
    print("[key] len=%d（⛔ 不打印值）" % len(key))
    if not key:
        print("⛔ 没有 key ⇒ 停"); return 2

    lock = threading.Lock()
    stats = {"ok": 0, "bad": 0, "err": 0, "in_tok": 0, "out_tok": 0, "dt": 0.0}

    def work(t):
        try:
            r = ask(key, user_prompt(t))
        except Exception as e:                       # ⚠ 网络问题 ⛔ 不算模型判错
            with lock:
                stats["err"] += 1
            return {"id": t["id"], "error": str(e)[:200]}
        cand = parse(r["content"])
        sc = score(t["criteria"]["fields"], (cand or {}).get("fields") or {})
        with lock:
            stats["ok" if sc["pass"] else "bad"] += 1
            stats["in_tok"] += r["usage"].get("prompt_tokens") or 0
            stats["out_tok"] += r["usage"].get("completion_tokens") or 0
            stats["dt"] += r["dt"]
        return {"id": t["id"], "raw": r["content"][:4000], "parsed": cand,
                "pass": sc["pass"], "why": sc["why"], "finish": r["finish"],
                "usage": r["usage"], "dt": round(r["dt"], 2)}

    t0 = time.time()
    with out.open("a", encoding="utf-8") as fh, ThreadPoolExecutor(max_workers=a.workers) as ex:
        for i, res in enumerate(ex.map(work, todo), 1):
            fh.write(json.dumps(res, ensure_ascii=False) + "\n")
            fh.flush()
            if i % 20 == 0:
                print("  %d/%d · ok %d bad %d err %d · %.0fs"
                      % (i, len(todo), stats["ok"], stats["bad"], stats["err"], time.time() - t0))

    print("\n[结果] ok %d · 错 %d · 网络/解析异常 %d（⚠ 异常⛔不算错）" % (stats["ok"], stats["bad"], stats["err"]))
    print("[成本] 输入 %d tok · 输出 %d tok · 均 %.1f s/题"
          % (stats["in_tok"], stats["out_tok"], stats["dt"] / max(1, len(todo))))
    return summarize(out, tasks, "teacher")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
