# -*- coding: utf-8 -*-
"""(乙) 过程轨迹语料生成器 —— 把基线训练语料 y_hard 增补【顶层 reason 字段】。

⭐ 机制（本轮已实测 · 契约安全）：`evals/run.py` 的 scorer 只读各自必填键，**顶层多余键被忽略**
   ⇒ `{"reason": <短理由>, "tool":..., "args":...}` 四类冻结 scorer 全过、SYSTEM 逐字合规。
   证据 `docs/audit-20261013/mc4-yi-trace-contract-feasibility-20261013.md`。
⭐ 零改训练器：`mc4_qlora_train.py:encode()` 只做 `json.dumps(row["answer"])`
   ⇒ (乙) = 同一 `tasks/train_prompts`，`y_hard` 值多一个顶层 `reason` 字段，训练器一字不改。

⚠ 轨迹内容 **⛔ 不得含花括号**（解析器取首花括号）· **短**（eval `MAX_NEW=256` 会截断）。
⛔ 不打印凭据（只打长度）；⛔ 不写生产库；⛔ 不碰冻结件；--dry-run 时⛔ 不调老师。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = ROOT / "logs" / "tmp" / "_mc4" / "distill_v2_corpus_mix71"
OUT = ROOT / "logs" / "tmp" / "_mc4" / "distill_v2_corpus_yi"

TRACE = "_trace"   # ⚠ 轨迹字段名 ⛔ 不得与任何 y_hard 的【作答字段】同名
                   # （census 871 条：作答字段含 reason×1 ⇒ 原用 "reason" 会【覆盖】v2p_0029 的 gold）

SYS = ("你在为一份机械任务语料补写【一句话决策理由】(≤14 个汉字)。"
       "理由要说明「为什么这样作答」。⛔ 不得出现花括号、不得出现 JSON、不得换行。"
       "只输出一个 JSON 对象：键=任务 id，值=理由字符串。")

# dry-run 模板（确定性、⛔ 无花括号、短）—— 仅用于证明管线，⛔ 不是真轨迹
def _tmpl(t: dict) -> str:
    ty, c = t["type"], t.get("criteria", {})
    if ty == "tool_call":
        if c.get("no_tool"):
            return "本请求无需工具，故不调用"
        return f"按请求意图应调 {c.get('tool') or (c.get('tools') or ['?'])[0]}"
    if ty == "classify":
        return f"线索指向标签 {c.get('expect')}"
    if ty == "extract":
        return "从文本抽出所要求的字段"
    return "按契约键名直取对应值"


def _key() -> str:
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$",
                  (ROOT / ".env").read_text(encoding="utf-8", errors="replace"), re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("DEEPSEEK_API_KEY len =", len(k))          # ⛔ 只打长度
    return k


def ask(key: str, user: str, model: str = "deepseek-v4-flash", timeout: int = 600) -> str:
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": model, "temperature": 0.3, "max_tokens": 4000,
                         "messages": [{"role": "system", "content": SYS},
                                      {"role": "user", "content": user}]}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8"))
    return d["choices"][0]["message"].get("content") or ""


def _clean(s: str) -> str:
    """⛔ 无花括号·单行·截断到 ≤20 字（契约安全 + 预算安全）。"""
    s = re.sub(r"[{}]", "", str(s or "")).replace("\n", " ").strip()
    return s[:20]


def _parse_map(text: str) -> dict:
    t = (text or "").strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[-1]
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        return {}
    try:
        v = json.loads(t[i:j + 1])
        return v if isinstance(v, dict) else {}
    except Exception:
        return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(BASE))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--dry-run", action="store_true", help="⛔ 不调老师，用模板理由证明管线")
    ap.add_argument("--batch", type=int, default=25, help="每次老师调用的题数")
    a = ap.parse_args()

    bdir, odir = pathlib.Path(a.base), pathlib.Path(a.out)
    tasks = [json.loads(l) for l in (bdir / "tasks.jsonl").read_text(encoding="utf-8").splitlines()]
    ymap = {y["id"]: y["y_hard"] for y in
            (json.loads(l) for l in (bdir / "y_hard.jsonl").read_text(encoding="utf-8").splitlines())}
    print(f"tasks={len(tasks)} y={len(ymap)} dry_run={a.dry_run}")

    reasons: dict[str, str] = {}
    if a.dry_run:
        for t in tasks:
            reasons[t["id"]] = _clean(_tmpl(t))
    else:
        key = _key()
        if not key:
            print("no key"); return 1
        by_type: dict[str, list[dict]] = {}
        for t in tasks:
            by_type.setdefault(t["type"], []).append(t)
        for typ, arr in by_type.items():
            for i in range(0, len(arr), a.batch):
                chunk = arr[i:i + a.batch]
                lines = [f'{t["id"]} | 输入: {t["input"]} | 正确作答: '
                         f'{json.dumps(ymap[t["id"]], ensure_ascii=False)}' for t in chunk]
                got = _parse_map(ask(key, "\n".join(lines)))
                for t in chunk:                       # ⚠ 缺的**不静默丢** ⇒ 标 `?` 并计数
                    reasons[t["id"]] = _clean(got.get(t["id"], ""))
                print(f"  {typ} {i + len(chunk)}/{len(arr)} ok={sum(1 for t in chunk if got.get(t['id']))}")

    miss = [i for i in reasons if not reasons[i]]
    for i in miss:                                   # ⚠ 兜底（⛔ 不留空 ⇒ 训练器 json.dumps 空串会害死人）
        reasons[i] = _clean(_tmpl(next(t for t in tasks if t["id"] == i)))

    odir.mkdir(parents=True, exist_ok=True)
    (odir / "tasks.jsonl").write_text((bdir / "tasks.jsonl").read_text(encoding="utf-8"),
                                      encoding="utf-8", newline="\n")
    (odir / "train_prompts.jsonl").write_text((bdir / "train_prompts.jsonl").read_text(encoding="utf-8"),
                                              encoding="utf-8", newline="\n")
    with open(odir / "y_hard.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for t in tasks:
            y = dict(ymap[t["id"]])                    # ⚠ 从 gold 起（⛔ 不覆盖任何作答字段）
            assert TRACE not in y, (t["id"], "trace key collides with a gold answer field")
            y[TRACE] = reasons[t["id"]]                # ⭐ 轨迹置**顶层**（与作答字段同名会害死人）
            f.write(json.dumps({"id": t["id"], "y_hard": y}, ensure_ascii=False) + "\n")

    # 自证：reason 无花括号 + 四类 scorer 形状（离线，不载模型）
    sys.path.insert(0, str(ROOT / "evals"))
    from run import parse_json_reply, SCORERS        # noqa: E402  ⛔ 只读
    bad = [t["id"] for t in tasks if "{" in reasons[t["id"]] or "}" in reasons[t["id"]]]
    n_parse = 0
    for t in tasks[:400]:
        y = dict(ymap[t["id"]]); y[TRACE] = reasons[t["id"]]
        if parse_json_reply(json.dumps(y, ensure_ascii=False)) is not None:
            n_parse += 1
    print(f"out={odir}\n  reason 含花括号的条数 = {len(bad)}（必须 0）")
    print(f"  抽样 400 条 json.dumps→parse_json_reply 成功 = {n_parse}/400")
    print(f"  缺老师理由被兜底 = {len(miss)}")
    return 0 if not bad else 2


if __name__ == "__main__":
    raise SystemExit(main())
