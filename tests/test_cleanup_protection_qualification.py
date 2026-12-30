"""HA-TP-07c.2: protection API qualification without router or registry writes."""
from types import SimpleNamespace

import pytest

from custom_components.tplink_router.client_cleanup import CleanupEngine, CleanupOptions
from custom_components.tplink_router.cleanup_observation import (
    PollCapture, RegistryClient, RegistryEvidence, PROTECTION_SOURCES,
    fill_skipped_cleanup_protections, read_protection_source, rollout_evidence,
    capture_removal_evidence,
)

MAC = "02:11:22:33:44:55"
ROUTER = "00:11:22:33:44:66"
ONLINE = "00:11:22:33:44:77"
STATUS = SimpleNamespace(lan_macaddr=ROUTER, devices=[
    SimpleNamespace(macaddr=ONLINE, active=True),
])
REGISTRY = RegistryEvidence("entry", (
    RegistryClient(ROUTER, "router", True, False, False, False, False, ("sensor.router",)),
    RegistryClient(MAC, "client", True, True, False, False, False, ("device_tracker.client",)),
), True, ROUTER)


def raises(error):
    def getter():
        raise error
    return getter


def capture_with(source, getter):
    capture = PollCapture()
    for name, method in PROTECTION_SOURCES:
        router = SimpleNamespace()
        if name == source and getter is not None:
            setattr(router, method, getter)
        read_protection_source(capture, router, name, method)
    capture.complete(STATUS)
    return capture.evidence(session_ok=True, qualified=True)


def decision(poll):
    subject = CleanupEngine(CleanupOptions(rule1=True, simulation=False, offline_seconds=10),
                            max_gap_seconds=20)
    evidence = rollout_evidence(poll, REGISTRY, "entry").observation
    subject.observe(evidence, now=0)
    return subject.observe(evidence, now=11)


@pytest.mark.parametrize("source", ["mesh", "reservations", "blocked"])
@pytest.mark.parametrize("getter", [None, raises(NotImplementedError()), lambda: []],
                         ids=["missing", "not_implemented", "valid_empty"])
def test_unsupported_or_empty_source(source, getter):
    poll = capture_with(source, getter)
    assert getattr(poll, source).macs == ()
    assert any(d.mac == MAC and d.live_candidate for d in decision(poll).decisions)


@pytest.mark.parametrize("source", ["mesh", "reservations", "blocked"])
@pytest.mark.parametrize("getter", [
    raises(TimeoutError()), raises(ConnectionError()), lambda: None,
    lambda: {}, lambda: [object()], lambda: [SimpleNamespace(macaddr="invalid")],
], ids=["timeout", "connection", "none", "mapping", "missing_mac", "invalid_mac"])
def test_failed_supported_source_blocks_cleanup(source, getter):
    poll = capture_with(source, getter)
    assert getattr(poll, source).macs is None
    result = decision(poll)
    assert result.status == "unreliable_observation"
    assert not result.decisions


@pytest.mark.parametrize("source", ["mesh", "reservations", "blocked"])
def test_known_protection_vetoes_cleanup(source):
    poll = capture_with(source, lambda: [SimpleNamespace(macaddr=MAC)])
    result = decision(poll)
    target = next(d for d in result.decisions if d.mac == MAC)
    assert target.reason == "protected"
    assert not target.live_candidate


@pytest.mark.parametrize("source,method", PROTECTION_SOURCES)
def test_failed_read_discards_previous_value_and_recovers(source, method):
    capture = PollCapture()
    router = SimpleNamespace()
    setattr(router, method, lambda: [SimpleNamespace(macaddr=MAC)])
    read_protection_source(capture, router, source, method)
    capture.complete(STATUS)
    assert getattr(capture.evidence(session_ok=True, qualified=True), source).macs == (MAC,)
    setattr(router, method, raises(TimeoutError()))
    read_protection_source(capture, router, source, method)
    capture.complete(STATUS)
    assert getattr(capture.evidence(session_ok=True, qualified=True), source).macs is None
    setattr(router, method, lambda: [SimpleNamespace(macaddr=MAC)])
    read_protection_source(capture, router, source, method)
    capture.complete(STATUS)
    assert getattr(capture.evidence(session_ok=True, qualified=True), source).macs == (MAC,)


def test_disabled_reservations_not_treated_as_empty():
    capture = PollCapture()
    router = SimpleNamespace(get_ipv4_reservations=lambda: pytest.fail("disabled API called"))
    fill_skipped_cleanup_protections(router, capture, None, mesh_polled=False,
                                     reservations_polled=False, blocked_polled=False,
                                     support_dhcp_reservations=False)
    capture.complete(STATUS)
    poll = capture.evidence(session_ok=True, qualified=True)
    assert poll.reservations.macs is None
    assert not decision(poll).decisions


@pytest.mark.parametrize("source,method", PROTECTION_SOURCES)
def test_fresh_removal_read_propagates_supported_failure(source, method):
    router = SimpleNamespace(get_status=lambda: pytest.fail("status read after protection failure"))
    setattr(router, method, raises(TimeoutError()))

    def request(router, collect, reset):
        collect()

    with pytest.raises(TimeoutError):
        capture_removal_evidence(router, request)
