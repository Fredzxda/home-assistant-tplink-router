from dataclasses import replace
from types import SimpleNamespace
import asyncio

import pytest

from custom_components.tplink_router.cleanup_field_trial import FieldTrial
from custom_components.tplink_router.cleanup_observation import (
    PollEvidence, ProtectionRead, RegistryClient, RegistryEvidence,
)
from custom_components.tplink_router.cleanup_removal import RemovalPlan, prepare_removal
from custom_components.tplink_router.cleanup_transaction import RemovalTransaction
from custom_components.tplink_router.client_cleanup import CleanupEngine, CleanupOptions


TARGET = "02:11:22:33:44:55"
WITNESS = "bc:00:11:22:33:44"
OTHER = "06:11:22:33:44:55"
ROUTER = "68:7f:f0:6b:da:aa"
IDS = ("device_tracker.trial", "sensor.trial_signal")
DATA = {"entry_id": "entry", "mac": TARGET, "witness_mac": WITNESS,
        "device_id": "trial-device", "entity_ids": list(IDS)}
TRIAL = FieldTrial.load(DATA, "entry")
CLIENT = RegistryClient(TARGET, "trial-device", True, True, False, None, None, IDS)
OTHER_CLIENT = replace(CLIENT, mac=OTHER, device_id="other-device", entity_ids=("device_tracker.other",))
REG = RegistryEvidence("entry", (CLIENT, OTHER_CLIENT), True, ROUTER)
EMPTY = ProtectionRead(())
SOURCE = PollEvidence(ROUTER, (WITNESS,), (), True, EMPTY, EMPTY, EMPTY)
OPTIONS = CleanupOptions(rule1=True, simulation=False, offline_seconds=10)
PLAN = RemovalPlan("entry", TARGET, "trial-device", IDS)


def engine():
    return CleanupEngine(OPTIONS, max_gap_seconds=20)


def proposed(source=SOURCE, registry=REG):
    eng = engine()
    evidence = TRIAL.evidence(source, registry)
    eng.observe(evidence.observation, now=0)
    result = eng.observe(evidence.observation, now=11)
    return eng, evidence, result


def test_scope_only_permits_exact_reviewed_mac_and_full_entity_set():
    eng, evidence, result = proposed()
    assert result.status == "ok"
    assert [d.mac for d in result.decisions] == [TARGET]
    assert result.decisions[0].live_candidate
    assert prepare_removal(result.decisions[0], eng, evidence, evidence, entry_id="entry") == PLAN
    assert TRIAL.matches(PLAN)
    assert not TRIAL.matches(replace(PLAN, mac=OTHER))
    assert not TRIAL.matches(replace(PLAN, entity_ids=(IDS[0],)))


@pytest.mark.parametrize("patch", [
    {"entry_id": "foreign"}, {"mac": WITNESS}, {"witness_mac": OTHER}, {"witness_mac": "00:00:00:00:00:00"},
    {"mac": "02-11-22-33-44-55"}, {"entity_ids": []}, {"entity_ids": [IDS[0], IDS[0]]},
    {"entity_ids": ["sensor.other"]}, {"device_id": ""}, {"unexpected": True},
])
def test_malformed_permit_never_arms(patch):
    with pytest.raises(ValueError):
        FieldTrial.load({**DATA, **patch}, "entry")


@pytest.mark.parametrize("source", [
    replace(SOURCE, online=()), replace(SOURCE, online=(WITNESS, TARGET)),
    replace(SOURCE, mesh=ProtectionRead((TARGET,))), replace(SOURCE, reservations=ProtectionRead((TARGET,))),
    replace(SOURCE, blocked=ProtectionRead((TARGET,))), replace(SOURCE, blocked=ProtectionRead()),
    replace(SOURCE, status_reliable=False), replace(SOURCE, online=(WITNESS, WITNESS)),
    replace(SOURCE, router_mac=OTHER),
])
def test_missing_witness_online_target_positive_protection_or_invalid_source_veto(source):
    _, _, result = proposed(source=source)
    assert not any(d.live_candidate for d in result.decisions)


@pytest.mark.parametrize("change", [
    {"owned_by_entry": False}, {"owned_by_entry": None}, {"client_only": False}, {"client_only": None},
    {"restored_mesh": True}, {"restored_mesh": None}, {"customized": True}, {"referenced": True},
    {"device_id": "changed"}, {"entity_ids": (IDS[0],)},
])
def test_changed_registry_identity_unknown_ownership_or_positive_veto(change):
    _, _, result = proposed(registry=replace(REG, clients=(replace(CLIENT, **change), OTHER_CLIENT)))
    assert not any(d.live_candidate for d in result.decisions)


def test_reconnect_resets_age_and_no_target_registry_never_creates_proposal():
    eng, evidence, _ = proposed()
    eng.observe(TRIAL.evidence(replace(SOURCE, online=(TARGET,)), REG).observation, now=12)
    result = eng.observe(evidence.observation, now=13)
    assert result.decisions[0].offline_seconds == 0
    _, _, result = proposed(registry=replace(REG, clients=(OTHER_CLIENT,)))
    assert not result.decisions


