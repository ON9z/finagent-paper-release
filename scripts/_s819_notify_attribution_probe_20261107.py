#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""W26 —— 让 `notify._post` 的失败可归因（腿名 + 主机名 + HTTP 码 + 响应体前 200 字）。

背景（账本 `W26`）：`src/utils/notify.py` 的 `_post` 失败时只写 `logger.warning("推送失败: %s", e)`
—— 一行「HTTP Error 400」**看不出是哪条腿**。2026-09-24 那次 400 到底是飞书 / 钉钉 / 企微 / Server酱
里的哪一条，至今不可考（盘上运行期 `.log` 含「空 webhook」= 0 条）。

⛔⛔ **本件要证明的第一件事，是「最容易想到的那个修法」是错的**
  `notify.py` 的 ServerChan 腿把 **SendKey 直接拼在 URL 的 path 里**
  （`https://sctapi.ftqq.com/{sendkey}.send`）⇒ 「把 URL 打进日志」= **把凭据写进日志**。
  所以补丁只记 `urlsplit(url).netloc`（主机名）+ 腿名，⛔ 不记 path。

判据（**双向**，⛔ 单向断言对「放松」方向失明）：
  A. 被测那份（LIVE）喂一个 HTTP 400 → 日志必须含 腿名 / 主机名 / `400` / 响应体字样
  B. **去补丁**的那份（BAD，由本件从 LIVE 反推出来）喂同一个 400
     → 日志**不含**腿名与主机名 ⇒ 证明 A 不是在测恒真的东西
  C. 两条腿（serverchan + feishu_webhook）各出一行，且能区分
  D. 任何一次输出里都**不得**出现完整 SendKey（凭据面红线）

用法：
    python -X utf8 scripts/_s819_notify_attribution_probe_20261107.py --selftest   # 只测，不写盘
    python -X utf8 scripts/_s819_notify_attribution_probe_20261107.py --apply      # 落补丁（先备份+编译检查）
