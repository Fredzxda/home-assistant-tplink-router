"""HA-TP-07c.3: compatibility with the dev.13 journal wire format."""
import asyncio
from copy import deepcopy

import pytest

from custom_components.tplink_router.cleanup_registry import PendingRemoval, RemovalTransaction
from custom_components.tplink_router.client_cleanup import CleanupEngine, CleanupOptions


MAC = "02:11:22:33:44:55"
LEGACY_PLAN = {"entry_id": "entry", "mac": MAC, "device_id": "device",
               "entity_ids": ["device_tracker.client", "sensor.signal"]}


class Journal:
    def __init__(self, data):
        self.data = deepcopy(data)

    async def async_load(self):
        return deepcopy(self.data)

    async def async_save(self, data):
        self.data = deepcopy(data)


@pytest.mark.parametrize("phase", ["intent", "removed"])
def test_legacy_wire_format_roundtrip(phase):
    raw = {"plan": LEGACY_PLAN, "phase": phase}
    assert PendingRemoval.load(raw, "entry").dump() == raw


@pytest.mark.parametrize("phase", ["intent", "removed"])
@pytest.mark.parametrize("absent", [False, True])
def test_legacy_recovery_preserves_history_and_never_replays_intent(phase, absent):
    async def scenario():
        journal = Journal({"plan": LEGACY_PLAN, "phase": phase})
        tx = RemovalTransaction(journal, "entry")
        history = ["06:00:00:00:00:%02x" % i for i in range(34)]
        state = {"offline_seconds": {}, "cleaned": history, "suppressed": history}
        engine = CleanupEngine(CleanupOptions(), max_gap_seconds=20, state=state)

        async def persist(plan):
            engine.record_confirmed_removal(plan.mac)

        result = await tx.async_finish(absent=lambda plan: absent, persist_confirmed=persist)
        committed = phase == "removed" and absent
        assert result == ("committed" if committed else "pending_review")
        assert engine.diagnostics.cleaned_clients == 34 + int(committed)
        assert engine.diagnostics.excluded_clients == 34 + int(committed)
        assert journal.data == ({} if committed else {"plan": LEGACY_PLAN, "phase": phase})
        if committed:
            assert await tx.async_finish(absent=lambda plan: True, persist_confirmed=persist) == "idle"
            assert engine.diagnostics.cleaned_clients == 35

    asyncio.run(scenario())


@pytest.mark.parametrize("changes", [
    {"entry_id": "foreign"}, {"mac": "00:11:22:33:44:55"},
    {"mac": "03:11:22:33:44:55"}, {"mac": "02-11-22-33-44-55"},
    {"entity_ids": []}, {"entity_ids": ["duplicate", "duplicate"]}, {"device_id": ""},
])
def test_invalid_legacy_receipt_fails_closed(changes):
    with pytest.raises(ValueError):
        PendingRemoval.load({"plan": {**LEGACY_PLAN, **changes}, "phase": "removed"}, "entry")
