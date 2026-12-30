# -*- coding: utf-8 -*-
"""⭐ **理由通道蒸馏**（`/goal` 第②条）—— 把教师的「推理过程 + 答案」落成可训练语料。

═══ 它补的是哪一个空洞 ═══
`docs/mc4-exam-v6-design-20261019.md` §10.4 把三条蒸馏通道逐条判死：
  ① 最终答案 —— 规则④只留「等于 gold」的 ⇒ **新增信息 = 0**；
  ② 理由文本 —— **盘上没有**（`exam_v5_teacher.py:70` 的 `why` 是 SCORERS 的消息，⛔ 不是模型推理）；
  ③ logprobs —— `:42-44` 请求体**不请求** ⇒ 结构上拿不到。
本件开的是 **②**：**新写一个教师调用**（⛔ 不改 `evals/run.py` 的 `SYSTEM` / `build_prompt`，
   只 import 它们；⛔ 不改任何冻结件），把输出契约换成 `{"reasoning", "answer"}`。

═══ 这条映射声明什么（与 A5 §2.5.1f 的四列同构）═══
- **⛔ 禁止什么**：禁止把「答案正确的教师输出」直接当监督 —— 那只是 gold 的复制品（通道①）；
  也禁止把**答案错误**的行写进语料。**可测形态**：`n_kept == 0` 或 `n_wrong_leaked > 0` ⇒ 变红。
- **⭐ 强制作出什么可测差别**：输出必须带 `reasoning`，且**每行都记录 `answer_ok`**；
  脚本最后必须打印 `n_calls / n_answer_ok / n_kept / 被过滤掉的错答案数` 与 `reasoning` 长度中位数。
  ⇒ 「蒸馏到底产出了多少条可用监督」是一个**数**，不是一句「做了」。
- **谁生产输入**：`arms_L0/tasks.jsonl` + `train_prompts.jsonl` + `y_hard.jsonl`（三件按 id 对齐）。
- **谁在判**：本脚本（`--selftest` 用**假教师**喂已知坏样本，必须变红）。

用法：
  python -X utf8 evals/_mc4_rationale_distill.py --selftest
  python -X utf8 evals/_mc4_rationale_distill.py --limit 80 --workers 8
⚠ `--selftest` **不联网、不读 key**。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import statistics
import sys
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from run import SYSTEM, parse_json_reply, SCORERS   # noqa: E402  ⛔ 只 import，不改
from _quiet_hours import gate                        # noqa: E402

MODEL = "deepseek-flash"
MAXTOK = 8192
MIN_REASON_CHARS = 80          # ⚠ 低于这个长度的「推理」是复读答案，⛔ 不收

SUFFIX = (
    "\n\n【本次要求（只影响这一次输出，不改变上面的契约内容）】\n"
    "在给出答案之前，先用 3–6 句话写出你的推理过程：\n"
    "  · 你依据题面里的哪几个线索；\n"
    "  · 你排除了哪些候选（工具名 / 取值 / 标签），为什么排除；\n"
    "  · 如果有同义说法（例：口语简称 vs 正式分类名），你选了哪一个、依据是什么。\n"
    "⛔ 推理必须写在答案之前。⛔ 不要复述题面。\n"
    "⚠ `answer` 里必须**逐字保留**上面契约要求的那个对象的结构 —— 套了一层外层 JSON，"
    "⛔ **不能因此省掉内层字段**（例如契约要求 `{\"fields\": {...}}` 时，`answer` 里就必须还是 `{\"fields\": {...}}`）。\n"
    "只输出一个 JSON 对象：{\"reasoning\": \"<推理过程>\", \"answer\": <上面契约要求的那个对象>}"
)


def _key() -> str:
    """从 .env 读 key。⛔ 只返回，不打印、不进任何日志。"""
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env.get("DEEPSEEK_API_KEY", "")


def ask(key: str, prompt: str, timeout: int = 600) -> dict:
    body = {"model": MODEL, "max_tokens": MAXTOK, "temperature": 0.0,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": prompt + SUFFIX}]}
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


# ───────────────────────────────────────────────────────── 一行 = 一次调用 + 一次判定
def one(row: dict, key: str, asker=ask, retries: int = 1) -> dict:
    """`row` 需带 `id/type/criteria/prompt`。返回一条记录（含 answer_ok / keep 两个布尔）。"""
    raw, err = "", ""
    for _ in range(retries + 1):
        try:
            j = asker(key, row["prompt"])
            raw = j["choices"][0]["message"].get("content") or ""
            if raw:
                break
        except Exception as e:                        # noqa: BLE001
            err = type(e).__name__ + ":" + str(e)[:80]
    resp = parse_json_reply(raw) if raw else None
    reasoning = ""
    answer = None
    if isinstance(resp, dict) and "answer" in resp:
        reasoning = str(resp.get("reasoning") or "")
        answer = resp.get("answer")
    elif resp is not None:
        # 教师没按新契约回，只回了答案 ⇒ 记下来（⛔ 不假装有理由）
        answer = resp
    if answer is None:
        ok, why = False, "无答案" + ("（" + err + "）" if err else "")
    else:
        try:
            ok, why = SCORERS[row["type"]](answer, row["criteria"])
        except Exception as e:                        # noqa: BLE001
            ok, why = False, "打分器异常:" + type(e).__name__
    keep = bool(ok) and len(reasoning) >= MIN_REASON_CHARS
    return {"id": row["id"], "type": row["type"], "skeleton_id": row.get("skeleton_id"),
            "prompt": row["prompt"], "reasoning": reasoning, "answer": answer,
            "answer_ok": bool(ok), "why": why, "keep": keep,
            "n_reason_chars": len(reasoning), "raw_len": len(raw), "err": err}


# ───────────────────────────────────────────────────────── 自证（准则 10）
def selftest() -> int:
    """假教师喂三样：① 答案对 + 理由够长（必须 keep）② 答案错 + 理由够长（必须 drop）
    ③ 答案对 + 理由太短（必须 drop）。⚠ 只喂一种不算自证。"""
    task = {"id": "t1", "type": "tool_call", "criteria": {"tool": "get_industry_stocks", "args": {"industry": "食品饮料"}},
            "skeleton_id": "synthetic", "prompt": "白酒行业有哪些股票？"}

    def fake(payload):
        return lambda key, prompt: {"choices": [{"message": {"content": json.dumps(payload, ensure_ascii=False)}}]}

    good_reason = "题面问白酒行业的成分股。候选工具里有 query_iwencai_stocks 与 get_industry_stocks，" \
                  "前者走自然语言检索、后者按申万一级行业名精确取。白酒属于食品饮料这一申万一级行业，" \
                  "故应把口语简称映射到正式分类名再调用后者。" * 2
    cases = [
        ("①答案对+理由长", {"reasoning": good_reason,
                            "answer": {"tool": "get_industry_stocks", "args": {"industry": "食品饮料"}}}, True),
        ("②答案错+理由长", {"reasoning": good_reason,
                            "answer": {"tool": "query_iwencai_stocks", "args": {"query": "白酒"}}}, False),
        ("③答案对+理由短", {"reasoning": "选 get_industry_stocks。",
                            "answer": {"tool": "get_industry_stocks", "args": {"industry": "食品饮料"}}}, False),
    ]
    fails = 0
    for name, payload, want in cases:
        r = one(task, "", asker=fake(payload))
        got = r["keep"]
        print("  %s ⇒ keep=%s（answer_ok=%s, %d 字）期望 keep=%s ⇒ %s"
              % (name, got, r["answer_ok"], r["n_reason_chars"], want, "PASS" if got == want else "FAIL"))
        if got != want:
            fails += 1
    # ④ 教师没按契约回（只回答案）⇒ 必须 drop（⛔ 不许把「没有理由」读成「理由为空但可用」）
    r = one(task, "", asker=fake({"tool": "get_industry_stocks", "args": {"industry": "食品饮料"}}))
    print("  ④只回答案、无机理由 ⇒ keep=%s 期望 False ⇒ %s" % (r["keep"], "PASS" if not r["keep"] else "FAIL"))
    if r["keep"]:
        fails += 1
    print("SELFTEST:", "PASS" if fails == 0 else "FAIL")
    return 0 if fails == 0 else 2


# ───────────────────────────────────────────────────────── 主流程
def stratified(rows: list, limit: int) -> list:
    """按 `type` 等比例取，⛔ 不取前 N 条（否则 tool_call 独占）。"""
    if limit <= 0 or limit >= len(rows):
        return rows
    by = {}
    for r in rows:
        by.setdefault(r["type"], []).append(r)
    n_t = len(by)
    out = []
    for t, rs in by.items():
        k = max(1, round(limit * len(rs) / len(rows)))
        out.extend(rs[:k])
    return out[:limit] if len(out) > limit else out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dir", default="logs/tmp/_mc4/arms_L0")
    ap.add_argument("--limit", type=int, default=80)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default="logs/tmp/_mc4/rationale_distill_v1.jsonl")
    ap.add_argument("--allow-peak", action="store_true",
                    help="确需在峰时跑时放行（2026-10-23 加，见 evals/_quiet_hours.py）")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    d = ROOT / a.dir
    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in (d / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    prompts = {json.loads(l)["id"]: json.loads(l)["prompt"]
               for l in (d / "train_prompts.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    ys = {json.loads(l)["id"]: json.loads(l)["y_hard"]
          for l in (d / "y_hard.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    missing = [i for i in tasks if i not in prompts or i not in ys]
    if missing:
        raise SystemExit("⛔ 三件没对齐：%d 条缺（%s）" % (len(missing), missing[:5]))

    rows = []
    for i, t in tasks.items():
        rows.append({"id": i, "type": t["type"], "criteria": t["criteria"],
                     "skeleton_id": t.get("skeleton_id"), "prompt": prompts[i]})
    rows = stratified(rows, a.limit)
    rc = gate(a.allow_peak, len(rows), who="_mc4_rationale_distill(%s)" % a.dir)
    if rc is not None:
        return rc
    print("语料 %d 条 · 取样 %d 条（按 type 分层）· workers=%d" % (len(tasks), len(rows), a.workers))
    print("类型分布:", dict(Counter(r["type"] for r in rows)))

    key = _key()
    if not key:
        print("⛔ .env 里没有 DEEPSEEK_API_KEY")
        return 2

    out = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for r in ex.map(lambda x: one(x, key), rows):
            out.append(r)

    kept = [r for r in out if r["keep"]]
    n_ok = sum(1 for r in out if r["answer_ok"])
    lens = [r["n_reason_chars"] for r in kept]
    print()
    print("n_calls        = %d" % len(out))
    print("n_answer_ok    = %d（%.1f%%）" % (n_ok, 100.0 * n_ok / max(1, len(out))))
    print("n_kept         = %d（%.1f%% of calls）" % (len(kept), 100.0 * len(kept) / max(1, len(out))))
    print("被过滤：错答案 %d 条 · 理由太短 %d 条 · 无答案 %d 条"
          % (sum(1 for r in out if not r["answer_ok"]),
             sum(1 for r in out if r["answer_ok"] and r["n_reason_chars"] < MIN_REASON_CHARS),
             sum(1 for r in out if r["answer"] is None)))
    if lens:
        print("reasoning 字数：中位 %d · 最小 %d · 最大 %d"
              % (statistics.median(lens), min(lens), max(lens)))
    print("逐类型 kept/calls:", {t: "%d/%d" % (sum(1 for r in kept if r["type"] == t),
                                                sum(1 for r in out if r["type"] == t))
                                 for t in sorted({r["type"] for r in out})})

    p = ROOT / a.out
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("落盘", p, "（%d 行，⚠ 含未通过的，`keep` 字段才是过滤器）" % len(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
