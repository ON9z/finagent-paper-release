"""预注册时序守卫回归测试（09-17 修 #111，信任级）。

背景: `promote` 用 `preregistered_at > attempted_at` 判「机制是否先于结果预注册」。
而 `register_trial` 的幂等分支原来把 `attempted_at` **刷成当前时刻** —— 于是

    跑一次 judge(T1) → 看到结果失败 → 事后补写预注册(T2>T1) → 再跑一次 judge(T3>T2)
    → preregistered_at(T2) < attempted_at(T3) 成立 → 守卫放行

「补写」被洗白了。修法 = 钉死**首次**审判时刻，重跑只写 `last_attempted_at`。

本文件锁死: 重跑不推进 attempted_at；且首次值在多次重跑后仍等于初值。
"""
from __future__ import annotations

import json
import time

import pytest

from src.agent import constraint_judge as cj


@pytest.fixture()
def temp_trials(tmp_path, monkeypatch):
    """把 trials 落盘位置指到临时文件, 避免污染真实审计轨迹。"""
    p = tmp_path / "constraint_trials.json"
    monkeypatch.setattr(cj, "_TRIALS_PATH", str(p))
    monkeypatch.setattr(cj, "_load_trials", lambda: json.loads(p.read_text(encoding="utf-8")) if p.exists() else [])
    monkeypatch.setattr(cj, "_save_trials", lambda t: p.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8"))
    return p


def _trial(**over) -> dict:
    t = {"constraint_id": "ma_filter", "factor_id": "dt_inst_net",
         "direction": "high", "param": 0.0, "horizon": 20}
    t.update(over)
    return t


def test_first_attempt_is_preserved_across_reruns(temp_trials):
    cj.register_trial(_trial())
    first = cj._load_trials()[0]["attempted_at"]

    # 模拟多次重跑(含时间流逝)
    for _ in range(3):
        time.sleep(0.01)
        cj.register_trial(_trial())

    trials = cj._load_trials()
    assert len(trials) == 1, "幂等登记不应追加新行"
    assert trials[0]["attempted_at"] == first, (
        "重跑推进了 attempted_at —— 事后补写预注册又能洗白了(修 #111 回归)"
    )


def test_last_attempted_at_records_rerun(temp_trials):
    cj.register_trial(_trial())
    time.sleep(0.01)
    cj.register_trial(_trial())
    t = cj._load_trials()[0]
    assert "last_attempted_at" in t
    assert t["last_attempted_at"] >= t["attempted_at"]


def test_bypass_scenario_is_now_blocked(temp_trials):
    """端到端复现原绕过: 审判 → 事后预注册 → 重跑, 守卫必须仍然拒绝。

    用**显式时间戳**而非 wall-clock sleep —— 时间戳是秒级分辨率,
    sleep(0.02) 不推进秒, 断言会退化成「同秒相等」而失去意义。
    """
    from datetime import datetime, timedelta

    cj.register_trial(_trial())
    attempted = cj._load_trials()[0]["attempted_at"]

    # 事后补写预注册: 明确落在首次审判之后 1 秒
    preregistered_at = (datetime.strptime(attempted, "%Y-%m-%d %H:%M:%S")
                        + timedelta(seconds=1)).strftime("%Y-%m-%d %H:%M:%S")

    for _ in range(3):          # 无论重跑多少次
        cj.register_trial(_trial())

    latest_attempted = cj._load_trials()[0]["attempted_at"]
    assert preregistered_at > latest_attempted, (
        "守卫会被绕过: 重跑把 attempted_at 推到预注册之后了(修 #111 回归)"
    )


def test_same_second_prereg_is_a_known_edge(temp_trials):
    """已知边界(记录而非掩盖): 时间戳是秒级, 同一秒内补写预注册**过不了 `>` 判定**。

    `promote` 的判据是 `preregistered_at > attempted_at`(严格大于), 故同秒 = 不拒绝。
    实际工作流(人看结果再补写)不会落在同一秒, 故非高危; 但若要收紧, 应改用带微秒的
    ISO 时间戳。此处显式记录, 避免将来误以为「已完全防住」。
    """
    cj.register_trial(_trial())
    same_second = cj._load_trials()[0]["attempted_at"]
    # 同秒补写 → 严格大于不成立 → 守卫放行(这是已知残余面)
    assert not (same_second > cj._load_trials()[0]["attempted_at"])





def test_k_does_not_grow_on_rerun(temp_trials):
    """多重比较税 k 不应因重跑而增长(该函数 docstring 的既定承诺)。"""
    cj.register_trial(_trial())
    cj.register_trial(_trial())
    cj.register_trial(_trial(param=1.0))   # 不同 param = 新尝试
    assert len(cj._load_trials()) == 2, "重跑被计成了新尝试 → k 会因工程 bug 自我惩罚"
