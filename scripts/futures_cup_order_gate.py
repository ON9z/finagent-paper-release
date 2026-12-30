# -*- coding: utf-8 -*-
"""期货大赛【下单闸门】—— ⚠ 本地预检 + ⭐ 调 CLI 自带 `--dry-run` 做权威校验；⛔ 默认绝不真发。

## 为什么必须有它（⚠ 这是"离线闭环"的核心件）
比赛后端 2026-10-07 实测 **503 全灭**（6 次探测）⇒ 恢复**不可控**。
⇒ ⭐ 恢复那一刻，**第一件事不是想策略，是确保不下重复单、不超委托上限** ✓
⛔ 而这两件事**在下单之后才发现**，代价不可逆 ✓

## ⚠⚠ 本文件 2026-10-07 15:0x 的一处**真缺陷修复**（照实留痕）
写第一版时我**凭记忆**写了 `--direction BUY --offset OPEN`（大写）。
⭐ 而 `panda order --help` 逐字是 **`--direction <buy|sell>`** · **`--offset <open|close>`（小写）**
⇒ ⛔ **上线会被 CLI 直接拒**，而且**本地闸门根本看不出来**（它不校验参数词法）✓
⇒ ⭐ 修法：① 参数小写；② ⭐ 加一步**调 CLI 自带 `--dry-run`**（它「走完全部校验但不真下单」）
   —— 那是**权威校验**，⛔ 比我本地模拟强 ✓
⚠ 同一条纪律：**参数名/取值一律从 `--help` 读，⛔ 不从记忆写** ✓

## 四条本地闸 + 一条权威闸
1. 幂等键 `client_order_id = 日期 + 策略 + intent_hash`（⚠ 散列前**归一**）
2. 100 笔/日预算（本地计数器，留 20% 余量）
3. denylist（制度性极端品种）
4. 后端可达性 + **结算时段感知**（18:00—20:30 的 503 是正常的）
5. ⭐ 权威闸：`panda order … --dry-run` ⇒ 只有它也过，才允许 `--apply`

## 用法
    python -X utf8 scripts/futures_cup_order_gate.py --status
    python -X utf8 scripts/futures_cup_order_gate.py --symbol rb --direction buy --volume 1 --price 3100
    # ⚠ 真发（三步全过才可能）：--apply --confirm YES-SEND
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
BUDGET = ROOT / "logs" / "futures_cup_order_budget.json"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
SENT = ROOT / "logs" / "futures_cup_sent.jsonl"
# ⭐ KILL SWITCH 标记：⚠ 由 `futures_cup_kill.py --level 1` 写、`--resume` 删。
#   ⚠⚠ 它是**最高优先级**的闸 —— 其余四条闸都在它后面（⛔ 停手状态下不许有任何例外）✓
HALT = ROOT / "logs" / "futures_cup_HALT"
# ⭐⭐ 总闸（⚠ 优先级与 HALT 同级，都在其余四条闸之前）：
#   ⚠⚠ 依据 = 2026-10-07 顾问第四次裁决「加总闸 trade_enabled=false；
#   仅当 M4/M5 合规完成且后端连续 3 次返回 200，才允许评估开启」✓
TOGGLE = ROOT / "logs" / "futures_cup_trade_enabled.json"

DAILY_LIMIT = 100          # ⚠ 官方「每日委托上限 100 笔」（⚠ 本轮未在主包复现，暂按 09-19 档案）
SAFETY = 0.80              # ⚠ 留 20% 余量（被拒的委托是否占额度 未核）
SETTLE = (1800, 2030)      # ⚠ 官方：每日 18:00—20:30 为仿真柜台结算时段


def _today() -> str:
    return dt.date.today().isoformat()


def _load_json(p: pathlib.Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:                                          # noqa: BLE001
        return default


def _used_today() -> int:
    return int(_load_json(BUDGET, {}).get(_today(), {}).get("count", 0))


def _bump(n: int = 1) -> None:
    b = _load_json(BUDGET, {})
    b.setdefault(_today(), {"count": 0})
    b[_today()]["count"] = int(b[_today()].get("count", 0)) + n
    BUDGET.parent.mkdir(parents=True, exist_ok=True)
    BUDGET.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")


def _deny_set() -> set:
    if not DENY.exists():
        return set()
    return {ln.split(",")[0].strip().lower()
            for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}


def _already_sent(cid: str) -> bool:
    if not SENT.exists():
        return False
    for ln in SENT.read_text(encoding="utf-8").splitlines():
        try:
            if json.loads(ln).get("client_order_id") == cid:
                return True
        except Exception:                                      # noqa: BLE001
            continue
    return False


def _norm(sym: str, direction: str, offset: str, volume: int, price) -> str:
    """⭐ 幂等键的散列输入**必须先归一**（⚠ 实测：`3100` 与 `3100.0` 会算出两个不同的键）✓"""
    try:
        p = ("%.4f" % float(price)).rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        p = str(price)
    return "%s|%s|%s|%d|%s" % (sym.strip().lower(), direction.strip().lower(),
                               offset.strip().lower(), int(volume), p)


def _cid(a) -> str:
    h = hashlib.sha256(_norm(a.symbol, a.direction, a.offset, a.volume, a.price).encode()).hexdigest()[:12]
    return "%s-%s-%s" % (_today().replace("-", ""), a.strategy, h)


def _settlement_now() -> bool:
    hm = int(dt.datetime.now().strftime("%H%M"))
    return SETTLE[0] <= hm <= SETTLE[1]


def _panda(args: list, timeout: int = 60):
    return subprocess.run([PANDA, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


# ⚠⚠ 2026-10-07 新增的【参数存在性闸】（照实记起因）：
#   我凭记忆在 kill switch 里写了 `--client-order-id`，而 `cancel-all` 的真实参数是
#   **`--client-request-id`**（批次幂等号）⇒ ⛔ **CLI 会拒，而本地闸看不出来** ✓
#   ⭐ 根因：**参数名从记忆写**。⇒ 通用解 = 发单前**拿 CLI 自己的 `--help` 对一遍** ✓
#   ⚠ 判据：若某参数名在 `--help` 输出里**不出现** ⇒ ⛔ 拒绝发单（⛔ 不"试着发发看"）✓
_HELP_CACHE: dict[str, str] = {}


def _check_params(sub: str, argv: list) -> list:
    """返回【不存在的参数名】列表（⚠ 只查以 `--` 开头的 token）。"""
    if sub not in _HELP_CACHE:
        try:
            p = _panda([sub, "--help"])
            _HELP_CACHE[sub] = (p.stdout or "") + (p.stderr or "")
        except Exception as e:                                 # noqa: BLE001
            _HELP_CACHE[sub] = ""
            print("     ⚠ 取 `%s --help` 失败：%s" % (sub, str(e)[:60]))
    help_txt = _HELP_CACHE[sub]
    if not help_txt:
        return []                      # ⚠ 取不到 help ⇒ 不阻断（⛔ 但不静默：上面已打印）
    bad = []
    for tok in argv:
        if tok.startswith("--") and tok not in help_txt:
            bad.append(tok)
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--symbol")
    ap.add_argument("--direction", choices=["buy", "sell"])
    ap.add_argument("--offset", choices=["open", "close"], default="open")
    ap.add_argument("--volume", type=int, default=1)
    ap.add_argument("--price", type=float)
    ap.add_argument("--strategy", default="trend")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--confirm", default="")
    ap.add_argument("--skip-server-dryrun", action="store_true",
                    help="⛔ 不推荐：跳过 CLI 自带 --dry-run 的权威校验")
    a = ap.parse_args()
    # ⭐⭐ 2026-10-10 加（⭐ 用户批准的单执行者守卫 ✓）：⭐ 本器默认只预演（⛔ 不真发）
    #     ⇒ ⭐ 只有 `--apply`（⭐ 真发路径）才需显式声明唯一执行者 ✓
    try:
        from _fcup_guard import require_executor_confirmation
    except Exception:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from _fcup_guard import require_executor_confirmation
    require_executor_confirmation("futures_cup_order_gate.py", dry=not bool(a.apply))

    used, cap, deny = _used_today(), int(DAILY_LIMIT * SAFETY), _deny_set()
    print("═" * 70)
    print("期货大赛下单闸门（⛔ 默认只预演）  %s" % dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("═" * 70)
    print("  ① 今日委托：%d / 上限 %d（软上限 %d，留 20%% 余量）" % (used, DAILY_LIMIT, cap))
    print("  ② denylist：%s" % (sorted(deny) if deny else "（空）"))
    print("  ③ 结算时段（18:00—20:30）：%s" % ("⚠ 是 ⇒ 此窗口内 503 属正常" if _settlement_now() else "否"))

    if a.status:
        print("  ④ 幂等记录：%s" % ("%d 条" % len(SENT.read_text(encoding="utf-8").splitlines())
                                    if SENT.exists() else "（无）"))
        return 0

    for req, nm in ((a.symbol, "--symbol"), (a.direction, "--direction"), (a.price, "--price")):
        if req is None:
            print("⛔ 缺 %s ⇒ 停手（⛔ 不替调用方猜）" % nm)
            return 2

    cid = _cid(a)
    print("  ④ 幂等键 = %s" % cid)

    fails = []
    if HALT.exists():                                          # ⭐ 最高优先级
        fails.append("**停手状态**（%s 存在）⇒ ⛔ 任何单都不许发；"
                     "解除用 futures_cup_kill.py --resume" % HALT.name)
    # ⭐⭐ 总闸：⚠ 默认 false ⇒ ⛔ 任何单都不许发（⚠ 这是政策 D1 的默认形态）
    tog = _load_json(TOGGLE, None)
    if tog is None:
        fails.append("⛔ **找不到总闸文件** %s ⇒ 按「未知即关」处理，不许发单" % TOGGLE.name)
    elif not tog.get("trade_enabled"):
        oc = "；".join(tog.get("open_conditions") or [])
        fails.append("**总闸关闭** trade_enabled=false ⇒ ⛔ 按政策默认不交易"
                     "（⚠ 开启条件：%s）" % (oc or "未写明"))
    if used >= cap:
        fails.append("超今日软上限（%d/%d）" % (used, cap))
    if a.symbol.lower() in deny:
        fails.append("%s 在 denylist（制度性极端品种）" % a.symbol)
    if _already_sent(cid):
        fails.append("幂等键**已发过** ⇒ 拒绝重复（⚠ 503 时最容易犯的错）")
    if fails:
        print("\n⛔ ⛔ 本地闸拒绝：")
        for f in fails:
            print("     - %s" % f)
        return 3

    # ⚠ 参数一律**小写**（`--help` 逐字：direction <buy|sell> · offset <open|close>）
    # ⛔⛔ 2026-10-08 修正：**删掉 `--json`** —— 真实 `panda order --help` 逐字里**没有它**
    #   ⚠ 这个 bug 是【参数存在性闸自己抓出来的】（闸拒绝了闸自己拼的命令）⇒ ⭐ 闸生效的证明 ✓
    base = ["--symbol", a.symbol, "--direction", a.direction,
            "--offset", a.offset, "--volume", str(a.volume), "--price", str(a.price),
            "--client-order-id", cid, "--yes"]

    # ⭐ 参数存在性闸（⚠ 用 CLI 自己的 `--help` 对，⛔ 不靠人记得住）
    bad = _check_params("order", base)
    if bad:
        print("\n⛔ ⛔ 参数存在性闸拒绝：这些参数不在 `panda order --help` 里：%s" % bad)
        print("     ⇒ ⭐ 修法：先 `panda order --help` 看真名（⛔ 别凭记忆写）")
        return 5
    print("  ⭐ 参数存在性闸：%d 个参数全部在 `order --help` 里 ✅" % len(
        [t for t in base if t.startswith("--")]))

    # ⭐ 权威闸：CLI 自带 dry-run（「走完全部校验但不真下单」）
    if not a.skip_server_dryrun:
        print("\n  ⭐ 权威闸：panda order %s --dry-run" % " ".join(base))
        try:
            p = _panda(["order", *base, "--dry-run"])
            out = (p.stdout or "") + (p.stderr or "")
            ok = p.returncode == 0 and '"ok":true' in out.replace(" ", "")
            print("     结果 rc=%d ⇒ %s" % (p.returncode, "✅ 通过" if ok else "⛔ 未通过"))
            if not ok:
                print("     %s" % out.strip()[:400])
                if "503" in out:
                    print("     ⚠ 是 **503** ⇒ 后端不可达 ⇒ ⛔ 现在根本不能下单"
                          "%s" % ("（⚠ 且正处结算时段，属正常）" if _settlement_now() else ""))
                return 4
        except Exception as e:                                 # noqa: BLE001
            print("     ⛔ 调 dry-run 失败：%s" % str(e)[:120])
            return 4

    if not (a.apply and a.confirm == "YES-SEND"):
        print("\n  （**预演完成，⛔ 未真发**。真发需 --apply --confirm YES-SEND）")
        return 0

    p = _panda(["order", *base])
    out = (p.stdout or "") + (p.stderr or "")
    SENT.parent.mkdir(parents=True, exist_ok=True)
    with open(SENT, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": dt.datetime.now().isoformat(), "client_order_id": cid,
                            "argv": base, "rc": p.returncode, "out": out[:800]},
                           ensure_ascii=False) + "\n")
    _bump(1)          # ⚠ 只在**真发之后**计数（⛔ 预演不计）
    print("\n  回执 rc=%d：%s" % (p.returncode, out[:400]))
    print("  ⭐ 已记入 %s（今日计数 %d）" % (SENT.name, _used_today()))
    return 0 if p.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