@pytest.mark.parametrize("kw", [
    {"requested_simulation": True}, {"automatic_enabled": True}, {"manual_request": False}, {"cleaned": [TARGET]},
])
def test_manual_only_one_shot_gate(kw):
    args = dict(requested_simulation=False, automatic_enabled=False, manual_request=True, cleaned=[])
    assert TRIAL.execution_allowed(OPTIONS, **args)
    assert not TRIAL.execution_allowed(OPTIONS, **{**args, **kw})
    assert not TRIAL.execution_allowed(replace(OPTIONS, simulation=True), **args)
    assert not TRIAL.execution_allowed(replace(OPTIONS, rule1=False), **args)


class Journal:
    data = None

    async def async_load(self):
        return self.data

    async def async_save(self, data):
        self.data = data


@pytest.mark.parametrize("fresh_source,fresh_registry,expected", [
    (SOURCE, REG, "removed_pending_commit"),
    (replace(SOURCE, online=(TARGET, WITNESS)), REG, "vetoed"),
    (replace(SOURCE, online=()), REG, "vetoed"),
    (SOURCE, replace(REG, clients=(replace(CLIENT, referenced=True), OTHER_CLIENT)), "vetoed"),
])
def test_actual_journalled_preflight_fresh_revalidation(fresh_source, fresh_registry, expected):
    eng, evidence, result = proposed()
    decision = result.decisions[0]
    journal = Journal()
    tx = RemovalTransaction(journal, "entry")
    state = SimpleNamespace(source=SOURCE, registry=REG, removed=[])

    def revalidate():
        fresh = TRIAL.evidence(state.source, state.registry)
        plan = prepare_removal(decision, eng, evidence, fresh, entry_id="entry")
        return plan if plan is not None and TRIAL.matches(plan) else None

    async def refresh():
        assert journal.data["phase"] == "intent"
        state.source, state.registry = fresh_source, fresh_registry
        return True

    async def finish():
        async def persist(plan):
            eng.record_confirmed_removal(plan.mac)
        status = await tx.execute(PLAN, live_qualified=True, revalidate=revalidate, refresh=refresh,
                                  remove=state.removed.append, absent=lambda plan: plan in state.removed)
        assert status == expected
        if status == "removed_pending_commit":
            assert await tx.async_finish(absent=lambda plan: plan in state.removed,
                                         persist_confirmed=persist) == "committed"
    asyncio.run(finish())
    assert journal.data == {}
    assert state.removed == ([PLAN] if expected == "removed_pending_commit" else [])


def test_exclusion_rediscovery_only_releases_target_and_requires_positive_online():
    eng = engine()
    eng.record_confirmed_removal(TARGET)
    eng.record_confirmed_removal(OTHER)
    reg = replace(REG, clients=())
    eng.set_rediscovery_allowed(False)
    eng.observe(TRIAL.evidence(replace(SOURCE, online=(TARGET, OTHER)), reg).observation, now=0)
    assert eng.is_suppressed(TARGET) and eng.is_suppressed(OTHER)
    eng.set_rediscovery_allowed(True)
    eng.observe(TRIAL.evidence(SOURCE, reg).observation, now=1)
    assert eng.is_suppressed(TARGET)
    eng.observe(TRIAL.evidence(replace(SOURCE, online=(TARGET, OTHER)), reg).observation, now=2)
    assert not eng.is_suppressed(TARGET) and eng.is_suppressed(OTHER)
    assert eng.diagnostics.cleaned_clients == 2


def runtime_setup(*, simulation=False, trial=TRIAL, automatic=False):
    from unittest.mock import AsyncMock, Mock

    from custom_components.tplink_router.cleanup_runtime import CleanupRuntime
    from custom_components.tplink_router.cleanup_discovery import client_discovery_allowed

    clock = Mock(return_value=0)
    eng = CleanupEngine(replace(OPTIONS, simulation=simulation), max_gap_seconds=20)
    journal = Journal()
    exists = [CLIENT, OTHER_CLIENT]
    reg = lambda: replace(REG, clients=tuple(exists))
    refresh = AsyncMock(return_value=SOURCE)
    remove = Mock(side_effect=lambda plan: exists.remove(CLIENT) if plan == PLAN else pytest.fail("Wrong identity"))
    absent = Mock(side_effect=lambda plan: CLIENT not in exists and plan == PLAN)
    persist = Mock(async_save=AsyncMock())
    runtime = CleanupRuntime(
        eng, persist, RemovalTransaction(journal, "entry"), reg, "entry", Mock(), clock=clock,
        receipt_absent=absent, refresh_evidence=refresh, registry_remove=remove,
        lifecycle_ok=Mock(return_value=True), after_removal=Mock(), platform_absent=Mock(return_value=True),
        automatic_enabled=automatic, field_trial=trial,
    )
    runtime.requested_simulation = simulation
    poll = Mock(continuity=0)
    poll.evidence.return_value = SOURCE
    coordinator = SimpleNamespace(cleanup_runtime=runtime, status=SimpleNamespace(lan_macaddr=ROUTER))
    asyncio.run(runtime.async_start())
    asyncio.run(runtime.async_observe(poll))
    clock.return_value = 11
    return SimpleNamespace(rt=runtime, journal=journal, exists=exists, poll=poll, clock=clock,
                           allowed=lambda mac: client_discovery_allowed(coordinator, mac))


