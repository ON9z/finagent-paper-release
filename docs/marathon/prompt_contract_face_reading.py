# -*- coding: utf-8 -*-
"""A5 §2.5.1f「评测/课程」面（C-M18）的判决器 —— 把「题面契约补充」从**叙事**变成**可证伪的映射**。

═══ 这一面禁止什么 ═══
  禁止：「题面契约补充有效」这句话，**只报它瞄准的那个机制下降**。
  ⇒ 本判决器强制同时报**同族机制的位移**（displacement）。

═══ 强制作出什么可测差别（已实测，非比喻）═══
  同一批 288 题 · 同一 adapter · 同一 greedy 解码 · 5 seed：
      confirm_v5（无补充） → confirm_v7（可选参数契约句）
  机制计数（`缺必填参数 'days'`）：
      magnet    : 18 → 0        ✅ 目标机制被消除
      magnet_v2 : 19 → 0        ✅
  同族位移（`缺必填参数 'channel'`）：
      magnet    :  0 → 2
      magnet_v2 :  0 → 17       ⚠ ⇒ **不是「消除了缺参」，而是「缺参从 days 移到 channel」**

⭐ 这就是为什么这一面需要判决器：**只看目标机制，两个 arm 都报「成功」**；
  看同族合计（magnet_v2：19+0 = 19 ⇒ 0+17 = 17，几乎不变），结论完全不同。

═══ 生产者 / 判据 ═══
  producer: logs/tmp/_mc4/_ruler_runs/s*_cf5_*.json 与 s*_cf7_*.json（同 arm、5 seed）
  judge   : 本文件（`read()` 纯函数 + `judge()` 三值判决 + 四样本自检）

⛔ 只读 · 零 GPU
用法：
  python -X utf8 docs/marathon/prompt_contract_face_reading.py            # 实跑 + 自检
  python -X utf8 docs/marathon/prompt_contract_face_reading.py --selftest # 只跑自检
"""
from __future__ import annotations

import collections
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
RUNS = REPO / "logs/tmp/_mc4/_ruler_runs"
VERS = ["confirm_v5_eval_dir", "confirm_v6_eval_dir", "confirm_v7_eval_dir"]
ARMS = {
    "magnet": "distill_v2_magnet_arm_7b",
    "magnet_v2": "distill_v2_magnet_v2_arm_7b",
}

FACE = "评测/课程 · 题面契约支（补充句的位移检测）"
LEDGER = "M1′∩D2/D12（#1 的兄弟行 · ⛔ 不是新面 · ⛔ 不是 C-M18）"


def mechanism(why: str) -> str:
    """把 ruler 的 `why` 归到一个**机制**标签上。⚠ 判据的粒度必须细到参数名（准则 29）。"""
    if "标签错" in why or "不在允许集" in why:
        return "label"
    if why.startswith("工具错"):
        return "tool_alias"
    m = re.search(r"缺必填参数 '(\w+)'", why)
    if m:
        return "missing:" + m.group(1)
    m = re.search(r"参数 '(\w+)' 值错", why)
    if m:
        return "value:" + m.group(1)
    if "参数不匹配" in why:
        return "value:args_any"
    if "NoneType" in why:
        return "tool_none"
    return "other"


def read(cells):
    """cells: iterable of (version, arm, ok, why) -> Counter[mechanism]（只数失败格）。"""
    c = collections.Counter()
    for _v, _a, ok, why in cells:
        if not ok:
            c[mechanism(why)] += 1
    return c


def judge(target: str, family: str, before: dict, after: dict) -> dict:
    """三值：ELIMINATED / DISPLACED / NO_CHANGE。

    `target`  = 被瞄准的机制（如 `missing:days`）
    `family`  = 与之同族的机制前缀（如 `missing:`）—— 位移只在这个前缀内算
    ⚠ 单向断言（只看 target 降没降）对「放松」方向失明（准则 05）。
    """
    t0, t1 = before.get(target, 0), after.get(target, 0)
    fam0 = sum(v for k, v in before.items() if k.startswith(family))
    fam1 = sum(v for k, v in after.items() if k.startswith(family))
    others = {k: (before.get(k, 0), after.get(k, 0)) for k in set(before) | set(after)
              if not k.startswith(family) and before.get(k, 0) != after.get(k, 0)}
    drop = t0 - t1
    fam_drop = fam0 - fam1
    if t0 == t1:
        verdict = "NO_CHANGE"
    elif drop > 0 and fam_drop < drop / 2:
        verdict = "DISPLACED"          # 目标降了，但同族大半没降 ⇒ 只是搬家
    elif t1 == 0:
        verdict = "ELIMINATED"
    else:
        verdict = "REDUCED"
    return {"target": target, "before": t0, "after": t1,
            "family_before": fam0, "family_after": fam1,
            "off_target_moves": others, "verdict": verdict}


