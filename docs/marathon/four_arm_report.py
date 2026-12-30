# -*- coding: utf-8 -*-
"""**四臂判决的并排报告器** —— 把预注册 §4 的「强制并排打印」变成**可执行**的东西。

═══ 为什么需要它（准则：一条不在自动通路上的断言 = 不存在）═══
  `docs/mc4-fourarm-template-fallback-prereg-20261019.md §4` 写着：
    「主出口 ② 判不了时，**必须**同时打印 SW 与模板面两组 (口径,簇数,k,p_min,p_obs,判决)」。
  ⚠ 但**没有任何程序检查这件事** —— 它只活在一份 md 里。本件把那条义务落成一次调用。

═══ 它做什么 / ⛔ 不做什么 ═══
  ✅ 以**子进程**跑冻结件 `four_arm_verdict.py`（唯一判决入口），**只解析它的输出**；
  ✅ 调 `template_cluster_reading.measure()` 拿模板面读数（⛔ 不重算置换）；
  ✅ 按预注册 §3/§4 打印两行，并给出机器可读 JSON；
  ⛔ 不改任何 rc、不改尺/α/臂集、⛔ 不自己判 WIN/LOSE、⛔ 不碰 GPU、⛔ 不写任何产物。

═══ 触发（逐字照预注册 §3）═══
  `headroom_short == True`  ⇒ 模板面**强制**并排（次级）
  `headroom_short == False` ⇒ 模板面**只作记录**
  主出口因**缺件**没产出 `[MAIN②]` ⇒ 模板面仍打印，但标 `主出口尚未产出`

用法：python -X utf8 docs/marathon/four_arm_report.py [--selftest]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
VERDICT = HERE / "four_arm_verdict.py"
TEMPLATE = HERE / "template_cluster_reading.py"


class ReportError(Exception):
    """解析失败 ⇒ ⛔ 不许静默少打一行。"""


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


# ────────────────────────── 解析（纯函数，可喂靶） ──────────────────────────
_RE_MAIN1 = re.compile(r"\[MAIN①\]\s+trend\s+T=([+-][\d.]+)\s+p=([\d.]+)")
_RE_MAIN2 = re.compile(
    r"\[MAIN②\]\s+簇\s+d_k\s+符号翻转\s+p=([\d.]+)（(\d+)\s*簇.*?量程\s+k=(-?\d+)/(\d+)\s*"
    r"⇒\s*最小可达\s+2\^-k=([\d.eE+-]+)\s*\**（(.*?)）")
_RE_RESULT = re.compile(r"^RESULT:\s*(.+)$", re.M)
# 冻结件**正常的早退路径**（缺件 / 尺不存在 / 口径不可用）—— 它不是解析失败
_RE_NODATA = re.compile(r"^\[(DATA|RULER|CALIBER|CONTRAST)\]\s*❌\s*(.+)$", re.M)


def parse_verdict(text: str) -> dict:
    """从冻结件的 stdout 里取**它自己打出来的**字段。取不到 ⇒ 抛（⛔ 不猜）。"""
    out = {"raw_has_main1": bool(_RE_MAIN1.search(text)),
           "raw_has_main2": bool(_RE_MAIN2.search(text))}
    m2 = _RE_MAIN2.search(text)
    if m2:
        out.update({"p_cluster": float(m2.group(1)), "neff": int(m2.group(2)),
                    "k_headroom": int(m2.group(3)), "n_cluster": int(m2.group(4)),
                    "p_min_cluster": float(m2.group(5)),
                    "headroom_short": "量程不足" in m2.group(6)})
    m1 = _RE_MAIN1.search(text)
    if m1:
        out.update({"T": float(m1.group(1)), "p_trend": float(m1.group(2))})
    mr = _RE_RESULT.search(text)
    if mr:
        out["result"] = mr.group(1).strip()
    if not (m1 or m2 or mr):
        nd = _RE_NODATA.search(text)
        if nd:
            # 冻结件自己的早退（缺件 / 尺不存在 / 口径不可用）—— 合法状态，⛔ 不是解析失败
            out["not_yet"] = "%s: %s" % (nd.group(1), nd.group(2).strip())
            out["result"] = "判不了（%s）" % nd.group(1)
            return out
        raise ReportError("冻结件的输出里既没有 [MAIN①] / [MAIN②] / RESULT / [DATA|RULER|CALIBER|CONTRAST] ❌ —— "
                          "⛔ 不能当作「判不了」，这是解析失败")
    return out


# ────────────────────────── 渲染（纯函数，可喂靶） ──────────────────────────
def render(primary: dict, tpl: dict, rc: int) -> str:
    """按预注册 §4 的两行格式输出。⛔ 不决定任何判决。"""
    L = []
    if "p_cluster" in primary:
        L.append("[主出口②·SW] 簇数=%d  k=%d/%d  p_min=%.4g  p_obs=%.4f  ⇒ %s"
                 % (primary["neff"], primary["k_headroom"], primary["n_cluster"],
                    primary["p_min_cluster"], primary["p_cluster"],
                    "量程不足（WIN 结构上不可达）" if primary["headroom_short"] else "量程可用"))
    else:
        why = primary.get("not_yet") or primary.get("result") or "（未产出）"
        L.append("[主出口②·SW] 簇数=-  k=-/-  p_min=-  p_obs=-  ⇒ 尚未产出：%s" % why)

    if tpl.get("status") == "UNDETERMINED":
        L.append("[次级·模板面] 簇数=-  k=-/-  p_min=-  p_obs=-  ⇒ UNDETERMINED（%s）"
                 % tpl.get("why", ""))
    else:
        p_real = tpl.get("p_real")
        L.append("[次级·模板面] 簇数=%d  k=%d/%d  p_min=%.4g  p_obs=%s  ⇒ %s"
                 % (tpl["n_template"], tpl["k_template"], tpl["n_template"],
                    tpl["p_min"],
                    ("%.4f" % p_real) if p_real is not None else "待 L48 落盘",
                    tpl["status"]))

    # 标签：预注册 §3 —— 只有「主出口 ② 判不了」时模板面才是**强制次级**
    short = primary.get("headroom_short")
    if short is True:
        tag = "⚠ 主出口量程不足 ⇒ 模板面为**强制次级**（另一个问题，⛔ 不替代上一行）"
    elif short is False:
        tag = "只作记录（主出口 ② 可判 ⇒ 模板面不进结论）"
    else:
        tag = "只作记录（主出口尚未产出）"
    L.append("[口径] " + tag)
    L.append("[判决] 主出口 rc=%d · %s（⛔ 本报告器不改任何 rc）"
             % (rc, primary.get("result", "未产出")))
    return "\n".join(L)


def check_render(out: str, headroom_short) -> list:
    """**非恒真**的检查：��注册 §4 的两条硬要求。

    ⚠ 它自己也要能被喂靶打红 —— 见 `selftest()` 的第 4/5 格。
    """
    v = []
    if "主出口②" not in out:
        v.append("缺 [主出口②·SW] 行")
    if "次级·模板面" not in out:
        v.append("缺 [次级·模板面] 行")
    if headroom_short is True and "强制次级" not in out:
        v.append("量程不足却没有标「强制次级」")
    if headroom_short is False and "只作记录" not in out:
        v.append("主出口可判却没有标「只作记录」")
    return v


# ────────────────────────── 实跑 ──────────────────────────
def run_verdict():
    p = subprocess.run([sys.executable, "-X", "utf8", str(VERDICT)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (("\n[STDERR]\n" + p.stderr) if p.stderr else "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    rc, text = run_verdict()
    try:
        primary = parse_verdict(text)
    except ReportError as e:
        print("[REPORT] ❌ %s ⇒ rc=2（⛔ 不静默少打一行）" % e)
        return 2
    tpl_mod = _load("_tpl_for_report", TEMPLATE)
    tpl = tpl_mod.measure()
    out = render(primary, tpl, rc)
    print(out)
    v = check_render(out, primary.get("headroom_short"))
    print("[CHECK] %s" % ("PASS（两行齐 · 标签与触发一致）" if not v else "FAIL：" + "；".join(v)))
    print("[JSON] " + json.dumps({"primary": primary,
                                  "template": {k: tpl.get(k) for k in
                                               ("status", "k_template", "n_template",
                                                "p_min", "p_real", "measured", "missing")},
                                  "verdict_rc": rc}, ensure_ascii=False, default=str))
    return 0 if not v else 2


# ────────────────────────── 喂靶 ──────────────────────────
_SAMPLE_SHORT = """[RULER] sub_axis=magnet_collq 题数=48 簇数=8（G8 设计=240/16 —— ⚠ 只约束 δ 三支）
[MAIN①] trend T=-0.1234  p=0.2500（24 种臂置换，地板 0.0417）
[MAIN②] 簇 d_k 符号翻转 p=0.5000（8 簇 · 256 个符号组合，地板 0.0039）· **量程 k=1/8 ⇒ 最小可达 2^-k=0.5**（⚠ **量程不足**：WIN 结构上不可达）
[MAIN③] 逐 seed T（仅稳健性门，⛔ 不称显著）={1: 0.1}  同向=False
RESULT: 判不了（rc=2 · **量程不足**）：对照臂只在 k=1/8 个簇上有失败
"""

_SAMPLE_NODATA = """[RULER] sub_axis=magnet_collq 题数=48 簇数=8（G8 设计=240/16 —— ⚠ 只约束 δ 三支）
[DATA] ❌ 缺 17 件（前 6: ['s20261016_L48', 's20261017_L0']）⇒ rc=2（判不了）
       约定：logs/tmp/_mc4/_ruler_runs/s{seed}_ruler1_arms_L{L}.json
