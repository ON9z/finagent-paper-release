# -*- coding: utf-8 -*-
"""2.16 风险事件预测：把面板/prompts 转成训练器可读 raw.jsonl（内容监督/蒸馏）。

默认 mode=label：目标 = 风险等级（高/低）+ 基于给定特征的简要依据（确定性模板，便于先启用训练）。
mode=teacher：若给了 --teacher-raw（teacher_eval 生成的 JSONL），用老师 content 作为目标（蒸馏）。

用法:
  python -X utf8 scripts/_mc4_redflag_train_corpus.py --selftest
  python -X utf8 scripts/_mc4_redflag_train_corpus.py --run --mode label --max-n 500
"""
from __future__ import annotations

import argparse
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"
SYSTEM = "你是严谨的A股风控分析师。只根据给定数据判断风险并说明依据。"


def fmt(v, nd=2):
    if v is None:
        return "unknown"
    try:
        x = float(v)
        if abs(x) >= 1e8:
            return f"{x/1e8:.{nd}f}亿"
        return f"{x:.{nd}f}"
    except Exception:
        return str(v)


def build_rationale(r: dict, label: int) -> str:
    f = r.get("features") or {}
    risks = []
    if int(r.get("prior_major_365d") or 0) > 0:
        cats = ",".join(r.get("prior_major_categories_365d") or [])
        risks.append(f"过去365天出现{r['prior_major_365d']}次重大风险公告({cats})")
    if f.get("debt_ratio") is not None and f["debt_ratio"] > 0.7:
        risks.append(f"资产负债率{float(f['debt_ratio']):.2f}偏高")
    if f.get("ocf_to_np") is not None and f["ocf_to_np"] < 0:
        risks.append(f"经营现金流/净利润为{float(f['ocf_to_np']):.2f}（现金流与利润背离）")
    if f.get("roe") is not None and float(f["roe"]) < 0:
        risks.append(f"ROE为{float(f['roe']):.2f}%为负")
    if f.get("np_yoy") is not None and float(f["np_yoy"]) < -50:
        risks.append(f"净利同比{float(f['np_yoy']):.2f}%大幅下滑")
    if f.get("ar_to_rev") is not None and f["ar_to_rev"] > 0.3:
        risks.append(f"应收账款/营收{float(f['ar_to_rev']):.2f}偏高")
    if f.get("inv_to_rev") is not None and f["inv_to_rev"] > 0.3:
        risks.append(f"存货/营收{float(f['inv_to_rev']):.2f}偏高")
    if f.get("goodwill_to_equity") is not None and f["goodwill_to_equity"] > 0.3:
        risks.append(f"商誉/净资产{float(f['goodwill_to_equity']):.2f}偏高")
    # positive signals
    good = []
    if f.get("roe") is not None and float(f["roe"]) >= 10:
        good.append(f"ROE {float(f['roe']):.2f}%尚可")
    if f.get("ocf_to_np") is not None and f["ocf_to_np"] >= 0.8:
        good.append(f"经营现金流/净利润{float(f['ocf_to_np']):.2f}较健康")
    if f.get("debt_ratio") is not None and f["debt_ratio"] < 0.5:
        good.append(f"资产负债率{float(f['debt_ratio']):.2f}可控")
    if label == 1:
        body = "；".join(risks[:4]) if risks else "财务指标未显示明显风险，但未来180天存在重大风险事件（需持续跟踪公告与经营变化）"
        conf = 80
    else:
        body = "；".join(good[:3]) if good else "财务指标总体未显示显著风险"
        if risks:
            body += "；需关注：" + "；".join(risks[:2])
        conf = 75
    return f"判断：{'是' if label else '否'}\n置信度：{conf}\n依据：{body}。"


def build(panel_path: pathlib.Path, prompts_path: pathlib.Path, mode: str = "label",
          teacher_raw: pathlib.Path | None = None, max_n: int = 0):
    panel = {}
    for l in panel_path.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l); panel[r["id"]] = r
    prompts = [json.loads(l) for l in prompts_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    teacher = {}
    if mode == "teacher" and teacher_raw and teacher_raw.exists():
        for l in teacher_raw.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l); teacher[r["id"]] = r
    out = []
    for p in prompts:
        if max_n and len(out) >= max_n:
            break
        r = panel.get(p["id"], {})
        label = int(p.get("label", p.get("label_first_180d", p.get("label_major_180d", 0))) or 0)
        if mode == "teacher":
            tr = teacher.get(p["id"])
            if not tr or not tr.get("content"):
                continue
            target = tr["content"].strip()
        else:
            target = build_rationale(r, label)
        out.append({"id": p["id"], "system": SYSTEM, "prompt": p["prompt"], "target": target,
                    "label_major_180d": label, "label": label})
    return out


def selftest() -> int:
    r = {"features": {"debt_ratio": 0.8, "ocf_to_np": -0.5, "roe": -2}, "prior_major_365d": 1, "prior_major_categories_365d": ["investigation"]}
    t = build_rationale(r, 1)
    assert "判断：是" in t and "置信度：80" in t and "资产负债率" in t and "重大风险公告" in t, t
    t2 = build_rationale({"features": {"roe": 12, "debt_ratio": 0.4, "ocf_to_np": 1.1}}, 0)
    assert "判断：否" in t2 and "置信度：75" in t2 and "ROE" in t2, t2
    print("REDFLAG_TRAIN_CORPUS_SELFTEST PASS", t.replace("\n", " | ")[:160])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--panel", default=str(TMP / "_redflag_panel.jsonl"))
    ap.add_argument("--prompts", default=str(TMP / "redflag_llm/train_prompts.jsonl"))
    ap.add_argument("--out-dir", default=str(TMP / "redflag_train_raw"))
    ap.add_argument("--mode", choices=["label", "teacher"], default="label")
    ap.add_argument("--teacher-raw", default="")
    ap.add_argument("--max-n", type=int, default=0)
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.run:
        ap.print_help(); return 0
    rows = build(pathlib.Path(a.panel), pathlib.Path(a.prompts), mode=a.mode,
                 teacher_raw=pathlib.Path(a.teacher_raw) if a.teacher_raw else None, max_n=a.max_n)
    out = pathlib.Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    (out / "raw.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else ""), encoding="utf-8")
    man = {"ts": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"), "mode": a.mode, "n": len(rows),
           "pos": sum(r["label_major_180d"] for r in rows), "out": str(out / "raw.jsonl")}
    (out / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TRAIN_CORPUS_BUILT", json.dumps(man, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