"""
from __future__ import annotations

import argparse
import importlib
import io
import logging
import shutil
import sys
import tempfile
import types
import urllib.error
import urllib.parse
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "utils" / "notify.py"

# ---------------------------------------------------------------- 补丁正文
OLD_IMPORT = "import urllib.request\n"
NEW_IMPORT = "import urllib.error\nimport urllib.request\nfrom urllib.parse import urlsplit\n"

OLD_POST = '''    @staticmethod
    def _post(url: str, body: dict) -> None:
        req = urllib.request.Request(
            url, data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                resp.read()
        except Exception as e:
            logger.warning("推送失败: %s", e)
'''

NEW_POST = '''    @staticmethod
    def _post(url: str, body: dict, leg: str = "?") -> None:
        req = urllib.request.Request(
            url, data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        # ⛔ 只记 netloc，⛔ 不记 path —— ServerChan 的 SendKey 就在 path 里
        host = urlsplit(url).netloc or "?"
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            try:
                detail = e.read()[:200].decode("utf-8", "replace")
            except Exception:
                detail = ""
            logger.warning("推送失败 leg=%s host=%s http=%s body=%s", leg, host, e.code, detail)
        except Exception as e:
            logger.warning("推送失败 leg=%s host=%s err=%s: %s", leg, host, type(e).__name__, e)
'''

CALLSITES = [
    # (原始, 打补丁后)
    ('''            self._post(self.dingtalk, {
                "msgtype": "markdown",
                "markdown": {"title": title, "text": text},
                "at": {"isAtAll": False},
            })''',
     '''            self._post(self.dingtalk, {
                "msgtype": "markdown",
                "markdown": {"title": title, "text": text},
                "at": {"isAtAll": False},
            }, leg="dingtalk")'''),
    ('''            self._post(self.feishu, {
                "msg_type": "text",
                "content": {"text": f"{title}\\n{text}"},
            })''',
     '''            self._post(self.feishu, {
                "msg_type": "text",
                "content": {"text": f"{title}\\n{text}"},
            }, leg="feishu_webhook")'''),
    ('''            self._post(self.wecom, {
                "msgtype": "markdown",
                "markdown": {"content": f"## {title}\\n{text}"},
            })''',
     '''            self._post(self.wecom, {
                "msgtype": "markdown",
                "markdown": {"content": f"## {title}\\n{text}"},
            }, leg="wecom")'''),
    ('''            self._post(
                f"https://sctapi.ftqq.com/{self.serverchan}.send",
                {"title": title, "desp": text},
            )''',
     '''            self._post(
                f"https://sctapi.ftqq.com/{self.serverchan}.send",
                {"title": title, "desp": text},
                leg="serverchan",
            )'''),
]

SENDKEY_PROBE = "SCTKEY_DO_NOT_LOG_0123456789abcdef"
MARKER = "leg=%s host=%s http=%s"


def _sub1(text: str, old: str, new: str, what: str) -> str:
    n = text.count(old)
    if n != 1:
        raise SystemExit("⛔ %s 锚点命中 %d 次（要求 1）：%r" % (what, n, old.splitlines()[0][:60]))
    return text.replace(old, new)


def apply_patch(text: str) -> str:
    text = _sub1(text, OLD_IMPORT, NEW_IMPORT, "import 块")
    text = _sub1(text, OLD_POST, NEW_POST, "_post 函数")
    for old, new in CALLSITES:
        text = _sub1(text, old, new, "调用点")
    return text


def revert_patch(text: str) -> str:
    """把已经打过补丁的源码反推回补丁前 —— 用来造那条**已知会红**的样本。"""
    text = _sub1(text, NEW_IMPORT, OLD_IMPORT, "import 块(反)")
    text = _sub1(text, NEW_POST, OLD_POST, "_post 函数(反)")
    for old, new in CALLSITES:
        text = _sub1(text, new, old, "调用点(反)")
    return text


def is_patched(text: str) -> bool:
    return MARKER in text and "leg=\"serverchan\"" in text


# ---------------------------------------------------------------- 跑一份变体
def run_variant(src_text: str, tag: str) -> list[str]:
    tmp = Path(tempfile.mkdtemp(prefix="s819_"))
    try:
        (tmp / "notify_probe.py").write_text(src_text, encoding="utf-8")
        if str(tmp) not in sys.path:
            sys.path.insert(0, str(tmp))
        sys.modules.pop("notify_probe", None)
        # 隔离：notify 只依赖 src.utils.logging_config.get_logger；本机 3.14 无 structlog
        if "src.utils.logging_config" not in sys.modules:
            stub = types.ModuleType("src.utils.logging_config")
            stub.get_logger = lambda name=None: logging.getLogger(name or "probe")
            sys.modules["src.utils.logging_config"] = stub
            for pkg in ("src", "src.utils"):
                if pkg not in sys.modules:
                    m = types.ModuleType(pkg)
                    m.__path__ = []
                    sys.modules[pkg] = m

        mod = importlib.import_module("notify_probe")

        class _H(io.StringIO):
            pass

        buf = _H()
        for h in list(mod.logger.handlers):
            mod.logger.removeHandler(h)
        sh = logging.StreamHandler(buf)
        sh.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        mod.logger.addHandler(sh)
        mod.logger.setLevel(logging.DEBUG)
        mod.logger.propagate = False

        def fake_urlopen(req, timeout=5):
            body = b'{"code":400,"msg":"empty webhook url"}'
            raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(body))

        mod.urllib.request.urlopen = fake_urlopen

        n = mod.Notifier.__new__(mod.Notifier)
        n.dingtalk = n.feishu = n.wecom = ""
        n.feishu_app_id = n.feishu_app_secret = n.feishu_mobile = ""
        n.serverchan = SENDKEY_PROBE
        n.send("探针标题", "探针正文")

        kwargs = {"leg": "feishu_webhook"} if is_patched(src_text) else {}
        mod.Notifier._post("https://open.feishu.cn/open-apis/bot/v2/hook/abc", {},
                           **kwargs)
        return [ln for ln in buf.getvalue().splitlines() if "推送失败" in ln]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- 判据
def judge(lines: list[str], must_have_leg: bool) -> list[tuple[str, bool, str]]:
    blob = "\n".join(lines)
    chk = [
        ("行数 = 2", len(lines) == 2, "got %d" % len(lines)),
        ("含 http=400", all("400" in ln for ln in lines) if lines else False, ""),
        ("日志里【不】出现完整 SendKey", SENDKEY_PROBE not in blob, ""),
    ]
    if must_have_leg:
        chk += [
            ("含响应体字样 webhook", "webhook" in blob, ""),
            ("leg=serverchan 出现", "leg=serverchan" in blob, ""),
            ("leg=feishu_webhook 出现", "leg=feishu_webhook" in blob, ""),
            ("主机名 sctapi.ftqq.com 出现", "sctapi.ftqq.com" in blob, ""),
        ]
    else:
        chk += [
            ("【无】响应体字样", "webhook" not in blob, ""),
            ("【无】leg=", "leg=" not in blob, ""),
            ("【无】主机名", "sctapi.ftqq.com" not in blob, ""),
        ]
    return chk


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if not (a.selftest or a.apply):
        ap.error("要么 --selftest，要么 --apply")

    live = SRC.read_text(encoding="utf-8")
    already = is_patched(live)

    if a.apply:
        if already:
            print("ℹ 源码里补丁已在（幂等）—— 跳过写入")
        else:
            patched = apply_patch(live)
            compile(patched, str(SRC), "exec")      # ⛔ 先编译检查，再落盘
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            bak = ROOT / "logs" / "tmp" / ("notify.py.bak-%s" % ts)
            shutil.copy2(SRC, bak)
            SRC.write_text(patched, encoding="utf-8")
            print("✅ 已写入 %s（备份 %s）" % (SRC, bak))
            live = patched
        # 落盘后立刻从**盘上真实模块**验一遍（⛔ 不是在内存里的字符串）
        probe = ROOT / "src" / "utils" / "notify.py"
        code = compile(probe.read_text(encoding="utf-8"), str(probe), "exec")
        print("✅ 盘上文件可编译（%d 字节字节码）" % len(code.co_consts))

    live_text = live if already or a.apply else apply_patch(live)
    bad_text = revert_patch(live_text)

    print("=" * 78)
    print("W26 归因探针 · 被测份 patched=%s · 已知坏样本 patched=False" % is_patched(live_text))
    print("=" * 78)

    print("\n[A] 被测份（应当可归因）：")
    la = run_variant(live_text, "live")
    for ln in la:
        print("   ", ln)
    ca = judge(la, must_have_leg=True)

    print("\n[B] 去补丁的已知坏样本（必须不可归因）：")
    lb = run_variant(bad_text, "bad")
    for ln in lb:
        print("   ", ln)
    cb = judge(lb, must_have_leg=False)

    print("\n" + "-" * 78)
    bad = 0
    for group, name, checks in (("A", "被测份", ca), ("B", "已知坏样本", cb)):
        for nm, ok, extra in checks:
            print(("  PASS  " if ok else "  FAIL  ") + "[%s] %s%s"
                  % (group, nm, ("   " + extra) if extra else ""))
            if not ok:
                bad += 1
    print("-" * 78)
    if bad:
        print("❌ %d 条红" % bad)
        return 1
    print("✅ 全绿 —— A 能归因、B 不能 ⇒ 判据双向有效")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
