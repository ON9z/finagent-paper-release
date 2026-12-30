# -*- coding: utf-8 -*-
"""Goal 自动流水线（CPU）：等 CNINFO 采集完成 → 事件标签 → 面板 → 强基线 → LLM prompts。

用法: python -u -X utf8 scripts/_mc4_goal_redflag_pipeline.py
（用 train-qlora venv 运行，确保 sklearn/xgboost 可用）
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"
PY = sys.executable


def run(script: str, args: list[str], log_name: str) -> int:
    log = TMP / log_name
    cmd = [PY, "-u", "-X", "utf8", str(ROOT / "scripts" / script)] + args
    print("RUN", " ".join(cmd), flush=True)
    with log.open("w", encoding="utf-8") as f:
        rc = subprocess.call(cmd, cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT)
    print("DONE", script, "rc=", rc, "log=", log, flush=True)
    return rc


def main() -> int:
    summary = TMP / "_cninfo_ann_hist_keyword_summary.json"
    t0 = time.time()
    print("WAIT_COLLECTOR_SUMMARY", flush=True)
    while not summary.exists():
        if time.time() - t0 > 45 * 60:
            print("TIMEOUT_WAIT_COLLECTOR", flush=True)
            break
        time.sleep(5)
    print("COLLECTOR_SUMMARY_READY", summary.exists(), flush=True)
    results = {}
    results["labels"] = run("_mc4_redflag_hist_label_build.py", [], "_pipeline_labels.log")
    results["panel"] = run("_mc4_redflag_panel_build.py", ["--run"], "_pipeline_panel.log")
    results["baseline"] = run("_mc4_redflag_baseline.py", ["--run"], "_pipeline_baseline.log")
    results["prompts"] = run("_mc4_redflag_prompt_build.py", [], "_pipeline_prompts.log")
    done = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "rc": results}
    (TMP / "_goal_redflag_pipeline_done.json").write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
    print("PIPELINE_DONE", json.dumps(done, ensure_ascii=False), flush=True)
    return 0 if all(v == 0 for v in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