"""

_SAMPLE_OK = """[MAIN①] trend T=+0.4000  p=0.0417（24 种臂置换，地板 0.0417）
[MAIN②] 簇 d_k 符号翻转 p=0.0039（8 簇 · 256 个符号组合，地板 0.0039）· **量程 k=6/8 ⇒ 最小可达 2^-k=0.01562**（量程可用）
RESULT: WIN（rc=0）
"""


def selftest() -> int:
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = (got == want)
        bad += 0 if ok else 1
        print("  [SELFTEST] %-46s got=%-14s want=%-14s %s"
              % (name, got, want, "PASS" if ok else "FAIL"))

    p_short = parse_verdict(_SAMPLE_SHORT)
    chk("解析：量程不足 ⇒ headroom_short", p_short["headroom_short"], True)
    chk("解析：k_headroom", p_short["k_headroom"], 1)
    chk("解析：p_min_cluster", p_short["p_min_cluster"], 0.5)
    p_ok = parse_verdict(_SAMPLE_OK)
    chk("解析：量程可用 ⇒ headroom_short", p_ok["headroom_short"], False)
    chk("解析：p_cluster", p_ok["p_cluster"], 0.0039)

    tpl = {"status": "TEMPLATE_REACHABLE", "n_template": 15, "k_template": 15,
           "p_min": 3.05e-05, "p_real": 0.8079}
    out_short = render(p_short, tpl, 2)
    chk("渲染：量程不足 ⇒ 两行齐", check_render(out_short, True), [])
    out_ok = render(p_ok, tpl, 0)
    chk("渲染：可判 ⇒ 只作记录", check_render(out_ok, False), [])

    # ── 反向喂靶（准则 10/18）：把**已知坏**的渲染喂给同一个检查，它必须变红 ──
    broken = "[主出口②·SW] 簇数=8 k=1/8 p_min=0.5 p_obs=0.5 ⇒ 量程不足"
    chk("坏样本①（缺模板行）⇒ 检查变红", len(check_render(broken, True)) > 0, True)
    broken2 = ("[主出口②·SW] ... 量程不足\n[次级·模板面] ...\n[口径] 只作记录（主出口可判）")
    chk("坏样本②（量程不足却标只作记录）⇒ 变红",
        any("强制次级" in x for x in check_render(broken2, True)), True)

    # ── 冻结件的**正常早退**（缺件）必须被认成合法状态，⛔ 不是解析失败 ──
    p_nd = parse_verdict(_SAMPLE_NODATA)
    chk("解析：缺件早退 ⇒ not_yet（不抛）", bool(p_nd.get("not_yet")), True)
    chk("渲染：缺件 ⇒ 两行仍齐", check_render(render(p_nd, tpl, 2), None), [])

    # ── 解析失败必须抛，⛔ 不许静默成「判不了」 ──
    try:
        parse_verdict("随便什么 没有任何字段\n")
        chk("垃圾输出 ⇒ 必须抛", "no-raise", "raise")
    except ReportError:
        chk("垃圾输出 ⇒ 必须抛", "raise", "raise")

    print("  SELFTEST %s" % ("PASS" if bad == 0 else "FAIL(%d)" % bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
