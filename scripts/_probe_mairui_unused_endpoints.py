# -*- coding: utf-8 -*-
"""极省探针: 验证 mairui 未用端点的返回形状、历史深度、字段语义 (只打印形状/统计, 不打印 licence)。

用法:
    python scripts/_probe_mairui_unused_endpoints.py [模式]

模式:
    shape   (默认) 3 次调用: lup/auction 单股序列 + dtgc/zbgc 历史深度
    fee     1 次调用: 见 mode=fee 注释 (判定若接新端点的配额成本)
    xlong   1 次调用: 判断 lup/auction 是否对每只股票都返回全历史

产出: data/probe_auction_000993.json (供本地离线语义核对)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

LIC_PATH = r"C:/Users/<USER>\finagent\.env"
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
N_CALLS = 0


def lic() -> str:
    for line in open(LIC_PATH, encoding="utf-8"):
        if line.strip().startswith("MAIRUI_LICENCE="):
            return line.strip().split("=", 1)[1]
    raise SystemExit("no MAIRUI_LICENCE")


def get(url: str):
    global N_CALLS
    N_CALLS += 1
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    return json.loads(raw)


def show(name: str, d) -> None:
    if isinstance(d, list):
        print(f"[{name}] LIST n={len(d)}")
        if d:
            print(f"    keys={list(d[0].keys())}")
            print(f"    head={json.dumps(d[0], ensure_ascii=False)[:230]}")
            print(f"    tail={json.dumps(d[-1], ensure_ascii=False)[:230]}")
    elif isinstance(d, dict):
        print(f"[{name}] DICT keys={list(d.keys())[:16]}")
        print(f"    head={json.dumps(d, ensure_ascii=False)[:340]}")
    else:
        print(f"[{name}] type={type(d)}")


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "shape"
    L = lic()
    print("T0 =", time.strftime("%Y-%m-%d %H:%M:%S"), "mode =", mode, flush=True)

    try:
        if mode == "shape":
            d = get(f"https://api.mairuiapi.com/hsstock/lup/auction/000993/{L}")
            show("lup/auction/000993", d)
            os.makedirs(OUT_DIR, exist_ok=True)
            p = os.path.join(OUT_DIR, "probe_auction_000993.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            print(f"    已存 {p} 供离线核对")
            show("dtgc/2020-01-02(最早历史深度)", get(f"https://api.mairuiapi.com/hslt/dtgc/2020-01-02/{L}"))
            show("zbgc/2020-01-02(最早历史深度)", get(f"https://api.mairuiapi.com/hslt/zbgc/2020-01-02/{L}"))
        elif mode == "xlong":
            # 换一只 2014 年前上市的老股, 看是否也返回完整长历史(验证"1股1次调用=全历史")
            show("lup/auction/600000", get(f"https://api.mairuiapi.com/hsstock/lup/auction/600000/{L}"))
    except urllib.error.HTTPError as e:
        h = dict(e.headers) if e.headers else {}
        print(f"[HTTP {e.code}] {e.reason} retry-after={h.get('Retry-After')} server={h.get('Server')}")
        print("  → 429 无 Retry-After = 当日配额耗尽, 停到次日; 有 Retry-After = 瞬时限流")
    except Exception as e:
        print(f"[ERR] {type(e).__name__} {str(e)[:200]}")

    print("T1 =", time.strftime("%Y-%m-%d %H:%M:%S"), f"| 本次调用数 = {N_CALLS}", flush=True)


if __name__ == "__main__":
    main()
