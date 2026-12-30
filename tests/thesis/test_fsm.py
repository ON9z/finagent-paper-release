# -*- coding: utf-8 -*-
import pytest

from src.thesis.fsm import ThesisFSM


def test_happy_path_accepts_only_after_validation():
    f = ThesisFSM()
    for event in ("start", "extracted", "generated", "ok"):
        f.fire(event)
    assert f.state == "ACCEPT" and f.accept_requires_validation()


def test_feedback_retry_is_bounded_by_caller_not_fsm():
    f = ThesisFSM()
    for event in ("start", "extracted", "generated", "violation",
                  "retry", "repaired"):
        f.fire(event)
    assert f.state == "VALIDATE"


def test_illegal_transition_is_rejected():
    f = ThesisFSM()
    with pytest.raises(ValueError):
        f.fire("ok")


def test_no_accept_without_validation():
    f = ThesisFSM(state="ACCEPT")
    assert f.accept_requires_validation() is False
