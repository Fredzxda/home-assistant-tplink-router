import asyncio
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from custom_components.tplink_router.cleanup_registry_delete import RegistryDeletion
from custom_components.tplink_router.cleanup_removal import RemovalPlan
from custom_components.tplink_router.cleanup_transaction import PendingRemoval, RemovalTransaction


PLAN = RemovalPlan("entry", "02:11:22:33:44:55", "dev", ("device_tracker.client", "sensor.signal"))


class MemoryJournal:
    def __init__(self):
        self.data = None
        self.fail_phase = None
        self.on_save = None

    async def async_load(self):
        return deepcopy(self.data)

    async def async_save(self, data):
        if self.fail_phase == data.get("phase") and self.fail_phase is not None:
            raise OSError("save failed")
        self.data = deepcopy(data)
        if self.on_save:
            self.on_save()

    async def async_remove(self):
        self.data = None


def run(coro):
    return asyncio.run(coro)


def setup_registry():
    device = SimpleNamespace(id=PLAN.device_id, config_entry_id=PLAN.entry_id, is_composite_device=False,
                             composite_device_id=None, identifiers=set(), connections={("mac", PLAN.mac)},
                             via_device_id=None, name_by_user=None, area_id=None, labels=set(), disabled_by=None)
    devices = {PLAN.device_id: device}
    entities = {item: SimpleNamespace(entity_id=item, config_entry_id=PLAN.entry_id, platform="tplink_router",
                                     disabled_by="integration" if item.startswith("sensor.") else None)
                for item in PLAN.entity_ids}
    for entity in entities.values():
        entity.domain = entity.entity_id.split(".")[0]
        suffix = PLAN.mac if entity.domain == "device_tracker" else PLAN.mac + "_signal"
        entity.unique_id = f"{PLAN.entry_id}_tplink_router_{suffix}"
        entity.name = entity.icon = entity.area_id = entity.hidden_by = None
        entity.labels = entity.aliases = entity.categories = entity.options = ()
    dr = Mock()
    er = Mock()
    dr.async_get.side_effect = devices.get
    dr.async_get_devices.side_effect = lambda *, connections: [
        item for item in devices.values() if item.connections & connections
    ]
    dr.async_remove_device.side_effect = devices.pop
    er.async_get.side_effect = entities.get
    er.async_remove.side_effect = entities.pop

    def entries(registry, device_id, *, include_disabled_entities):
        assert include_disabled_entities is True
        return list(entities.values()) if device_id == PLAN.device_id else []

    children = Mock(return_value=[])
    deletion = RegistryDeletion(dr, er, entries, children, lambda: list(devices.values()))
    return deletion, devices, entities, children


def execute(tx, deletion, *, qualified=True, revalidate=lambda: PLAN):
    return run(tx.execute(PLAN, live_qualified=qualified, revalidate=revalidate,
                          remove=deletion.remove, absent=deletion.absent))


def test_removes_device_and_enabled_and_disabled_entities_then_commits_history():
    deletion, devices, entities, _ = setup_registry()
    journal = MemoryJournal()
    tx = RemovalTransaction(journal, PLAN.entry_id)
    assert execute(tx, deletion) == "removed_pending_commit"
    assert devices == {} and entities == {}
    assert run(tx.pending()).phase == "removed"
    committed = []

    async def persist(plan):
        assert journal.data["phase"] == "removed"
        committed.append(plan.mac)

    assert run(tx.async_finish(absent=deletion.absent, persist_confirmed=persist)) == "committed"
    assert committed == [PLAN.mac] and journal.data == {}


def test_closed_gate_and_veto_never_mutate():
    deletion, devices, entities, _ = setup_registry()
    journal = MemoryJournal()
    tx = RemovalTransaction(journal, PLAN.entry_id)
    assert execute(tx, deletion, qualified=False) == "closed"
    assert execute(tx, deletion, revalidate=lambda: None) == "vetoed"
    assert journal.data is None and len(devices) == 1 and len(entities) == 2


def test_revalidate_after_durable_intent_detects_reconnection():
    deletion, devices, entities, _ = setup_registry()
    journal = MemoryJournal()
    tx = RemovalTransaction(journal, PLAN.entry_id)
    assert execute(tx, deletion, revalidate=lambda: PLAN if journal.data is None else None) == "vetoed"
    assert journal.data == {} and len(devices) == 1 and len(entities) == 2


def test_failed_intent_save_never_deletes():
    deletion, devices, entities, _ = setup_registry()
    journal = MemoryJournal()
    journal.fail_phase = "intent"
    with pytest.raises(OSError):
        execute(RemovalTransaction(journal, PLAN.entry_id), deletion)
    assert len(devices) == 1 and len(entities) == 2


def test_partial_entity_failure_does_not_remove_device_or_retry():
    deletion, devices, entities, _ = setup_registry()
    journal = MemoryJournal()
    tx = RemovalTransaction(journal, PLAN.entry_id)
    original = deletion.entities.async_remove.side_effect

    def fail_second(item):
        if item == PLAN.entity_ids[1]:
            raise OSError("entity failure")
        original(item)

    deletion.entities.async_remove.side_effect = fail_second
    with pytest.raises(OSError):
        execute(tx, deletion)
    assert len(devices) == 1 and len(entities) == 1
    restarted = RemovalTransaction(journal, PLAN.entry_id)
    assert run(restarted.pending()).phase == "intent"
    assert execute(restarted, deletion) == "pending_review"
    assert deletion.entities.async_remove.call_count == 2


