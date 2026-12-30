# -*- coding: utf-8 -*-
"""v5 教师跑（deepseek-flash）：同一份 prompt、同一预算（8192）、3 票取多数。

为什么单独一个脚本（⛔ 不改 `evals/run.py`）：`run.py:MAX_TOKENS = 3000` 是 v4 的冻结值，
而 v5 的预算是**实测**出来的 8192（见 `docs/mc4-exam-v5-design-20261019.md` §1）。

用法：
  python -X utf8 evals/exam_v5_teacher.py --limit 84            # 试点（每族每场 2 题）
  python -X utf8 evals/exam_v5_teacher.py                       # 全量 504 × 3
⛔ 不打印 key。输出默认 `<dir>/deepseek-flash_teacher.json`。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from run import SYSTEM, build_prompt, parse_json_reply, SCORERS   # noqa: E402
from _quiet_hours import gate, peak_now                            # noqa: E402

MAXTOK = 8192
MODEL = "deepseek-flash"


def _key() -> str:
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env.get("DEEPSEEK_API_KEY", "")


def ask(key: str, prompt: str, timeout: int = 600) -> dict:
    body = {"model": MODEL, "max_tokens": MAXTOK, "temperature": 0.0,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": prompt}]}
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def strict_of(task: dict, resp) -> object:
    """**strict 口径**：工具名对 **且** `args.industry` 逐字等于**尺自己声明的** `slots.sw`。

    ⚠ 口径不是我挑的 —— `hard_ruler_v3/META.json` 逐字写着
      `caliber`: 主判 = strict（命中的 industry == slots.sw）；
      `gold_contract`: gold = get_industry_stocks(industry=申万一级名)；args_any 同时收口语名。
    而 `SCORERS['tool_call']` 只实现**后者**（lenient）⇒ `ok` 一直是敏感性读数（2026-10-23 实测：
    240 题上 lenient 56.7% / strict 27.9%，差 60 票，**全是模型把口语名原样回显**）。

    → 有 `slots.sw` 才判得了；⛔ 没有就返回 None（让它显式缺席，⛔ 不许静默等于 lenient）。
    """
    sw = (task.get("slots") or {}).get("sw")
    gold_tool = task.get("gold_tool")
    if not sw or not gold_tool:
        return None
    if not isinstance(resp, dict):
        return False
    args = resp.get("args")
    got = args.get("industry") if isinstance(args, dict) else None
    return bool(resp.get("tool") == gold_tool and got == sw)


def one(task: dict, key: str, repeat: int) -> dict:
    prompt = build_prompt(task)
    oks, soks, raws, fins, whys = [], [], [], [], []
    for _ in range(repeat):
        try:
            j = ask(key, prompt)
        except Exception as e:                       # noqa: BLE001
            # ⚠ 这里⛔ 不能硬写 False：尺没声明 slots.sw 时 strict 是**判不了**，
            #   硬写 False 会把「判不了」伪装成「判失败」（准则：判不了 ≠ 红）。
            oks.append(False); soks.append(strict_of(task, None)); raws.append(""); fins.append("ERR")
            whys.append("调用失败:" + str(e)[:80])
            continue
        ch = j["choices"][0]
        raw = ch["message"].get("content") or ""
        resp = parse_json_reply(raw)
        if resp is None:
            ok, why = False, "非JSON:" + raw[:60]
        else:
            ok, why = SCORERS[task["type"]](resp, task["criteria"])
        s = strict_of(task, resp)
        oks.append(bool(ok)); soks.append(s); raws.append(raw)
        fins.append(ch.get("finish_reason") or "")
        whys.append(why)
    maj = sum(oks) * 2 > repeat                      # 严格多数
    # 取票数最多的那条 raw 作为代表（便于人读）
    rep = Counter(raws).most_common(1)[0][0] if raws else ""
    rec = {"id": task["id"], "type": task["type"], "pair": task["pair"],
           "sub_axis": task["sub_axis"], "difficulty": task.get("difficulty"),
           "complexity": task.get("complexity"),
           "ok": bool(maj), "ok_votes": oks, "finish_votes": fins,
           "why": next((w for w, o in zip(whys, oks) if o == maj), whys[0] if whys else ""),
           "raw": rep,
           # ⚠ 2026-10-23 纯追加：**逐票原文**。动机：弃权尺要求 `R ≥ 3×噪声地板`，
           #   而噪声地板必须**量在被判的那个量上**（弃权决定），⛔ 不能拿「答对翻转率」当代理
           #   （准则 16：代理在两个方向都可能骗人）。只存多数票那条 `raw` 的话，
           #   弃权决定的逐票翻转率**结构上算不出来**。
           "raw_votes": raws}
    # ⚠ 2026-10-23 纯追加：strict 口径逐票。**只在尺自己声明了 slots.sw 时**出现。
    if all(s is not None for s in soks):
        rec["ok_strict_votes"] = soks
        rec["ok_strict"] = bool(sum(1 for s in soks if s) * 2 > repeat)
    return rec


def _sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def contract_meta(cdir: pathlib.Path, rows: list, recs: list, model: str,
                  repeat: int, max_tokens: int, control_script: str = "") -> dict:
    """**测量契约**的 11 个必填字段（`docs/audit-20261023/ml-program-root-cause-20261023.md` §3）。

    ⚠ 设计原则：能**量**的一律量，量不到的**显式写 MISSING**（⛔ 不留空、⛔ 不写死 True）。
      · `ruler_sha256` / `harness_sha256` —— 从**盘上的字节**算（准则：旁挂哈希必须哈希盘上的字节）
      · `noise_floor` —— 从**这次的票**算（不是抄预算值）
      · `positive_control` / `negative_control` —— 只有**真的跑过**控制脚本才写 MEASURED；
        没跑 ⇒ `{"status": "MISSING"}`，让扫描器把它标出来
    """
    # 尺子指纹：优先用冻结时写的 .sha256（那是**冻结那一刻**的值），否则现算
    sha_file = cdir / "tasks.jsonl.sha256"
    tasks_path = cdir / "tasks.jsonl"
    ruler_sha = (sha_file.read_text(encoding="utf-8").strip().split()[0] if sha_file.exists()
                 else (_sha(tasks_path) if tasks_path.exists() else "MISSING"))

    # 噪声地板：逐题票型是否一致。⚠ 它量的是「同 prompt 重采会不会翻」，不是「模型准不准」
    flips = sum(1 for r in recs if len(set(r.get("ok_votes") or [])) > 1)
    noise = round(flips / len(recs), 4) if recs else None

    ctl = {"status": "MISSING", "how": "加 --control-script <脚本> --selftest 走查"}
    if control_script:
        try:
            cp = subprocess.run([sys.executable, "-X", "utf8", control_script, "--selftest"],
                                capture_output=True, text=True, timeout=600, encoding="utf-8",
                                errors="replace")
            ctl = {"status": "MEASURED", "script": control_script, "rc": cp.returncode,
                   "sha256": _sha(pathlib.Path(control_script)),
                   "stdout_tail": (cp.stdout or "").strip().splitlines()[-6:]}
        except Exception as e:                       # noqa: BLE001
            ctl = {"status": "ERROR", "script": control_script, "err": f"{type(e).__name__}: {e}"[:200]}

    all_err = all(all(v == "ERR" for v in (r.get("ok_votes") or [])) or not r.get("ok_votes")
                  for r in recs) if recs else True
    return {
        "model": model,
        "n": len(recs),
        "ruler": cdir.name,
        "ruler_sha256": ruler_sha,
        "harness_sha256": _sha(HERE / "run.py"),
        "runner_sha256": _sha(pathlib.Path(__file__).resolve()),
        "budget_max_tokens": max_tokens,
        "votes": repeat,
        "positive_control": dict(ctl, claim="已知**好**样本必须被判 PASS"),
        "negative_control": dict(ctl, claim="已知**坏**样本必须被判 FAIL（两向各一条）"),
        "noise_floor": {"per_task_flip_rate": noise, "n": len(recs)},
        # ⚠ `ok` 必须是**会为假**的条件，⛔ 不能是「11 个键都在」那种恒真式
        "ok": bool(recs) and len(recs) == len(rows) and not all_err,
        "ok_reason": ("覆盖 %d/%d 且非全程调用失败" % (len(recs), len(rows)))
                     if (recs and len(recs) == len(rows) and not all_err)
                     else ("ℹ 覆盖不全或全程失败: %d/%d all_err=%s" % (len(recs), len(rows), all_err)),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="evals/frozen/mc4_exam_v5")
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 条（0=全部）")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default=None)
    ap.add_argument("--control-script", default="", dest="control_script",
                    help="控制脚本（带 --selftest）；给了才会把 positive/negative_control 记成 MEASURED")
    ap.add_argument("--allow-peak", action="store_true",
                    help="确需在峰时（工作日 09:00–12:00 / 14:00–18:00）跑时放行；"
                         "会在产物 meta 里留 peak_override=true 作为证据")
    a = ap.parse_args()
    t_start = time.time()
    started_at = time.strftime("%Y-%m-%d %H:%M:%S %a", time.localtime(t_start))
    cdir = ROOT / a.dir
    rows = [json.loads(l) for l in (cdir / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    if a.limit:
        # 试点取样：**每 (族, 场) 取前 n 条**，⛔ 不是取前 N 条（否则只覆盖前几族）
        per = max(1, a.limit // (len({r["sub_axis"] for r in rows}) * len({r["pair"] for r in rows})))
        keep, seen = [], Counter()
        for r in rows:
            k = (r["sub_axis"], r["pair"])
            if seen[k] < per:
                seen[k] += 1
                keep.append(r)
        rows = keep
    # ⭐ 常设静默时段闸（2026-10-23 加；实伤见 `evals/_quiet_hours.py` 的 docstring ——
    #    同一天 10:08–10:12 在峰时窗口里跑了 1079 次 API 调用，因为这里**没有任何时钟检查**）
    calls = len(rows) * a.repeat
    is_peak, why = peak_now()
    rc = gate(a.allow_peak, calls, who="exam_v5_teacher(%s)" % a.dir)
    if rc is not None:
        return rc

    key = _key()
    if not key:
        print("⛔ .env 里没有 DEEPSEEK_API_KEY")
        return 2
    print("题目 %d × %d 票 = %d 次调用（max_tokens=%d，workers=%d）"
          % (len(rows), a.repeat, len(rows) * a.repeat, MAXTOK, a.workers), flush=True)
    t0 = time.time()
    out = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one, r, key, a.repeat): r for r in rows}
        for n, f in enumerate(futs, 1):
            rec = f.result()
            out.append(rec)
            if n % 20 == 0 or n == len(rows):
                done = sum(1 for x in out if x["ok"])
                print("  %3d/%d  ok=%d (%.1f%%)  %.0fs"
                      % (n, len(rows), done, 100.0 * done / n, time.time() - t0), flush=True)
    out.sort(key=lambda r: r["id"])
    p = ROOT / (a.out or (a.dir + "/deepseek-flash_teacher.json"))
    p.parent.mkdir(parents=True, exist_ok=True)
    meta = {"dir": a.dir, "model": MODEL, "repeat": a.repeat, "max_tokens": MAXTOK,
            "n": len(out), "secs": round(time.time() - t0, 1),
            "limit": a.limit, "workers": a.workers,
            # ⭐ 2026-10-23 加（T-d + 静默时段留证）：产物自己说清「什么时候跑的、是不是峰时跑的」
            "started_at": started_at,
            "peak_override": bool(is_peak),
            "quiet_window": why,
            "api_calls": len(out) * a.repeat}
    # ⭐ 测量契约 11 字段（只进 meta，⛔ 不动 recs —— 与 r1 的 recs 仍可逐题对比）
    meta.update(contract_meta(cdir, rows, out, MODEL, a.repeat, MAXTOK, a.control_script))
    # ⭐ strict 口径（2026-10-23 追加）：**只有尺自己在 slots 里声明了 sw 才存在**。
    #    ⚠ 口径的出处 = 尺自己的 META.json，⛔ 不是我挑的（见 `strict_of` 的 docstring）
    n_strict = sum(1 for r in out if "ok_strict" in r)
    if n_strict:
        meta_path = cdir / "META.json"
        try:
            mj = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        except Exception:                            # noqa: BLE001
            mj = {}
        meta["strict_caliber"] = {
            "available": True, "n_tasks": n_strict,
            "rule": "tool == slots.gold_tool 且 args.industry == slots.sw",
            "main_verdict": "ok_strict" if mj.get("caliber") else "UNSPECIFIED",
            "declared_by": str(meta_path.relative_to(ROOT)).replace("\\", "/")
                           if meta_path.exists() else "MISSING",
            "ruler_caliber_verbatim": mj.get("caliber", ""),
            "ruler_gold_contract_verbatim": mj.get("gold_contract", ""),
        }
        print("\n⚠ 口径分屏（⛔ 不相加、⛔ 不合并成总分）：")
        print("   lenient（= 老 `ok`，args_any 命中即可）：%d/%d = %.1f%%"
              % (sum(1 for r in out if r["ok"]), len(out),
                 100.0 * sum(1 for r in out if r["ok"]) / len(out)))
        print("   strict （= 尺 META 声明的主判，industry == slots.sw）：%d/%d = %.1f%%"
              % (sum(1 for r in out if r.get("ok_strict")), len(out),
                 100.0 * sum(1 for r in out if r.get("ok_strict")) / len(out)))
    # ⭐ 自证（2026-10-23 追加）：产物**自己带着**合规判决，⛔ 不等别人来扫。
    #   动机：`scripts/contract_scan.py` 是 STOP-B 的量具，但它**不在任何自动通路上**
    #   （准则：一条不在自动通路上的断言 = 不存在）⇒ 如果不写进产物，到期那天它照样"全绿"。
    #   ⚠ 只**记录**，⛔ 不拒绝写盘、⛔ 不改 rc —— 拒绝写盘会让一次跑分白跑。
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import contract_scan as _cs                  # noqa: E402
        _j = _cs.judge({"meta": meta, "recs": out})
        meta["contract_selfcheck"] = {"ok": _j["ok"], "fields_missing": _j["fields_missing"],
                                      "scanner_sha256": _sha(ROOT / "scripts" / "contract_scan.py")}
    except Exception as e:                            # noqa: BLE001
        meta["contract_selfcheck"] = {"ok": None, "err": "%s: %s" % (type(e).__name__, str(e)[:120])}

    p.write_text(json.dumps({"meta": meta, "recs": out}, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    _sc = meta.get("contract_selfcheck") or {}
    print("\n契约自检：%s%s" % (
        "✅ 11 字段齐全" if _sc.get("ok") is True else
        ("⛔ 缺 " + ",".join(_sc.get("fields_missing") or []) if _sc.get("ok") is False
         else "⚠ 判不了（%s）" % _sc.get("err", "")),
        ""))
    by = {}
    for r in out:
        by.setdefault(r["sub_axis"], []).append(r["ok"])
    print("\n按族（多数票）：")
    for k, v in sorted(by.items()):
        print("  %-13s n=%-3d ok=%-3d acc=%.3f" % (k, len(v), sum(v), sum(v) / len(v)))
    print("落盘 %s  用时 %.0fs" % (p, time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
