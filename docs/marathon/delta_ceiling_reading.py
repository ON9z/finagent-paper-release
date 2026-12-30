# -*- coding: utf-8 -*-
"""δ 支（ruler3）的**量程**判决器 —— 问的是「这条判据在什么输入下能为真？」

═══ 为什么要做（目标①：「本应该对的，却导致失败」）═══
  `four_arm_verdict.py` 的 δ 支有**两个方向**：
      `secondary_ok = (Δ ≥ +0.15)`   —— 正方向（记录项 · `:922` 打印「只报不改判」）
      `delta_lose   = (Δ ≤ −0.15)`   —— 负方向（**进 `lose` 判决** · `:537`）
  两者**共用同一个 Δ**：`Δ = score_d[48] − score_d[0]`，在 `hard_ruler_v3` 的 240 题上
  按 6 seed 池化（`score_d[L] = Σ ok / Σ 题seed`，见 `:474-479`）。
  ⇒ ⚠ 但 **Δ 的上界不是 1，是 `1 − score_d[0]`** —— 对照臂自己的正确率就是天花板。
     若 `1 − score_d[0] < δ = 0.15`，则 **正方向在算术上不可达**，而负方向仍然可达。
  ⇒ 这不是「效应小」，是**量程不足**：同一条读数在「更好」上失明、在「更坏」上正常。
     ⚠ 与准则 18 的「单向守卫」同形 —— 它挡住的那一半，正是它当初想证的那一半。

═══ 判据（⛔ 不自己算分，调生产者自己的 `judge`）═══
  准则 32：写下的数必须就是被消费的那个数 ⇒ 本件**不重写** `score_d` 的公式，而是：
    ① 把 **L48 伪造成全对**（这只表示「假如处理臂满分」，⛔ 不是伪造任何实测读数）；
    ② 把真实的 L0 读数按 `PRIMARY_CALIBER=strict` 喂进 `four_arm_verdict.judge()`；
    ③ 它返回的 `delta_A3_A0` **就是** `1 − score_d[0]` = **Δ 的最大可能值**（天花板）。
  ⭐ 同一个 `judge`、同一份 strict 分层、同一段池化代码 ⇒ 天花板与将来报告里的 Δ 同源。

═══ 三值（⛔ 不把「判不了」写成「不可达」）═══
  BELOW_DELTA     `1 − score_d[0] < δ` ⇒ 正方向**结构上不可达**（负方向仍可达）
  HEADROOM_OK     `1 − score_d[0] ≥ δ` ⇒ 两个方向都在量程内
  UNDETERMINED    没有 ruler3 产物 ⇒ **判不了**（⛔ 不是 BELOW）

⚠ 作用域：只在**已落盘的 seed** 上量；缺的 seed 会打印出来（池化分母随 seed 变）。
⛔ 只读 · 零 GPU · 不改冻结件、不改台账
用法：python -X utf8 docs/marathon/delta_ceiling_reading.py [--selftest]
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
VERDICT = HERE / "four_arm_verdict.py"


def _fv():
    """按路径加载冻结的判决器（⛔ 不复制它的公式）。"""
    spec = importlib.util.spec_from_file_location("_fv_for_delta_ceiling", VERDICT)
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["_fv_for_delta_ceiling"] = m
    spec.loader.exec_module(m)
    return m


def _synth_primary(seeds, fv):
    """主尺合成件：48 题 / 8 簇 / 四臂全对 —— 只为让 `judge` 越过它的数据门与装置门，
    ⛔ 不参与本件的任何读数（本件只读它返回的 δ 支）。"""
    ids = ["p%02d" % (k * 6 + j) for k in range(8) for j in range(6)]
    ic = {i: k // 6 for k, i in enumerate(ids)}
    ok = {s: {L: {i: True for i in ids} for L in fv.ARMS} for s in seeds}
    return ok, ic


def measure(seeds=None, fv=None, runs=None) -> dict:
    """返回 {status, ceiling, delta, measured, missing, why}。
    `runs` 只为自证（喂合成件）；⛔ 生产口径永远是 `four_arm_verdict.RUNS`。"""
    fv = fv or _fv()
    runs = runs or fv.RUNS
    items, info = fv.load_ruler(fv.RULER_DELTA)
    if items is None:
        return {"status": "UNDETERMINED", "why": "ruler3 不存在：%s" % info,
                "measured": [], "missing": list(fv.SEEDS)}
    ids = {r["id"] for r in items}
    items_by_id = {r["id"]: (r.get("slots") or {}).get("sw") for r in items}
    want = list(seeds or fv.SEEDS)
    ok0, measured, missing = {}, [], []
    for s in want:
        v = fv.load_run(s, 0, items_by_id, runs=runs, tag="ruler3")
        if v is None:
            missing.append(s)
        else:
            ok0[s] = v[fv.PRIMARY_CALIBER]
            measured.append(s)
    if not measured:
        return {"status": "UNDETERMINED", "why": "ruler3 上零件 L0 产物 ⇒ 天花板无从量",
                "measured": [], "missing": missing}
    prim, ic = _synth_primary(measured, fv)
    delta = {"ok": {s: {0: ok0[s], 48: {i: True for i in ids}} for s in measured},
             "n": info["n"], "ids": ids}
    c, why_c = fv.contrast_from_producer()
    if c is None:
        return {"status": "UNDETERMINED", "why": "c 向量取不到：%s" % why_c,
                "measured": measured, "missing": missing}
    r = fv.judge(prim, ic, c, measured, info, delta=delta)
    if not r.get("can_judge") or r.get("delta_A3_A0") is None:
        return {"status": "UNDETERMINED",
                "why": "生产者判不了：%s" % (r.get("why") or r.get("delta_why") or "?"),
                "measured": measured, "missing": missing}
    ceil = r["delta_A3_A0"]
    delta_v = fv.DELTA
    return {"status": "BELOW_DELTA" if ceil < delta_v else "HEADROOM_OK",
            "ceiling": ceil, "delta": delta_v, "score_d0": 1.0 - ceil,
            "decidable": r.get("delta_decidable"), "mde": r.get("mde"),
            "measured": measured, "missing": missing, "why": ""}


def _fake_runs(tmp, fv, make_ok):
    """造一份最小 `ruler3` 产物喂给 `measure`（⚠ 形状照搬 `details_to_ok` 的输入：`detailed.R_nf4`）。"""
    items, info = fv.load_ruler(fv.RULER_DELTA)
    # ⚠ `why` 必须能被 `strict_from_why()` 解析出**该题自己的 `slots.sw`**，否则 strict=None
    #   ⇒ `judge` 的 d_none 门把它判成「判不了」，自证会假失败。
    rows = [{"id": r["id"], "type": r.get("type"), "ok": make_ok(r),
             "why": "工具与参数都对（命中 args_any 之一: {'industry': '%s'}）"
                    % ((r.get("slots") or {}).get("sw") or "")} for r in items]
    p = tmp / ("s%d_ruler3_arms_L0.json" % fv.SEEDS[0])
    p.write_text(json.dumps({"detailed": {"R_nf4": rows}}, ensure_ascii=False), encoding="utf-8")
    return tmp


def selftest() -> int:
    """喂靶（准则 10）：**两个方向都必须能出现**，且「没产物」必须是 UNDETERMINED。"""
    import tempfile
    fv = _fv()
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = got == want
        bad += 0 if ok else 1
        print("  [SELFTEST] %-38s got=%-12s want=%-12s %s"
              % (name, got, want, "PASS" if ok else "FAIL"))

    s = fv.SEEDS[0]
    with tempfile.TemporaryDirectory() as d:
        tmp = pathlib.Path(d)
        # ① 全对对照 ⇒ 天花板 0 < δ（证明 BELOW 能被产出）
        _fake_runs(tmp, fv, lambda r: True)
        chk("全对对照 ⇒ BELOW_DELTA", measure([s], fv, runs=tmp)["status"], "BELOW_DELTA")
        # ② 全错对照 ⇒ 天花板 1 ≥ δ（证明它不是恒 BELOW —— 这条是「已知该绿」的一半）
        _fake_runs(tmp, fv, lambda r: False)
        chk("全错对照 ⇒ HEADROOM_OK", measure([s], fv, runs=tmp)["status"], "HEADROOM_OK")
    # ③ 零产物 ⇒ UNDETERMINED（⛔ 不许写成 BELOW）
    with tempfile.TemporaryDirectory() as d:
        chk("零产物 ⇒ UNDETERMINED", measure([s], fv, runs=pathlib.Path(d))["status"], "UNDETERMINED")
    return 0 if bad == 0 else 1


def main() -> int:
    print("== δ 支量程：`secondary_ok` 在 ruler3 上够得着吗 ==")
    rc = selftest()
    print()
    r = measure()
    print("  判决：**%s**" % r["status"])
    print("  已量 seed：%s（缺 %s / 共 %d）" % (r["measured"], r["missing"], len(_fv().SEEDS)))
    if r["status"] == "UNDETERMINED":
        print("  ⚠ %s ⇒ **判不了**（⛔ 不是「不可达」）" % r["why"])
        return rc
    print("  strict 对照成功率 score_d[0] = %.4f ⇒ **Δ 上界 = 1 − score_d[0] = %+.4f**"
          % (r["score_d0"], r["ceiling"]))
    print("  δ = %.2f · MDE = %.4f（δ 支可判=%s）" % (r["delta"], r["mde"] or 0, r["decidable"]))
    if r["status"] == "BELOW_DELTA":
        print("\n⭐ 结论形状：**正方向（`secondary_ok`）在算术上不可达** —— 天花板 %+.4f < δ %.2f。"
              % (r["ceiling"], r["delta"]))
        print("   ⇒ 即使处理臂把对照臂的**全部**失败题都做对，Δ 也到不了 +%.2f。" % r["delta"])
        print("   ⇒ ⛔ 不许把它读成「效应为负 / 未达标」；正确措辞 = **量程不足（天花板效应）**。")
        print("   ⚠ 负方向（`delta_lose`，Δ ≤ −%.2f）**仍然可达** ⇒ 同一条尺**单向**：能说「更坏」，⛔ 不能说「更好」。"
              % r["delta"])
        print("   ⚠ `secondary_ok` 在 `four_arm_verdict.py` 里**不进判决**（`:922` 打印「只报不改判」；"
              "唯一消费者是 `:773` 的自证）⇒ 本结论**不动** WIN/LOSE，只订正对这一行的读法。")
    else:
        print("\n⭐ 结论形状：两个方向都在量程内（天花板 %+.4f ≥ δ %.2f）⇒ 无天花板效应。"
              % (r["ceiling"], r["delta"]))
    if r["missing"]:
        print("  ⚠ 池化分母只含已量 seed；%d 个 seed 落盘后须复跑本件（天花板随对照臂成功率变）。"
              % len(r["missing"]))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
