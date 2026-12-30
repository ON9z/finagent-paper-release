# -*- coding: utf-8 -*-
"""WorkBuddy 桌面应用批量采集（非浏览器；每题一个干净任务；专家=股票研究专家）。

用法:
  python -X utf8 scripts/_mc4_wb_desktop_collect.py --selftest
  python -X utf8 scripts/_mc4_wb_desktop_collect.py --build-only
  python -X utf8 scripts/_mc4_wb_desktop_collect.py --run --max-wait 1800
  python -X utf8 scripts/_mc4_wb_desktop_collect.py --capture-only --id <id>
  python -X utf8 scripts/_mc4_wb_desktop_collect.py --prompt-file <file> --id <id> --run-one

安全：只操作已打开的 WorkBuddy-app.exe；不读 cookie/凭据；不改配置；不打断其它窗口。
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, re, sys, time
from datetime import datetime
from PIL import Image
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_wb_desktop as D
import _mc4_wb_desktop_prompt as P
import _mc4_wb_desktop_audit as A

T = HERE.parent / "logs" / "tmp" / "_mc4"
BATCH = T / "_wb_desktop_batch"
PROMPT_DIR = BATCH / "prompts"
RAW = T / "_wb_desktop_raw.jsonl"

DEFAULT_ITEMS = [
    {"id": "wbdesk_batch_000001_2024-06-14", "name": "平安银行", "code": "000001", "date": "2024-06-14", "hd": 20, "risk_pref": "中性"},
    {"id": "wbdesk_batch_300750_2024-03-29", "name": "宁德时代", "code": "300750", "date": "2024-03-29", "hd": 20, "risk_pref": "中性"},
    {"id": "wbdesk_batch_600036_2023-12-29", "name": "招商银行", "code": "600036", "date": "2023-12-29", "hd": 20, "risk_pref": "中性"},
]

# 相对窗口左上角的固定 UI 坐标（窗口 2163x1353，DPI aware）
REL_NEW_TASK = (95, 167)
REL_INPUT_EMPTY = (900, 500)
REL_INPUT_BOTTOM = (900, 1220)  # conversation 状态下输入框
REL_MESSAGE_AREA = (1200, 700)
REL_COMPLETED = (746, 355)


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def build_prompt_for(item, outdir=PROMPT_DIR):
    outdir = pathlib.Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    prompt, led = P.build_prompt(item["name"], item["code"], item["date"], int(item.get("hd", 20)), item.get("risk_pref", "中性"))
    pfile = outdir / (item["id"] + ".txt")
    pfile.write_text(prompt, encoding="utf-8")
    man = {
        "id": item["id"], "ts": _now(), "name": item["name"], "code": item["code"],
        "date": item["date"], "hd": int(item.get("hd", 20)), "risk_pref": item.get("risk_pref", "中性"),
        "ledger_hash": led.get("hash"), "ledger_n": len(led.get("ledger", [])),
        "prompt_sha256": _sha(prompt), "prompt_chars": len(prompt), "file": str(pfile),
    }
    (outdir / (item["id"] + ".manifest.json")).write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return prompt, man


def expert_selected(img_path):
    """当前任务页底部是否有绿色专家图标+股票研究专家（按像素判定；不信任标题）。"""
    im = np.array(Image.open(img_path).convert("RGB"))[580:680, 700:1100]
    r, g, b = im[:, :, 0].astype(int), im[:, :, 1].astype(int), im[:, :, 2].astype(int)
    green = int(((g > 80) & (g > r + 25) & (g > b + 10)).sum())
    return green > 50, green


def button_state(img_path, region=(1750, 1180, 1920, 1330)):
    """判定对话态右下按钮：方块=generating；箭头=idle。返回 (state, white_inner)。"""
    im = np.array(Image.open(img_path).convert("L").crop(region))
    # 圆按钮在右半边；排除麦克风图标
    reg = im[:, 55:]
    ys, xs = np.where(reg < 80)
    if len(xs) < 20:
        return "idle", int(len(xs))  # 完成态输入框未聚焦时无停止/发送圆钮（无停止按钮=已结束）
    if len(xs) < 150:
        return "unknown", int(len(xs))
    cx = float(xs.mean() + 55); cy = float(ys.mean())
    yy, xx = np.mgrid[0:im.shape[0], 0:im.shape[1]]
    inner = (xx - cx) ** 2 + (yy - cy) ** 2 <= 14 ** 2
    white_inner = int(((im > 200) & inner).sum())
    return ("generating" if white_inner > 260 else "idle"), white_inner


def _ctrl_a():
    D.user32.keybd_event(0x11, 0, 0, 0); time.sleep(0.05)
    D.key(0x41)
    D.user32.keybd_event(0x11, 0, 2, 0); time.sleep(0.15)


def _ctrl_c():
    D.user32.keybd_event(0x11, 0, 0, 0); time.sleep(0.05)
    D.key(0x43)
    D.user32.keybd_event(0x11, 0, 2, 0); time.sleep(0.15)


def click_new_task(w):
    D.activate(w["hwnd"]); time.sleep(0.5)
    D.click(w["rect"][0] + REL_NEW_TASK[0], w["rect"][1] + REL_NEW_TASK[1]); time.sleep(2.0)


def select_stock_research_expert(w, shot_path=None):
    """从新建任务页空白状态选择 股票研究专家：侧栏专家页→股票研究专家→召唤→提示确认。"""
    D.activate(w["hwnd"]); time.sleep(0.4)
    D.click(w["rect"][0] + 95, w["rect"][1] + 269); time.sleep(2.0)   # 专家·技能·连接器
    D.click(w["rect"][0] + 970, w["rect"][1] + 353); time.sleep(2.0)  # 股票研究专家
    D.click(w["rect"][0] + 827, w["rect"][1] + 253); time.sleep(2.5)  # 召唤
    D.click(w["rect"][0] + 1315, w["rect"][1] + 765); time.sleep(2.5) # 悉知并继续使用（若弹窗）
    if shot_path:
        D.screenshot(w["hwnd"], shot_path)


def ensure_expert(w, shot_path=None):
    D.activate(w["hwnd"]); time.sleep(0.3)
    if shot_path is None:
        shot_path = BATCH / "_ensure_expert.png"
    BATCH.mkdir(parents=True, exist_ok=True)
    D.screenshot(w["hwnd"], shot_path)
    sel, g = expert_selected(shot_path)
    if sel:
        return True, g
    select_stock_research_expert(w, shot_path)
    sel, g = expert_selected(shot_path)
    return sel, g


def paste_prompt(w, prompt):
    D.activate(w["hwnd"]); time.sleep(0.4)
    D.click(w["rect"][0] + REL_INPUT_EMPTY[0], w["rect"][1] + REL_INPUT_EMPTY[1]); time.sleep(0.5)
    _ctrl_a()
    D.clip_set(prompt); time.sleep(0.4)
    D.paste_ctrl_v(); time.sleep(1.2)


def capture_page_text(w, out_path):
    """点击消息区后 Ctrl+A/C 取页面可见文本。"""
    D.activate(w["hwnd"]); time.sleep(0.4)
    D.click(w["rect"][0] + REL_MESSAGE_AREA[0], w["rect"][1] + REL_MESSAGE_AREA[1]); time.sleep(0.5)
    _ctrl_a(); _ctrl_c(); time.sleep(0.8)
    txt = D.clip_get()
    outp = pathlib.Path(out_path); outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(txt, encoding="utf-8")
    return txt


def capture_visible_trace(w, out_path, output_len=0):
    """尝试滚动到顶部并点开「已完成 XmXs」/「深度思考」下的可见深度思考，再 Ctrl+A/C。
    若未命中/没有可展开 trace，返回空串（不把最终 JSON 冒充 visible_trace）。"""
    try:
        D.activate(w["hwnd"]); time.sleep(0.4)
        D.click(w["rect"][0] + REL_MESSAGE_AREA[0], w["rect"][1] + REL_MESSAGE_AREA[1]); time.sleep(0.3)
        # Ctrl+Home 到顶
        D.user32.keybd_event(0x11, 0, 0, 0); time.sleep(0.05); D.key(0x24); D.user32.keybd_event(0x11, 0, 2, 0); time.sleep(0.8)
        D.click(w["rect"][0] + REL_COMPLETED[0], w["rect"][1] + REL_COMPLETED[1]); time.sleep(1.2)
        # 再点「深度思考」行（无工具调用时只有这一块可见思考）
        D.click(w["rect"][0] + 746, w["rect"][1] + 406); time.sleep(1.2)
        _ctrl_a(); _ctrl_c(); time.sleep(0.8)
        txt = D.clip_get()
        # 真正展开过的 trace：有工具续段，或比最终 output 明显更长（单块深度思考）
        expanded = ("继续执行" in txt or "搜索工具" in txt or (output_len > 0 and len(txt) > output_len + 500))
        if expanded and len(txt) > 250:
            outp = pathlib.Path(out_path); outp.parent.mkdir(parents=True, exist_ok=True)
            outp.write_text(txt, encoding="utf-8")
            return txt, True
        return "", False
    except Exception as ex:
        print("capture_visible_trace error", repr(ex), flush=True)
        return "", False


def wait_done(w, max_wait=1800, poll_s=15, out_dir=BATCH):
    out_dir = pathlib.Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time(); last = None
    while time.time() - t0 < max_wait:
        shot = out_dir / "_poll.png"
        D.screenshot(w["hwnd"], shot)
        st, white = button_state(shot)
        last = (st, white)
        print(f"[poll {int(time.time()-t0):4d}s] button={st} white={white}", flush=True)
        if st in ("idle", "unknown") and time.time() - t0 > 8:
            # 按钮可能处于工具调用间/可发送态，必须用页面文本确认「已完成」+完整 JSON 且无进行中标记
            try:
                D.activate(w["hwnd"]); time.sleep(.2)
                D.click(w["rect"][0] + REL_MESSAGE_AREA[0], w["rect"][1] + REL_MESSAGE_AREA[1]); time.sleep(.2)
                _ctrl_a(); _ctrl_c(); time.sleep(.6)
                txt = D.clip_get()
                j, _ = A.extract_json_meta(txt)
                busy = any(m in txt for m in ("深度思考中", "等待模型响应", "已读不回", "已处理 "))
                if isinstance(j, dict) and ("已完成" in txt) and not busy:
                    return True, last
            except Exception as ex:
                print("wait_done text check error", repr(ex), flush=True)
        time.sleep(poll_s)
    return False, last


def append_raw(row, raw_path=RAW):
    raw_path = pathlib.Path(raw_path); raw_path.parent.mkdir(parents=True, exist_ok=True)
    # 幂等：同 id 已存在则先备份并重建（不静默重复）
    existing = []
    if raw_path.exists():
        for l in raw_path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                existing.append(json.loads(l))
    existing_ids = {r.get("id") for r in existing}
    if row.get("id") in existing_ids:
        bak = raw_path.with_suffix(raw_path.suffix + ".bak_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
        bak.write_text(raw_path.read_text(encoding="utf-8"), encoding="utf-8")
        existing = [r for r in existing if r.get("id") != row.get("id")]
    existing.append(row)
    raw_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in existing) + "\n", encoding="utf-8")


def save_capture(item, prompt, man, output_text, task_title, shot_path, visible_text=None, visible_file=None, start_ts=None):
    BATCH.mkdir(parents=True, exist_ok=True)
    out_file = BATCH / (item["id"] + "_output.txt")
    out_file.write_text(output_text, encoding="utf-8")
    row = {
        "id": item["id"], "task_title": task_title, "date": item["date"], "code": item["code"],
        "name": item["name"], "horizon": int(item.get("hd", 20)), "risk_pref": item.get("risk_pref", "中性"),
        "new_task": True, "context_dirty": False, "turn_idx": 1,
        "prompt": prompt, "prompt_sha256": man["prompt_sha256"], "ledger_hash": man["ledger_hash"],
        "output": output_text, "source": "workbuddy_desktop_app",
        "expert": "股票研究专家", "model": "Hy4 flash",
        "screenshot": str(shot_path), "ts": _now(),
        "visible_depth_thinking_sections": None,
        "visible_trace_file": str(visible_file) if visible_file else None,
        "visible_trace_chars": len(visible_text) if visible_text else 0,
        "visible_trace_sha256": _sha(visible_text) if visible_text else "",
        "visible_trace_note": "captured via Ctrl+A/C from WorkBuddy UI; visible process text, not hidden private reasoning; audit/clean before D1 use." if visible_text else "",
        "capture_note": "new clean task; expert=股票研究专家; UI automation script _mc4_wb_desktop_collect.py",
    }
    append_raw(row)
    row_file = BATCH / (item["id"] + "_{}.json".format("row"))
    row_file.write_text(json.dumps(row, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return row


def run_one(item, prompt_file=None, wait=True, max_wait=1800, post_click_visible=False):
    w = D.find_window()[0]
    D.activate(w["hwnd"]); time.sleep(0.4)
    if prompt_file:
        prompt = pathlib.Path(prompt_file).read_text(encoding="utf-8")
        mp = pathlib.Path(str(prompt_file) + ".manifest.json")
        m0 = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
        man = {"id": item["id"], "prompt_sha256": _sha(prompt), "ledger_hash": m0.get("ledger_hash", "") or item.get("ledger_hash", "")}
    else:
        prompt, man = build_prompt_for(item)
    click_new_task(w)
    BATCH.mkdir(parents=True, exist_ok=True)
    pre = BATCH / (item["id"] + "_newtask.png")
    D.screenshot(w["hwnd"], pre)
    sel, g = expert_selected(pre)
    print(f"[{item['id']}] expert_selected={sel} green={g}", flush=True)
    if not sel:
        sel, g = ensure_expert(w, pre)
        print(f"[{item['id']}] after ensure_expert selected={sel} green={g}", flush=True)
    if not sel:
        raise RuntimeError("expert_not_selected: expected 股票研究专家 green chip in new task")
    paste_prompt(w, prompt)
    D.screenshot(w["hwnd"], BATCH / (item["id"] + "_pasted.png"))
    D.press_enter(); time.sleep(4)
    shot_sent = BATCH / (item["id"] + "_sent.png")
    D.screenshot(w["hwnd"], shot_sent)
    if wait:
        ok, last = wait_done(w, max_wait=max_wait, out_dir=BATCH)
        print(f"[{item['id']}] wait_done={ok} {last}", flush=True)
        if not ok:
            raise RuntimeError("wait_done_timeout: " + str(last))
    # final page text (Ctrl+A/C) -- 先取最终答案，避免展开 trace 后混入
    out_file = BATCH / (item["id"] + "_output.txt")
    txt = capture_page_text(w, out_file)
    final_shot = BATCH / (item["id"] + "_final.png")
    D.screenshot(w["hwnd"], final_shot)
    print(f"[{item['id']}] captured chars={len(txt)}", flush=True)
    # 尝试展开可见「深度思考」并单独保存
    vfile = BATCH / (item["id"] + "_visible_trace.txt")
    vtxt, vok = capture_visible_trace(w, vfile, output_len=len(txt))
    row = save_capture(item, prompt, man, txt, "买方投研流程审计", final_shot,
                       visible_text=vtxt if vok else None, visible_file=vfile if vok else None)
    if vok:
        row["visible_depth_thinking_sections"] = vtxt.count("继续执行")
        # 更新 raw 中的 sections 字段
        rows = []
        for l in RAW.read_text(encoding="utf-8").splitlines():
            if l.strip():
                rr = json.loads(l)
                if rr.get("id") == item["id"]:
                    rr = row
                rows.append(rr)
        RAW.write_text("\n".join(json.dumps(rr, ensure_ascii=False) for rr in rows) + "\n", encoding="utf-8")
    aud = A.audit_row(row, prompt=prompt)
    print(f"[{item['id']}] visible={vok} chars={len(vtxt)} audit={aud}", flush=True)
    return row, aud


def selftest():
    # 1) prompt build markers
    p, led = P.build_prompt("平安银行", "000001", "2024-06-14", 20)
    ok_p = ("E001" in p) and ("conflicts" in p) and ("tool_call_log" in p) and len(led["ledger"]) > 0
    # 2) expert chip classifier: known selected vs unselected screenshot
    sel_ok = True; sel_detail = {}
    for fn in ["_wb_newtask_after_expert.png", "_wb_newtask_test3.png"]:
        fp = T / fn
        if fp.exists():
            s, g = expert_selected(fp)
            sel_detail[fn] = (s, g)
            if fn == "_wb_newtask_after_expert.png" and not s: sel_ok = False
            if fn == "_wb_newtask_test3.png" and s: sel_ok = False
    # 3) button classifier: generating vs idle
    btn_ok = True; btn_detail = {}
    fb = T / "_wb_desktop_batch" / "wbdesk_batch_000001_2024-06-14_final.png"
    if fb.exists():
        st, wv = button_state(fb)
        btn_detail[fb.name] = (st, wv)
        if st != "idle": btn_ok = False
    for fn, want in [("_wb_batch1_sent_5s.png", "generating")]:
        fp = T / fn
        if fp.exists():
            st, wv = button_state(fp)
            btn_detail[fn] = (st, wv)
            if st != want: btn_ok = False
    ok = ok_p and sel_ok and btn_ok
    print("WB_COLLECT_SELFTEST", "PASS" if ok else "FAIL", {"prompt": ok_p, "expert": sel_detail, "button": btn_detail})
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--build-only", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--run-one", action="store_true")
    ap.add_argument("--capture-only", action="store_true")
    ap.add_argument("--id", default="")
    ap.add_argument("--prompt-file", default="")
    ap.add_argument("--items-json", default="")
    ap.add_argument("--max-wait", type=int, default=1800)
    a = ap.parse_args()
    if a.selftest: return selftest()
    items = DEFAULT_ITEMS
    if a.items_json:
        items = json.loads(pathlib.Path(a.items_json).read_text(encoding="utf-8"))
    if a.build_only:
        for it in items:
            _, man = build_prompt_for(it)
            print("BUILT", man)
        return 0
    if a.capture_only:
        # attach to currently open completed task without clicking new task
        w = D.find_window()[0]
        item = next((x for x in items if x["id"] == a.id), {"id": a.id, "name": "", "code": "", "date": "", "hd": 20})
        prompt = pathlib.Path(a.prompt_file).read_text(encoding="utf-8") if a.prompt_file else ""
        out_file = BATCH / (item["id"] + "_output.txt")
        txt = capture_page_text(w, out_file)
        final_shot = BATCH / (item["id"] + "_final.png")
        D.screenshot(w["hwnd"], final_shot)
        m0 = {}
        if a.prompt_file:
            mp = pathlib.Path(str(a.prompt_file) + ".manifest.json")
            if mp.exists():
                m0 = json.loads(mp.read_text(encoding="utf-8"))
        man = {"id": item["id"], "prompt_sha256": _sha(prompt), "ledger_hash": m0.get("ledger_hash", "") or item.get("ledger_hash", "")}
        row = save_capture(item, prompt, man, txt, item.get("name", "") and "买方投研流程审计", final_shot)
        print("CAPTURED", item["id"], len(txt), A.audit_row(row, prompt=prompt))
        return 0
    if a.run_one:
        item = next((x for x in items if x["id"] == a.id), None)
        if not item: ap.error("--id not found in items")
        run_one(item, prompt_file=a.prompt_file or None, wait=True, max_wait=a.max_wait)
        return 0
    if a.run:
        for it in items:
            # 幂等跳过已有 raw 记录（除显式 --id）
            if a.id and it["id"] != a.id: continue
            if not a.id and RAW.exists():
                ids = set()
                for l in RAW.read_text(encoding="utf-8").splitlines():
                    if l.strip():
                        try: ids.add(json.loads(l).get("id"))
                        except Exception: pass
                if it["id"] in ids:
                    print("SKIP existing", it["id"]); continue
            run_one(it, max_wait=a.max_wait)
        return 0
    ap.error("no mode selected")


if __name__ == "__main__":
    raise SystemExit(main())
