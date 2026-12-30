"""watchdog 存活性探针回归测试(方案 A: 外部 watchdog 查 daemon 心跳)。

背景(08-25 事故): watchdog 只查端口 8888 LISTENING, 查不出「端口在但 daemon 冻结 /
web_server 进程挂起」→ 早盘丢 13.5h。本文件把新增的检测链路做成可模拟运行的回归:
  1. FinAgentAPI.get_liveness 的 frozen 判定(复用 _daemon_frozen)。
  2. watchdog_probe.main 的退出码映射(0=健康 1=冻结 2=挂起)。
watchdog.bat 据此退出码杀进程重启(那步属 .bat 编排, 靠模拟运行 + 实机探测验证)。
"""
import json
import importlib.util
import urllib.request
from datetime import datetime, timedelta

import pytest

from src import web_server as ws
from src.web_server import FinAgentAPI


def _make_stale(seconds=600):
    return (datetime.now() - timedelta(seconds=seconds)).strftime("%Y-%m-%d %H:%M:%S")


class _FakeDaemon:
    def __init__(self, running=True, last_tick=None):
        self._running = running
        self._status = {"last_tick": last_tick}


class _FakeResp:
    def __init__(self, payload):
        self._p = payload

    def read(self):
        return json.dumps(self._p).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _load_probe():
    spec = importlib.util.spec_from_file_location(
        "watchdog_probe", "C:/Users/<USER>/finagent/scripts/watchdog_probe.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- get_liveness 检测 ---

def test_liveness_frozen_when_heartbeat_stale(monkeypatch):
    monkeypatch.setattr(ws, "_daemon_instance",
                        _FakeDaemon(running=True, last_tick=_make_stale(600)))
    d = FinAgentAPI.get_liveness()
    assert d["alive"] is True and d["frozen"] is True


def test_liveness_healthy_when_heartbeat_fresh(monkeypatch):
    monkeypatch.setattr(ws, "_daemon_instance",
                        _FakeDaemon(running=True, last_tick=_make_stale(10)))
    d = FinAgentAPI.get_liveness()
    assert d["alive"] is True and d["frozen"] is False


def test_liveness_not_started(monkeypatch):
    monkeypatch.setattr(ws, "_daemon_instance", None)
    d = FinAgentAPI.get_liveness()
    assert d["alive"] is False and d["frozen"] is False


def test_liveness_stopped_daemon_flagged_when_stale(monkeypatch):
    # 08-25 修正: daemon 被 stop(_running=False) 且心跳久远 = 「停止未重启」, 应判冻结,
    # 让 watchdog 能抓到(post_market 崩溃后 daemon 停摆过夜、旧逻辑漏掉无人重启)。
    monkeypatch.setattr(ws, "_post_market_active", lambda *a, **k: False)
    monkeypatch.setattr(ws, "_daemon_instance",
                        _FakeDaemon(running=False, last_tick=_make_stale(3600)))
    d = FinAgentAPI.get_liveness()
    assert d["alive"] is True and d["frozen"] is True


def test_liveness_stopped_daemon_not_flagged_during_postmarket(monkeypatch):
    # 盘后流水线时段(15:00-16:00)内 daemon 停止属正常(避免组合竞争), 不应判冻结。
    monkeypatch.setattr(ws, "_post_market_active", lambda *a, **k: True)
    monkeypatch.setattr(ws, "_daemon_instance",
                        _FakeDaemon(running=False, last_tick=_make_stale(3600)))
    d = FinAgentAPI.get_liveness()
    assert d["alive"] is True and d["frozen"] is False


def test_daemon_stopped_stale_detection():
    # 纯函数: 只认「_running=False 且心跳久远」为停止未重启; 运行中/心跳新鲜/未起 tick 都不算。
    assert ws._daemon_stopped_stale(_FakeDaemon(running=False, last_tick=_make_stale(3600))) is True
    assert ws._daemon_stopped_stale(_FakeDaemon(running=False, last_tick=_make_stale(10))) is False
    assert ws._daemon_stopped_stale(_FakeDaemon(running=True, last_tick=_make_stale(3600))) is False
    assert ws._daemon_stopped_stale(_FakeDaemon(running=False, last_tick=None)) is False


# --- watchdog_probe 退出码映射 ---

def test_probe_ok_when_healthy(monkeypatch):
    mod = _load_probe()
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda *a, **k: _FakeResp({"frozen": False}))
    assert mod.main() == 0


def test_probe_frozen_when_stale(monkeypatch):
    mod = _load_probe()
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda *a, **k: _FakeResp({"frozen": True}))
    assert mod.main() == 1


def test_probe_hang_on_http_error(monkeypatch):
    mod = _load_probe()

    def _raise(*a, **k):
        raise OSError("liveness timeout")

    monkeypatch.setattr(urllib.request, "urlopen", _raise)
    assert mod.main() == 2
