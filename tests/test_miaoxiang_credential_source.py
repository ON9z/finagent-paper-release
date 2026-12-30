"""妙想凭据来源 = `.env` 的 `EM_API_KEY`（⛔ 不是 `~/.claude.json`）。

⭐ 2026-10-16（用户逐字采纳「切断交易路径对 `~/.claude.json` 的依赖」）新建。
本文件锁的是**行为变了没有**，⛔ 不是「源码里有没有那行字」。两个方向都断言：
  ① 给了 `EM_API_KEY` ⇒ `available` 为真（正向）
  ② 给了 `~/.claude.json` 而**没给** `EM_API_KEY` ⇒ `available` 为假
     ⭐ **反向**：这一条在改动**之前**会是真的 ⇒ **它就是「切断」的判据本身**
        （准则 05：单向断言对「放松」方向失明）。
⛔ 全程不联网（只构造客户端，不调 `_post`）· ⛔ 不打印/不读 key 值。
"""

import json
import os

import pytest

from src.data.sources import miaoxiang_client as mx


@pytest.fixture
def isolated_env(monkeypatch):
    """挡掉真实 `.env` 的自动加载，让测试只量【客户端从哪读凭据】。"""
    monkeypatch.setattr(mx, "_ensure_env_loaded", lambda: None)
    monkeypatch.setattr(mx, "_ENV_LOADED", True)
    monkeypatch.delenv("EM_API_KEY", raising=False)
    monkeypatch.delenv("MX_MCP_URL", raising=False)
    return monkeypatch


def test_env_key_makes_client_available(isolated_env):
    isolated_env.setenv("EM_API_KEY", "k-from-env")
    c = mx.MiaoxiangClient()
    assert c.available is True
    assert c._url == mx._DEFAULT_MX_URL


def test_claude_json_alone_does_not_grant_access(isolated_env, tmp_path):
    """⭐ 反向断言：`~/.claude.json` 有 key 也**不给**访问 —— 改动前这条会是真的。"""
    (tmp_path / ".claude.json").write_text(
        json.dumps({"mcpServers": {"mx-ds-mcp": {
            "url": "https://example.invalid/mcp",
            "headers": {"em_api_key": "k-from-claude-json"},
        }}}),
        encoding="utf-8",
    )
    isolated_env.setenv("HOME", str(tmp_path))
    isolated_env.setenv("USERPROFILE", str(tmp_path))       # Windows 下 Path.home() 走 USERPROFILE
    c = mx.MiaoxiangClient()
    assert c.available is False
    assert c._key is None
    assert c._url == mx._DEFAULT_MX_URL                     # 端点也不从 .claude.json 取


def test_missing_key_is_loud(isolated_env, capsys):
    """现在这是**唯一**通路 ⇒ 缺 key 必须出声（⛔ 不许静默退成 0 候选）。

    ⚠ 量具订正（2026-10-16）：本仓 `get_logger` 走 **structlog → stdout**，
      `caplog.text` 是**空的**（第一版就这样写、断言假红）⇒ 必须用 `capsys`。
    """
    c = mx.MiaoxiangClient()
    assert c.available is False
    cap = capsys.readouterr()
    assert "EM_API_KEY" in (cap.out + cap.err)


def test_mx_mcp_url_can_override_the_endpoint(isolated_env):
    isolated_env.setenv("EM_API_KEY", "k")
    isolated_env.setenv("MX_MCP_URL", "https://override.invalid/mcp")
    assert mx.MiaoxiangClient()._url == "https://override.invalid/mcp"


def test_repo_dotenv_actually_carries_the_key(monkeypatch):
    """⭐ 端到端：真 `.env` 里那把 key **在不在**（⛔ 只断言在场，⛔ 不读值、不打印）。"""
    monkeypatch.setattr(mx, "_ENV_LOADED", False)
    monkeypatch.delenv("EM_API_KEY", raising=False)
    mx._ensure_env_loaded()
    assert (os.environ.get("EM_API_KEY") or "").strip(), "`.env` 里 EM_API_KEY 不在场"
