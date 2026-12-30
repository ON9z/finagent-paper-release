# -*- coding: utf-8 -*-
"""许愿式编程（vibe coding）最小可执行评测器。

- 输入：单个 HTML/应用目录（index.html）+ 任务 JSON（来自 specs.jsonl）。
- 执行：本地静态 HTTP 服务 + Playwright Chromium 无头浏览器跑用户级步骤；
  捕获 console error / pageerror；所有 check 通过且无页面错误 = Pass@1。
- 自测：--selftest 用 fixtures/good.html（必过）与 fixtures/bad.html（必红）双向验证。

用法:
  python -X utf8 research/vibe_coding/eval_vibe.py --selftest
  python -X utf8 research/vibe_coding/eval_vibe.py --task todo_basic --app path/to/index.html --out result.json
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import pathlib
import shutil
import socketserver
import tempfile
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
SPECS = HERE / "specs.jsonl"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):  # noqa: D401
        pass


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_server(directory: pathlib.Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, port


def load_task(task_id: str) -> dict:
    for line in SPECS.read_text(encoding="utf-8").splitlines():
        if line.strip():
            t = json.loads(line)
            if t.get("id") == task_id:
                return t
    raise KeyError(task_id)


def _locator(page, loc: dict):
    by = loc.get("by")
    val = loc.get("value")
    if by == "testid":
        return page.get_by_test_id(str(val))
    if by == "placeholder":
        return page.get_by_placeholder(str(val))
    if by == "label":
        return page.get_by_label(str(val))
    if by == "text":
        return page.get_by_text(str(val), exact=bool(loc.get("exact", False)))
    if by == "role":
        return page.get_by_role(loc.get("role", "button"), name=loc.get("name"))
    if by == "css":
        return page.locator(str(val))
    raise ValueError(f"unknown locator by={by}")


def _wait_text(page, text: str, visible: bool = True, timeout_ms: int = 3000):
    deadline = time.time() + timeout_ms / 1000.0
    loc = page.get_by_text(text, exact=False)
    while time.time() < deadline:
        try:
            n = loc.count()
            vis = any(loc.nth(i).is_visible() for i in range(min(n, 40)))
            if (vis and visible) or ((not vis) and (not visible)):
                return True
        except Exception:
            pass
        page.wait_for_timeout(100)
    return False


def _run_step(page, step: dict, timeout_ms: int = 3000) -> tuple[bool, str]:
    op = step.get("op")
    try:
        if op == "fill":
            _locator(page, step["locator"]).first.fill(str(step["value"]), timeout=timeout_ms)
        elif op == "click":
            loc = _locator(page, step["locator"])
            if "nth" in step:
                loc.nth(int(step["nth"])).click(timeout=timeout_ms)
            else:
                loc.first.click(timeout=timeout_ms)
        elif op == "press":
            loc = _locator(page, step["locator"])
            loc.first.press(str(step.get("key", "Enter")), timeout=timeout_ms)
        elif op == "reload":
            page.reload(wait_until="load", timeout=timeout_ms)
            page.wait_for_timeout(150)
        elif op == "wait_ms":
            page.wait_for_timeout(int(step.get("ms", 200)))
        elif op == "expect_text":
            text = str(step["text"])
            want_visible = bool(step.get("visible", True))
            if not _wait_text(page, text, visible=want_visible, timeout_ms=timeout_ms):
                return False, f"expect_text({text!r}, visible={want_visible}) failed"
        elif op == "expect_selector":
            sel = str(step["selector"])
            text = str(step.get("text", ""))
            deadline = time.time() + timeout_ms / 1000.0
            ok = False
            while time.time() < deadline:
                try:
                    loc = page.locator(sel)
                    n = loc.count()
                    for i in range(min(n, 20)):
                        el = loc.nth(i)
                        if el.is_visible() and (not text or text in (el.inner_text() or "")):
                            ok = True
                            break
                except Exception:
                    pass
                if ok:
                    break
                page.wait_for_timeout(100)
            if not ok:
                return False, f"expect_selector({sel!r}, text={text!r}) failed"
        elif op == "expect_css_count":
            sel = str(step["selector"])
            mn = int(step.get("min", 1))
            deadline = time.time() + timeout_ms / 1000.0
            ok = False
            while time.time() < deadline:
                try:
                    if page.locator(sel).count() >= mn:
                        ok = True
                        break
                except Exception:
                    pass
                page.wait_for_timeout(100)
            if not ok:
                return False, f"expect_css_count({sel!r}, min={mn}) failed"
        else:
            return False, f"unknown op={op}"
        return True, ""
    except Exception as e:  # noqa: BLE001
        return False, f"{op}: {type(e).__name__}: {str(e)[:160]}"


def run_task(app_path: pathlib.Path, task: dict, timeout_ms: int = 3000,
             headless: bool = True) -> dict:
    from playwright.sync_api import sync_playwright

    app_path = app_path.resolve()
    if app_path.is_dir():
        app_dir, page_file = app_path, "index.html"
    else:
        app_dir, page_file = app_path.parent, app_path.name
    srv, port = start_server(app_dir)
    url = f"http://127.0.0.1:{port}/{page_file}"
    console_errors, page_errors = [], []
    checks_out = []
    t0 = time.time()
    passed = False
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            page = browser.new_page(viewport={"width": 1100, "height": 800})
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" and "favicon.ico" not in m.text else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.goto(url, wait_until="load", timeout=10000)
            page.wait_for_timeout(150)
            all_ok = True
            for ci, chk in enumerate(task.get("checks", [])):
                if ci > 0:
                    # 每条 check 独立起始状态：清 localStorage 后重载，避免上一 check 残留
                    page.goto(url, wait_until="load", timeout=10000)
                    try:
                        page.evaluate("() => { try { localStorage.clear(); sessionStorage.clear(); } catch (e) {} }")
                    except Exception:
                        pass
                    page.reload(wait_until="load", timeout=10000)
                    page.wait_for_timeout(150)
                c_ok, reasons = True, []
                for st in chk.get("steps", []):
                    ok, why = _run_step(page, st, timeout_ms=timeout_ms)
                    if not ok:
                        c_ok = False
                        reasons.append(why)
                        break
                checks_out.append({"name": chk.get("name"), "pass": c_ok, "reasons": reasons})
                all_ok = all_ok and c_ok
            passed = bool(all_ok and not page_errors and not console_errors)
            browser.close()
    except Exception as e:  # noqa: BLE001
        page_errors.append(f"harness: {type(e).__name__}: {str(e)[:200]}")
        passed = False
    finally:
        srv.shutdown()
        srv.server_close()
    return {
        "task_id": task.get("id"), "app": str(app_path), "pass": passed,
        "checks": checks_out, "console_errors": console_errors,
        "page_errors": page_errors, "elapsed_s": round(time.time() - t0, 2),
    }


def selftest() -> int:
    task = {
        "id": "selftest_todo", "checks": [{
            "name": "add", "steps": [
                {"op": "fill", "locator": {"by": "placeholder", "value": "新的待办"}, "value": "买牛奶"},
                {"op": "click", "locator": {"by": "role", "role": "button", "name": "添加"}},
                {"op": "expect_text", "text": "买牛奶"},
            ]}]}
    with tempfile.TemporaryDirectory(prefix="vibe_selftest_") as td:
        d = pathlib.Path(td)
        good_dir, bad_dir = d / "good", d / "bad"
        good_dir.mkdir(); bad_dir.mkdir()
        shutil.copy2(HERE / "fixtures/good.html", good_dir / "index.html")
        shutil.copy2(HERE / "fixtures/bad.html", bad_dir / "index.html")
        rg = run_task(good_dir, task, timeout_ms=1500)
        rb = run_task(bad_dir, task, timeout_ms=1500)
    ok = bool(rg["pass"] is True and rb["pass"] is False and (rb["page_errors"] or rb["console_errors"] or not all(c["pass"] for c in rb["checks"])))
    print("VIBE_EVAL_SELFTEST", "PASS" if ok else "FAIL",
          json.dumps({"good_pass": rg["pass"], "bad_pass": rb["pass"],
                      "bad_errors": rb["page_errors"][:1] + rb["console_errors"][:1],
                      "bad_checks": rb["checks"]}, ensure_ascii=False))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--task", default="")
    ap.add_argument("--app", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--timeout-ms", type=int, default=3000)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.task or not a.app:
        ap.print_help()
        return 2
    task = load_task(a.task)
    res = run_task(pathlib.Path(a.app), task, timeout_ms=a.timeout_ms)
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    print(txt)
    if a.out:
        pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.out).write_text(txt, encoding="utf-8")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
