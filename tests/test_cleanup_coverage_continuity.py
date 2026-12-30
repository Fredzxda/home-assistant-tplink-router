"""Regression tests for incomplete coverage and restart continuity."""
from dataclasses import replace

import pytest

from custom_components.tplink_router.client_cleanup import CleanupEngine, CleanupOptions, Observation


MAC = "02:11:22:33:44:55"
OFFLINE = Observation(known=[MAC], offline=[MAC], protected=[], reliable=True)
INCOMPLETE = replace(OFFLINE, offline=[], coverage_complete=False)
OPTIONS = CleanupOptions(rule1=True, simulation=False, offline_seconds=10)


def test_first_incomplete_poll_after_restart_does_not_restore_absence():
    subject = CleanupEngine(OPTIONS, max_gap_seconds=20)
    subject.observe(OFFLINE, now=0)
    assert subject.observe(OFFLINE, now=11).decisions[0].live_candidate
    restored = CleanupEngine(OPTIONS, max_gap_seconds=20, state=subject.snapshot())
    assert not restored.observe(INCOMPLETE, now=100).decisions
    decision = restored.observe(OFFLINE, now=101).decisions[0]
    assert decision.offline_seconds == 0
    assert not decision.live_candidate


@pytest.mark.parametrize("incomplete_times", [(10,), (10, 11)])
def test_incomplete_coverage_does_not_credit_unobserved_resume_interval(incomplete_times):
    subject = CleanupEngine(OPTIONS, max_gap_seconds=20)
    subject.observe(OFFLINE, now=0)
    subject.observe(OFFLINE, now=9)
    for now in incomplete_times:
        assert not subject.observe(INCOMPLETE, now=now).decisions
        assert subject.snapshot()["offline_seconds"][MAC] == 9
    decision = subject.observe(OFFLINE, now=12).decisions[0]
    assert decision.offline_seconds == 9
    assert not decision.live_candidate
    assert not subject.observe(OFFLINE, now=13).decisions[0].live_candidate
    assert subject.observe(OFFLINE, now=14).decisions[0].live_candidate


def test_incomplete_coverage_with_positive_online_resets_client():
    subject = CleanupEngine(OPTIONS, max_gap_seconds=20)
    subject.observe(OFFLINE, now=0)
    subject.observe(OFFLINE, now=9)
    subject.observe(replace(INCOMPLETE, online=[MAC]), now=10)
    assert subject.observe(OFFLINE, now=11).decisions[0].offline_seconds == 0


@pytest.mark.parametrize("now", [31, 1])
def test_incomplete_coverage_does_not_bridge_invalid_clock_gap(now):
    subject = CleanupEngine(OPTIONS, max_gap_seconds=20)
    subject.observe(OFFLINE, now=0)
    subject.observe(OFFLINE, now=9)
    subject.observe(INCOMPLETE, now=10)
    assert subject.observe(OFFLINE, now=now).decisions[0].offline_seconds == 0
