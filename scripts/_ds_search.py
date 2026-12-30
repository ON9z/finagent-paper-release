# -*- coding: utf-8 -*-
"""DeepSeek Search / Fetch 客户端（用户 2026-10-18 点名：外部文献腿走这里）。

文档：https://api-docs.deepseek.com/zh-cn/guides/search/
  POST https://api.deepseek.com/v1/tools/search   {"query","count","need_content","ori_question"}
  POST https://api.deepseek.com/v1/tools/fetch    {"url"}

⛔ 只打 key 长度，⛔ 不打值；⛔ 不写生产库；只读。

用法：
  python -X utf8 scripts/_ds_search.py --query "..." [--count 10] [--content] [--out FILE]
  python -X utf8 scripts/_ds_search.py --fetch https://example.com [--out FILE]
  python -X utf8 scripts/_ds_search.py --smoke
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://api.deepseek.com"
KEY_ENV = "DEEPSEEK_API_KEY"


def _env_files() -> list[pathlib.Path]:
    """凭据文件候选，**按优先级**。

    ⚠ 2026-11-05 订正：W10 把 `.env` 从仓库根迁到 `%LOCALAPPDATA%/FinAgent/secrets`
    （`src/utils/env_boot.secrets_dir()`），而本脚本当时仍 hard-read `ROOT/.env`
    ⇒ 迁移后它**必然拿到空 key**，且失败是静默的（只在 stderr 说「未找到」）。
    这正是 `tests/test_env_file_is_durable.py` 的 `_KNOWN` 扫描域（`src/`）**覆盖不到**的读者。
    ⇒ 现在：环境变量 > secrets 目录（`.env` 后 `.env.local`）> 仓库根（旧路径，只作兜底）。
    """
    out: list[pathlib.Path] = []
    try:
        import sys
        sys.path.insert(0, str(ROOT))
        from src.utils.env_boot import secrets_dir
        d = pathlib.Path(secrets_dir())
        out += [d / ".env", d / ".env.local"]
    except Exception:
        pass
    out.append(ROOT / ".env")
    return out


def _key(env: str = KEY_ENV) -> str:
    import os
    v = os.environ.get(env)
    if v:
        return v.strip()
    for p in _env_files():
        if not p.is_file():
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^\s*%s\s*=\s*(.+?)\s*$" % re.escape(env), txt, re.M)
        if m:
            return m.group(1).strip().strip('"').strip("'")
    return ""


def _post(path: str, payload: dict, key: str, timeout: int = 120) -> tuple[int, dict]:
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:2000]
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, {"error": {"message": body}}


def search(query: str, count: int, need_content: bool, ori_question: str | None) -> tuple[int, dict]:
    payload = {"query": query, "count": count, "need_content": need_content}
    if ori_question:
        payload["ori_question"] = ori_question
    return _post("/v1/tools/search", payload, _key())


def fetch(url: str) -> tuple[int, dict]:
    return _post("/v1/tools/fetch", {"url": url}, _key())


def render_search(d: dict) -> str:
    rows = d.get("results") or []
    out = [f"# DeepSeek Search — {len(rows)} results"]
    for i, r in enumerate(rows, 1):
        out.append(f"\n## [{i}] {r.get('title')}")
        out.append(f"- url: {r.get('url')}")
        out.append(f"- site: {r.get('site_name')} · date: {r.get('date')} "
                   f"· rerank: {r.get('rerank_score')} · authority: {r.get('authority')}")
        if r.get("summary"):
            out.append(f"- summary: {r['summary']}")
        if r.get("snippet") and not r.get("summary"):
            out.append(f"- snippet: {r['snippet']}")
        if r.get("content"):
            out.append(f"\n```\n{r['content'][:4000]}\n```")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--query")
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--content", action="store_true", help="need_content=true（更贵但带正文）")
    ap.add_argument("--ori-question", default=None)
    ap.add_argument("--fetch", dest="fetch_url")
    ap.add_argument("--out", default=None)
    ap.add_argument("--json", action="store_true", help="原样打印 JSON，不渲染 markdown")
    ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()

    k = _key()
    if not k:
        print(f"⛔ {KEY_ENV} 未在 .env 找到（⛔ 不打印值）", file=sys.stderr)
        return 2
    print(f"[auth] {KEY_ENV} len={len(k)}（⛔ 不打值）", file=sys.stderr)

    if a.smoke:
        code, d = search("DeepSeek API", 1, False, None)
        ok = code == 200 and bool(d.get("results"))
        print(f"[smoke] HTTP {code} · results={len(d.get('results') or [])} ⇒ "
              f"{'OK' if ok else 'FAIL ' + json.dumps(d, ensure_ascii=False)[:400]}")
        return 0 if ok else 1

    if a.fetch_url:
        code, d = fetch(a.fetch_url)
    elif a.query:
        code, d = search(a.query, a.count, a.content, a.ori_question)
    else:
        ap.error("需要 --query 或 --fetch 或 --smoke")
        return 2

    if a.json:
        text = json.dumps(d, ensure_ascii=False, indent=2)
    elif a.fetch_url:
        text = (f"# {d.get('title', '')}\n\n{d.get('content', '')}" if code == 200
                else f"HTTP {code}\n{json.dumps(d, ensure_ascii=False, indent=2)}")
    elif code == 200:
        text = render_search(d)
    else:
        text = f"HTTP {code}\n{json.dumps(d, ensure_ascii=False, indent=2)}"
    if a.out:
        p = pathlib.Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"[out] {p}  {len(text.encode('utf-8'))} B  HTTP {code}", file=sys.stderr)
    else:
        print(text)
    return 0 if code == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