def manual(c):
    return asyncio.run(c.rt.async_manual_refresh(lambda: c.rt.async_observe(c.poll)))


def test_runtime_removes_exact_target_once_only_on_manual_and_retains_other_client():
    c = runtime_setup()
    asyncio.run(c.rt.async_observe(c.poll))
    c.rt.registry_remove.assert_not_called()
    assert c.rt.preview["targeted_trial"]["decision"] == "threshold_exceeded"
    assert not c.rt.qualification.live
    report = manual(c)
    assert report.status == "removal_committed" and report.removed == 1 and not report.simulation
    c.rt.registry_remove.assert_called_once_with(PLAN)
    c.rt.refresh_evidence.assert_awaited_once()
    c.rt.after_removal.assert_called_once_with(PLAN)
    assert c.journal.data == {} and c.exists == [OTHER_CLIENT]
    assert c.rt.diagnostics.cleaned_clients == 1 and c.rt.diagnostics.excluded_clients == 1
    assert c.rt.preview["targeted_trial"]["consumed"]
    assert not c.allowed(TARGET) and c.allowed(OTHER)
    c.rt.engine.set_rediscovery_allowed(False)
    c.poll.evidence.return_value = replace(SOURCE, online=(TARGET,))
    c.clock.return_value = 12
    asyncio.run(c.rt.async_observe(c.poll))
    assert not c.allowed(TARGET) and c.rt.diagnostics.excluded_online_clients == 1
    c.rt.engine.set_rediscovery_allowed(True)
    asyncio.run(c.rt.async_observe(c.poll))
    assert c.allowed(TARGET) and c.rt.diagnostics.excluded_clients == 0
    assert c.rt.diagnostics.cleaned_clients == 1
    c.exists.append(CLIENT)
    c.poll.evidence.return_value = SOURCE
    c.clock.return_value = 13
    asyncio.run(c.rt.async_observe(c.poll))
    c.clock.return_value = 24
    assert manual(c).removed == 0
    c.rt.registry_remove.assert_called_once_with(PLAN)


@pytest.mark.parametrize("simulation,trial,automatic", [(True, TRIAL, False), (False, None, False),
                                                        (False, TRIAL, True)])
def test_runtime_never_deletes_without_explicit_manual_trial_permission(simulation, trial, automatic):
    c = runtime_setup(simulation=simulation, trial=trial, automatic=automatic)
    assert manual(c).removed == 0
    c.rt.registry_remove.assert_not_called()
    c.rt.refresh_evidence.assert_not_awaited()
    assert c.exists == [CLIENT, OTHER_CLIENT]


@pytest.mark.parametrize("change", ["online", "reference", "witness", "entity", "scope", "automatic", "failure"])
def test_runtime_fresh_revalidation_rejects_changed_target(change):
    c = runtime_setup()

    async def refresh():
        assert c.journal.data["phase"] == "intent"
        if change == "online":
            return replace(SOURCE, online=(TARGET, WITNESS))
        if change == "witness":
            return replace(SOURCE, online=())
        if change == "reference":
            c.exists[0] = replace(CLIENT, referenced=True)
        elif change == "entity":
            c.exists[0] = replace(CLIENT, entity_ids=(IDS[0],))
        elif change == "scope":
            c.rt.field_trial = None
        elif change == "automatic":
            c.rt.automatic_enabled = True
        elif change == "failure":
            raise OSError("read failure")
        return SOURCE

    c.rt.refresh_evidence.side_effect = refresh
    assert manual(c).status == "removal_vetoed"
    assert c.journal.data == {} and len(c.exists) == 2
    c.rt.registry_remove.assert_not_called()
    assert c.rt.diagnostics.cleaned_clients == 0


def test_runtime_invalidates_target_age_on_discontinuity():
    c = runtime_setup()
    c.poll.continuity += 1
    assert manual(c).removed == 0
    assert c.rt.preview["targeted_trial"]["offline_seconds"] == 0
    c.rt.registry_remove.assert_not_called()


def test_runtime_failed_removal_holds_target_only():
    c = runtime_setup()
    c.rt.registry_remove.side_effect = OSError("registry failure")
    assert manual(c).status == "observation_or_storage_error"
    assert c.journal.data["phase"] == "intent" and c.rt.manual_cleanup_blocked
    assert not c.allowed(TARGET) and c.allowed(OTHER)
    assert c.rt.diagnostics.cleaned_clients == 0
