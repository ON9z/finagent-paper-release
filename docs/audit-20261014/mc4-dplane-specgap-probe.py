# -*- coding: utf-8 -*-
"""D 面【题面 spec 缺失】单因子探针（②「超越老师」的成因隔离）—— 需 DEEPSEEK_API_KEY。

目的：验证 D 面 17 条老师失败**不是**能力缺口，而是【题面契约少了两件具体物】：
  ① 12 条 `sk2_tc_iwencai_*`：prompt 未给 `channel` 的**英文枚举**（老师写中文「研报」而 gold 期望 `report`）。
  ② 5 条 `sk2_tc_no_tool`：prompt 未给**「可以不调工具」的出口**（`evals/run.py:245` 自认「那是我的题错」，
     该出口由 `task["no_tool_contract"]` 控制，而 mc4 题**无一带此键**）。

判据形状：**只改一处**（--enum 加一行图例 / --notool 加那句出口），其余逐字不变（同
          SYSTEM / build_prompt / SCORERS / model / temperature / max_tokens）。
期望：--enum ⇒ 12/12（基线 0/12）；--notool ⇒ 5/5（基线 r1 2/5）。

⚠ 需网络 + `.env:DEEPSEEK_API_KEY`（⛔ 只打印长度，⛔ 不落盘 key）。
⛔ 不写生产；结果只写 logs/tmp/**（gitignored）。
用法：
  python -X utf8 docs/audit-20261014/mc4-dplane-specgap-probe.py --enum
  python -X utf8 docs/audit-20261014/mc4-dplane-specgap-probe.py --notool
"""
import argparse
import concurrent.futures as cf
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, "scripts")
sys.path.insert(0, "evals")
from run import SYSTEM, build_prompt, parse_json_reply, SCORERS  # noqa: E402

D = Path("logs/tmp/_mc4")
EVAL = D / "confirm_v7_eval_dir/tasks.jsonl"
CORPUS = D / "distill_v2_corpus_mix71/tasks.jsonl"
DEF = {"sk2_tc_iwencai_report", "sk2_tc_iwencai_announcement",
       "sk2_tc_iwencai_investor", "sk2_tc_iwencai_news", "sk2_tc_no_tool"}
# 12 条 iwencai 加这一行；5 条 no_tool 加这一句（逐字取自 evals/run.py:251 的 no_tool_contract 分支）
ENUM_LEGEND = ('\n⚠ 参数 `channel` 的取值必须是下列【英文枚举】之一（⛔ 不写中文）：'
               'report / news / investor / announcement（分别对应 研报 / 新闻 / 投资者关系 / 公告）。')
NOTOOL_CLAUSE = ('若这条请求**不需要调用任何工具**，直接输出 {"tool": null}'
                 '（不要编造工具名，也不要省略这个键）。')


def _core(t):
    return tuple(sorted(str(v) for v in t.get("slots", {}).values()))


def _load():
    tasks = [json.loads(l) for l in EVAL.read_text(encoding="utf-8").splitlines() if l.strip()]
    corpus = [json.loads(l) for l in CORPUS.read_text(encoding="utf-8").splitlines() if l.strip()]
    coset = set(_core(x) for x in corpus)
    dp = [x for x in tasks if x.get("skeleton_id") in DEF and _core(x) not in coset]
    return dp


def _key():
    env = {}
    for line in Path(".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    k = env.get("DEEPSEEK_API_KEY", "")
    if not k:
        sys.exit("no DEEPSEEK_API_KEY")
    return k


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--enum", action="store_true")
    ap.add_argument("--notool", action="store_true")
    a = ap.parse_args()
    if not (a.enum or a.notool):
        sys.exit("specify --enum or --notool")
    KEY = _key()
    dp = _load()
    if a.enum:
        # 含 channel 参数的那些（= 12 条 iwencai）
        tgt = [x for x in dp if "channel" in json.dumps(x["criteria"].get("args", {}))]
        suffix, name = ENUM_LEGEND, "enum"
    else:
        tgt = [x for x in dp if (x.get("criteria") or {}).get("no_tool")]
        suffix, name = "\n" + NOTOOL_CLAUSE, "notool"
    print(f"D 面 {len(dp)} 条；本次探针 {len(tgt)} 条；key_len={len(KEY)}")

    def ask(t):
        body = {"model": "deepseek-flash", "max_tokens": 400, "temperature": 0.0,
                "messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": build_prompt(t) + suffix}]}
        req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json",
                                              "Authorization": "Bearer " + KEY})
        err = ""
        for _ in range(3):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    return json.loads(r.read().decode())["choices"][0]["message"]["content"]
            except Exception as e:
                time.sleep(2)
                err = str(e)
        return "__ERR__" + err

    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        raws = list(ex.map(ask, tgt))
    out, nok = [], 0
    for t, raw in zip(tgt, raws):
        resp = parse_json_reply(raw) if not raw.startswith("__ERR__") else None
        if resp is None:
            ok, why = False, ("ERR:" + raw[:30] if raw.startswith("__ERR__") else "非JSON:" + raw[:40])
        else:
            ok, why = SCORERS[t["type"]](resp, t["criteria"])
        nok += int(ok) if not isinstance(ok, bool) else int(ok)
        out.append({"id": t["id"], "ok": int(bool(ok)), "why": why})
        print(f"  {t['id']:14s} ok={int(bool(ok))}  {why[:56]}")
    print(f"\n[{name}] 加该修复后：{nok}/{len(out)} 通过。")
    (D / f"_teacher_dplane_{name}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
