# -*- coding: utf-8 -*-
"""mairui 池端点单位/量级体检 (dtgc/zbgc): 判早期数据是否可信。

判据(不靠猜): 跌停封单资金 zj 与流通市值 lt 的比值 —— 单只股票的封单不可能远超其流通市值。
  合理区间: zj/lt ∈ (0, 0.6]
  实测 2020-01-02 新宁物流 zj=297.8亿 / lt=33.9亿 = 8.78 → 明显异常。
本脚本抽 4 个年份各 1 天, 报 zj/lt 的中位数与最大值 → 定「哪几年可用」。

消耗 mairui 配额: 1 次调用/日期。
"""
import json
import sys
import time
import urllib.error
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def lic() -> str:
    for line in open(r"C:/Users/<USER>\finagent\.env", encoding="utf-8"):
        if line.strip().startswith("MAIRUI_LICENCE="):
            return line.strip().split("=", 1)[1]
    raise SystemExit("no licence")


def main() -> None:
    L = lic()
    n = 0
    print("T0 =", time.strftime("%Y-%m-%d %H:%M:%S"), flush=True)
    for pool in ("zbgc",):
        for d in ("2020-06-02", "2023-01-04"):
            url = f"https://api.mairuiapi.com/hslt/{pool}/{d}/{L}"
            n += 1
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                data = json.loads(urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "replace"))
            except urllib.error.HTTPError as e:
                print(f"  {pool} {d}: HTTP {e.code} retry-after={e.headers.get('Retry-After') if e.headers else None}")
                continue
            except Exception as e:
                print(f"  {pool} {d}: ERR {type(e).__name__} {str(e)[:90]}")
                continue
            if not isinstance(data, list) or not data:
                print(f"  {pool} {d}: 空 n={len(data) if isinstance(data, list) else 'non-list'}")
                continue
            k = list(data[0].keys())
            ratios = []
            for r in data:
                zj, lt = r.get("zj"), r.get("lt")
                if zj and lt:
                    ratios.append(zj / lt)
            ratios.sort()
            if ratios:
                med_s = f"{ratios[len(ratios) // 2]:.3f}"
                mx_s = f"{ratios[-1]:.3f}"
            else:
                med_s = mx_s = "n/a(无 zj 或 lt 字段)"
            print(f"  {pool} {d}: n={len(data):<4} keys={k} zj/lt med={med_s} max={mx_s} "
                  f"(n_ratio={len(ratios)})")
            time.sleep(1.0)
    print("T1 =", time.strftime("%Y-%m-%d %H:%M:%S"), f"| 调用数 = {n}", flush=True)


if __name__ == "__main__":
    main()
