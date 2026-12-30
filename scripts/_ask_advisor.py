# -*- coding: utf-8 -*-
"""外部顾问路由（用户 2026-10-13「更新外部顾问」）—— 按【域】选顾问。

域 → 顾问（⭐ 逐字来自用户）：
  1. trading        交易实战                                  → Qwen
  2. research       金融专业分析、投研                        → DeepSeek
  3. valuation      估值建模、财务分析、金融长文本、深度研报  → Kimi
  4. financial_data 金融垂直增强                              → 妙想 mcp（⚠ 走 MCP 工具，⛔ 非本脚本）
  5. other          其余问题（默认兜底）                      → DeepSeek

用法：
  python -X utf8 scripts/_ask_advisor.py --domain research --prompt-file Q.txt --out A.md
  python -X utf8 scripts/_ask_advisor.py --domain trading  --prompt "一句话问题" --out A.md
  python -X utf8 scripts/_ask_advisor.py --smoke qwen|deepseek|kimi   # 连通性自检（⛔ 不打凭据）
⛔ 只打 key 长度，⛔ 不打值；⛔ 不写生产库。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import urllib.request
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
sys.path.insert(0, str(ROOT / "evals"))          # ⭐ 共用静默时段判据（⛔ 不在这里再写一份时钟）
from _quiet_hours import gate                    # noqa: E402

# 域 → (provider, model, api_base, key_env)
ROUTES: dict[str, tuple[str, str, str, str]] = {
    "trading":        ("qwen",           "qwen-max",           "https://dashscope.aliyuncs.com/compatible-mode/v1", "QWEN_API_KEY"),
    "research":       ("deepseek",       "deepseek-v4-flash",  "https://api.deepseek.com",                          "DEEPSEEK_API_KEY"),
    "valuation":      ("kimi",           "moonshot-v1-128k",   "https://api.moonshot.cn/v1",                        "MOONSHOT_API_KEY"),
    "financial_data": ("miaoxiang_mcp",  "",                   "",                                                  ""),   # ⛔ 走 MCP 工具
    "other":          ("deepseek",       "deepseek-v4-flash",  "https://api.deepseek.com",                          "DEEPSEEK_API_KEY"),
}


def resolve(domain: str) -> tuple[str, str, str, str]:
    return ROUTES.get(domain, ROUTES["other"])


# provider → 网页驱动站点名（`scripts/_ask_advisor_web.py --site`）。
# 用户 2026-10-13 授权「网页会话驱动」⇒ qwen/kimi 走 web（其 API key 缺/被拒）。
WEB_SITES = {"qwen": "qwen", "kimi": "kimi"}


def _key(env: str) -> str:
    if not env or not ENV.exists():
        return ""
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*%s\s*=\s*(.+?)\s*$" % re.escape(env), txt, re.M)
    return (m.group(1).strip().strip('"').strip("'") if m else "")


def _call(provider: str, model: str, base: str, key: str, prompt: str, max_tokens: int) -> tuple[str, str]:
    """→ (content, finish_reason)。"""
    req = urllib.request.Request(
        base.rstrip("/") + "/chat/completions",
        data=json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    content = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    if rc and not content:
        content = rc
    return content, str(ch.get("finish_reason"))


def smoke(provider: str) -> int:
    dom = {p: d for d, (p, *_ ) in ROUTES.items()}
    domain = {"qwen": "trading", "deepseek": "research", "kimi": "valuation"}[provider]
    prov, model, base, env = resolve(domain)
    if prov == "miaoxiang_mcp":
        print(f"⛔ {provider} 走 MCP 工具（mcp__mx-ds-mcp__*），⛔ 非本脚本"); return 3
    k = _key(env)
    print(f"[smoke] domain={domain} provider={prov} model={model} key_env={env} key_len={len(k)}")
    if not k:
        print(f"⛔ {env} 未配置 ⇒ {prov} 不可用"); return 1
    try:
        c, fin = _call(prov, model, base, k, "请只回复两个字：通了", 16)
    except Exception as e:  # noqa: BLE001
        print(f"⛔ {prov} 调用失败：{type(e).__name__}: {str(e)[:200]}"); return 2
    print(f"✅ {prov} 通 · finish={fin} · 前60字={c[:60]!r}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", default="other")
    ap.add_argument("--prompt")
    ap.add_argument("--prompt-file")
    ap.add_argument("--out")
    ap.add_argument("--max-tokens", type=int, default=32000, dest="max_tokens")
    ap.add_argument("--model", help="覆盖域默认模型")
    ap.add_argument("--base", help="覆盖域默认 api_base（探端点用）")
    ap.add_argument("--transport", choices=["auto", "api", "web"], default="auto",
                    help="auto= qwen/kimi 走网页会话·其余走 API；api=强制走 API")
    ap.add_argument("--check", action="store_true", help="只查网页站点登录态（不发消息）")
    ap.add_argument("--smoke", choices=["qwen", "deepseek", "kimi"])
    ap.add_argument("--allow-peak", action="store_true",
                    help="确需在峰时跑时放行（2026-10-23 加，见 evals/_quiet_hours.py）")
    a = ap.parse_args()
    if a.smoke:
        return smoke(a.smoke)

    prov, model, base, env = resolve(a.domain)

    # 网页会话驱动（用户 2026-10-13 授权）：qwen/kimi 无有效 key ⇒ 走 $B 驱动【已登录】网页
    if prov in WEB_SITES and a.transport != "api":
        cmd = [sys.executable, "-X", "utf8",
               str(pathlib.Path(__file__).resolve().parent / "_ask_advisor_web.py"),
               "--site", WEB_SITES[prov]]
        if a.check:
            cmd.append("--check")
        else:
            if a.prompt_file:
                cmd += ["--prompt-file", a.prompt_file]
            elif a.prompt:
                cmd += ["--prompt", a.prompt]
            else:
                print("⛔ 缺 --prompt / --prompt-file"); return 3
            if a.out:
                cmd += ["--out", a.out]
        return subprocess.call(cmd)

    model = a.model or model
    base = a.base or base
    if prov == "miaoxiang_mcp":
        print("⛔ 金融垂直增强 ⇒ 用妙想 MCP 工具 mcp__mx-ds-mcp__*（⛔ 不经本脚本）"); return 3
    prompt = a.prompt
    if a.prompt_file:
        prompt = pathlib.Path(a.prompt_file).read_text(encoding="utf-8")
    if not prompt:
        print("⛔ 缺 --prompt / --prompt-file"); return 3
    k = _key(env)
    print(f"domain={a.domain} provider={prov} model={model} key_env={env} key_len={len(k)}")
    if not k:
        print(f"⛔ {env} 未配置 ⇒ {prov} 不可用"); return 1
    # ⭐ 静默时段闸（只拦**计费 API** 这条路；网页会话驱动不计费 ⇒ 不拦，见上面的 WEB_SITES 分支）
    rc = gate(a.allow_peak, 1, who="_ask_advisor(%s/%s)" % (a.domain, prov))
    if rc is not None:
        return rc
    try:
        c, fin = _call(prov, model, base, k, prompt, a.max_tokens)
    except Exception as e:  # noqa: BLE001
        print(f"⛔ {prov} 调用失败：{type(e).__name__}: {str(e)[:200]}"); return 2
    if not c or fin == "length":
        print(f"⛔ 空响应/截断（finish={fin}）⇒ 不落盘"); print(c[:400]); return 2
    if a.out:
        p = pathlib.Path(a.out); p.parent.mkdir(parents=True, exist_ok=True)
        lines = "\n".join("> " + l for l in prompt.strip().splitlines())
        p.write_text(
            f"# 外部顾问答复 · domain={a.domain} · provider={prov} · model={model} · {datetime.now().strftime('%Y-%m-%d')}\n\n"
            "> ⚠ 触发：外部顾问咨询（五步流程第 4 步）。⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
            "## 我的提问（全文）\n\n" + lines + "\n\n---\n\n## 顾问答复\n\n" + c + "\n",
            encoding="utf-8")
        print("wrote", p)
    else:
        print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