def test_failed_receipt_save_leaves_ambiguous_intent():
    deletion, devices, entities, _ = setup_registry()
    journal = MemoryJournal()
    journal.fail_phase = "removed"
    tx = RemovalTransaction(journal, PLAN.entry_id)
    with pytest.raises(OSError):
        execute(tx, deletion)
    assert devices == {} and entities == {}
    assert run(tx.pending()).phase == "intent"

    async def persist(_):
        pytest.fail("ambiguous intent must not commit")

    assert run(tx.async_finish(absent=deletion.absent, persist_confirmed=persist)) == "pending_review"


def test_failed_history_save_keeps_receipt_for_idempotent_recovery():
    deletion, _, _, _ = setup_registry()
    journal = MemoryJournal()
    tx = RemovalTransaction(journal, PLAN.entry_id)
    execute(tx, deletion)

    async def fail(_):
        raise OSError("history failed")

    with pytest.raises(OSError):
        run(tx.async_finish(absent=deletion.absent, persist_confirmed=fail))
    assert run(tx.pending()).phase == "removed"
    history = set()

    async def persist(plan):
        history.add(plan.mac)

    assert run(tx.async_finish(absent=deletion.absent, persist_confirmed=persist)) == "committed"
    assert run(tx.async_finish(absent=deletion.absent, persist_confirmed=persist)) == "idle"
    assert history == {PLAN.mac}


@pytest.mark.parametrize("field,value", [
    ("config_entry_id", "foreign"), ("is_composite_device", True), ("composite_device_id", "old"),
    ("identifiers", {("tplink_router", "mesh")}), ("connections", {("mac", "02:00:00:00:00:01")}),
])
def test_device_safety_veto(field, value):
    deletion, devices, entities, _ = setup_registry()
    setattr(devices[PLAN.device_id], field, value)
    with pytest.raises(ValueError):
        deletion.remove(PLAN)
    assert len(devices) == 1 and len(entities) == 2


@pytest.mark.parametrize("change", ["child", "via", "shared", "foreign_entity", "new_entity"])
def test_related_devices_and_changed_entity_set_veto(change):
    deletion, devices, entities, children = setup_registry()
    if change == "child":
        children.return_value = [object()]
    elif change in ("via", "shared"):
        devices["other"] = SimpleNamespace(id="other", via_device_id=PLAN.device_id if change == "via" else None,
                                           connections={("mac", PLAN.mac)} if change == "shared" else set())
    elif change == "foreign_entity":
        entities[PLAN.entity_ids[1]].config_entry_id = "other"
    else:
        entities["sensor.extra"] = SimpleNamespace(entity_id="sensor.extra", config_entry_id=PLAN.entry_id,
                                                   platform="tplink_router")
    with pytest.raises(ValueError):
        deletion.remove(PLAN)
    assert deletion.entities.async_remove.call_count == 0
    assert deletion.devices.async_remove_device.call_count == 0


@pytest.mark.parametrize("plan", [replace(PLAN, entry_id="foreign"), replace(PLAN, mac="00:11:22:33:44:55"),
                                  replace(PLAN, entity_ids=()), replace(PLAN, entity_ids=("x", "x"))])
def test_invalid_pending_identity_rejected(plan):
    with pytest.raises(ValueError):
        PendingRemoval.load(PendingRemoval(plan).dump(), PLAN.entry_id)


def test_config_entry_removal_clears_journal():
    journal = MemoryJournal()
    journal.data = PendingRemoval(PLAN).dump()
    tx = RemovalTransaction(journal, PLAN.entry_id)
    run(tx.async_remove())
    assert run(tx.pending()) is None


def test_registry_evidence_has_no_negative_reference_assumption():
    deletion, _, _, _ = setup_registry()
    evidence = deletion.read_evidence(PLAN.entry_id, "68:7f:f0:6b:da:aa", ("signal",))
    assert evidence.complete
    client = evidence.clients[0]
    assert client.owned_by_entry and client.client_only and not client.restored_mesh
    assert client.referenced is None and client.customized is None
    assert client.entity_ids == PLAN.entity_ids


def test_registry_evidence_reports_positive_protection_and_qualified_clearance():
    deletion, devices, entities, _ = setup_registry()
    args = (PLAN.entry_id, "68:7f:f0:6b:da:aa", ("signal",))
    evidence = deletion.read_evidence(*args, references=lambda *_: False, customization_complete=True)
    assert evidence.clients[0].referenced is False and evidence.clients[0].customized is False
    devices[PLAN.device_id].name_by_user = "Important"
    entities[PLAN.entity_ids[0]].unique_id = f"{PLAN.entry_id}_tplink_router_mesh_{PLAN.mac}"
    evidence = deletion.read_evidence(*args, references=lambda *_: True)
    client = evidence.clients[0]
    assert client.customized and client.referenced and client.restored_mesh and not client.client_only


def test_registry_evidence_rejects_ambiguous_mac():
    deletion, devices, _, _ = setup_registry()
    devices[PLAN.device_id].connections.add(("mac", "06:11:22:33:44:55"))
    assert not deletion.read_evidence(PLAN.entry_id, "68:7f:f0:6b:da:aa", ("signal",)).complete