def selftest() -> int:
    """四个已知样本 —— 缺一个，「位移」这一支就没有被证明会亮。"""
    cases = [
        ("eliminated", {"missing:days": 18}, {"missing:days": 0}, "ELIMINATED"),
        ("displaced", {"missing:days": 19}, {"missing:days": 0, "missing:channel": 17}, "DISPLACED"),
        ("reduced", {"missing:days": 18}, {"missing:days": 5}, "REDUCED"),
        ("no_change", {"missing:days": 18}, {"missing:days": 18}, "NO_CHANGE"),
    ]
    bad = 0
    for name, b, a, want in cases:
        got = judge("missing:days", "missing:", b, a)["verdict"]
        ok = got == want
        bad += 0 if ok else 1
        print("  [SELFTEST] %-10s want=%-11s got=%-11s %s"
              % (name, want, got, "PASS" if ok else "FAIL"))
    print("  SELFTEST %s（%d/%d）" % ("PASS" if bad == 0 else "FAIL", len(cases) - bad, len(cases)))
    return 0 if bad == 0 else 1


def main() -> int:
    print("== %s · ledger %s ==" % (FACE, LEDGER))
    if "--selftest" in sys.argv:
        return selftest()

    cells = []
    for p in sorted(RUNS.glob("s*_cf?_*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        ver = pathlib.Path(d["corpus"]).name
        if ver not in VERS:
            continue
        arm = p.stem.split("_", 1)[1]
        for x in d["detailed"]["R_nf4"]:
            cells.append((ver, arm, bool(x["ok"]), x["why"]))

    print("\n== 机制 × 题面版本（5 seed 合计 · 只数失败格）==")
    table = {}
    for arm, tag in ARMS.items():
        name = "cf5_%s" % tag if False else None
        for ver in VERS:
            sel = [c for c in cells if c[0] == ver and c[1].endswith(tag)]
            cnt = read(sel)
            table[(arm, ver)] = cnt
            print("  %-10s %-22s n=%4d 失败=%3d  %s"
                  % (arm, ver, len(sel), sum(cnt.values()), dict(cnt.most_common())))

    print("\n== 判决：v5 → v7（目标 = 缺必填 days · 同族 = 缺必填 *）==")
    rc = selftest()
    print()
    for arm in ARMS:
        j = judge("missing:days", "missing:", table[(arm, VERS[0])], table[(arm, VERS[2])])
        print("  %-10s target %d→%d · 同族 %d→%d ⇒ **%s**"
              % (arm, j["before"], j["after"], j["family_before"], j["family_after"], j["verdict"]))
        if j["off_target_moves"]:
            print("      ⚠ 目标外机制变动：%s" % j["off_target_moves"])
    print("\n⭐ 读法：magnet 报 ELIMINATED / magnet_v2 报 DISPLACED —— "
          "**同一条补充句在两个 adapter 上的结论相反** ⇒ 禁止把它写成一句「补充有效」。")

    # ---- v8（枚举契约）：预注册已落，运行未发生 ----
    v8runs = sorted(RUNS.glob("s*_cf8_*.json"))
    prereg = REPO / "logs/tmp/_mc4/confirm_v8_prereg.json"
    print("\n== v8（`channel` 四个 token 不在 prompt 里 ⇒ 补一条枚举契约）==")
    if prereg.exists():
        pr = json.loads(prereg.read_text(encoding="utf-8"))
        print("  预注册 H1: %s（基线 magnet_v2=%d）" %
              (pr["H1_target"]["pass_if"], pr["H1_target"]["baseline"]["magnet_v2"]))
        print("  零效应 H0: %s" % pr["H0_null"]["mechanisms"])
    print("  运行件：%d 个 ⇒ %s" % (len(v8runs),
          "可判" if len(v8runs) >= 10 else "⛔ **未跑（仅登记，按本仓规矩还不是可测映射）**"))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
