# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 继续攻未拿到的三项（⚠️ 用正确参数 + 多组合重试）。

## ⚠️ 未拿到的三项
| # | 接口 | 上次错因 |
|---|---|---|
| **1** | `futures-basis-history` | ⚠️ 缺 `--spot-indicator-id` |
| **2** | `futures-contract-positions` | ⚠️ `code=5003`（⚠️ 可能 thscode/日期不对）|
| **3** | `futures-daily` | ⚠️ 我漏传参数 |
| **4** | ⭐ `main_contract_thscode` 商品为 null | ⚠️ 试 `futures-secondary-main` · `futures-main-continuous` |
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CLI = pathlib.Path(r"C:/Users/<USER>\Financial-API\python\toolkit\fuyao\scripts\fuyao.py")
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"


def key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("HITHINK_FINANCE_API_KEY") and "=" in line:
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def run(args: list, k: str) -> tuple:
    env = dict(os.environ)
    env["HITHINK_FINANCE_API_KEY"] = k
    p = subprocess.run([PY, "-X", "utf8", str(CLI)] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=120,
                       env=env, cwd=r"C:/Users/<USER>\Financial-API")
    return (p.stdout or "").strip(), (p.stderr or "").strip()


def parse(out: str):
    if not out:
        return None
    try:
        j = json.loads(out)
    except Exception:
        return None
    if isinstance(j, dict) and j.get("code") not in (None, 0):
        return None
    if isinstance(j, dict):
        d = j.get("data")
        if isinstance(d, dict):
            return d.get("item")
        if isinstance(d, list):
            return d
        return j.get("item")
    return j


def main() -> int:
    K = key()
    print("⭐⭐⭐⭐⭐ 继续攻未拿到的三项")
    print("═" * 104)
    # ── ① 主力/连续（⚠ 看商品能否有值）
    print("  ── ① 试 4 个主力类接口（看商品有没有值）──")
    for c in ("futures-main", "futures-secondary-main", "futures-main-continuous",
              "futures-commodity-indexes"):
        out, err = run([c], K)
        it = parse(out)
        if it is None:
            print("     ⚠ %-30s %s" % (c, (err or "空")[:80].replace("\n", " ")))
            continue
        n = len(it) if isinstance(it, list) else "?"
        print("     ✅ %-30s **%s 条**" % (c, n))
        if isinstance(it, list) and it:
            print("        ⭐ [0] %s" % str(it[0])[:280])
            # ⭐ 看有多少非 null 的 thscode
            if isinstance(it[0], dict):
                keys = [k for k in it[0] if "thscode" in k or "contract" in k]
                nn = sum(1 for x in it if any(x.get(k) for k in keys))
                print("        ⭐ 非空(%s)的条数 = %d / %d" % (",".join(keys), nn, len(it)))
    print()
    # ── ② 基差历史（⚠ 加 spot-indicator-id）
    print("  ── ② ⭐ 基差历史（⚠ 加 --spot-indicator-id）──")
    # ⭐ 先从 latest-basis 抓一个真 id
    out, _ = run(["futures-latest-basis"], K)
    it = parse(out) or []
    sid = None
    for x in it:
        if isinstance(x, dict) and x.get("spot_indicator_id"):
            sid = x["spot_indicator_id"]
            break
    print("     ⭐ 从 latest-basis 取到 spot_indicator_id = %s" % sid)
    for args in (["futures-basis-history", "--thscode", "RB00.SHF",
                  "--spot-indicator-id", str(sid)],
                 ["futures-basis-history", "--thscode", "RBZL.SHF",
                  "--spot-indicator-id", str(sid)]):
        out, err = run(args, K)
        it2 = parse(out)
        if it2 is None:
            print("     ⚠ %s ⇒ %s" % (" ".join(args[1:]), (err or "空")[:80].replace("\n", " ")))
        else:
            print("     ✅ %s ⇒ **%d 条**" % (" ".join(args[1:]), len(it2)))
            if it2:
                print("        ⭐ [0] %s" % str(it2[0])[:260])
            break
    print()
    # ── ③ 合约持仓（⚠ 多组合）
    print("  ── ③ ⭐ 合约持仓（⚠ 多组合）──")
    combos = [("RB2701.SHF", "RB", "2026-09-30"), ("RB00.SHF", "RB", "2026-09-30"),
              ("RB2701.SHF", "RB", "2026-10-08"), ("RB00.SHF", "RB", "2026-10-08"),
              ("rb2701", "rb", "2026-09-30")]
    for ts, v, d in combos:
        args = ["futures-contract-positions", "--thscode", ts, "--variety", v, "--date", d]
        out, err = run(args, K)
        it3 = parse(out)
        if it3 is None:
            print("     ⚠ %-12s %-4s %-11s ⇒ %s" % (ts, v, d, (err or "空")[:60].replace("\n", " ")))
        else:
            print("     ✅ %-12s %-4s %-11s ⇒ **%d 条**" % (ts, v, d, len(it3)))
            if it3:
                print("        ⭐ [0] %s" % str(it3[0])[:240])
    print()
    # ── ④ 日线（⚠ 正确参数）
    print("  ── ④ ⭐ 日线（⚠ 正确参数）──")
    for ts in ("RB00.SHF", "RB2701.SHF", "rb2701"):
        out, err = run(["futures-daily", "--thscode", ts,
                        "--start", "2026-09-20", "--end", "2026-10-09"], K)
        it4 = parse(out)
        if it4 is None:
            print("     ⚠ %-12s ⇒ %s" % (ts, (err or "空")[:70].replace("\n", " ")))
        else:
            print("     ✅ %-12s ⇒ **%d 条**" % (ts, len(it4)))
            if it4:
                print("        ⭐ [0] %s" % str(it4[0])[:240])
    print()
    # ── ⑤ CZCE 后缀
    print("  ── ⑤ ⭐ CZCE 后缀验证（⚠ 试 3 种）──")
    for ts in ("TA00.ZCE", "TA00.CZC", "TA00.ZCEX"):
        out, err = run(["futures-warehouse-receipts", "--thscode", ts,
                        "--start-date", "2026-09-01", "--end-date", "2026-10-09"], K)
        it5 = parse(out)
        print("     %-12s ⇒ %s" % (ts, ("✅ %d 条" % len(it5)) if it5 is not None
                                    else ("⚠ " + (err or "空")[:60].replace("\n", " "))))
    print()
    print("  ⚠ 两条边界（照实）：")
    print("     ① ⚠ **key 取自 `finagent/.env`**（⛔ 未打印）")
    print("     ② ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
