"""Per-entry cleanup lifecycle; observation only until deletion is qualified."""
from dataclasses import dataclass
from time import monotonic

from .cleanup_observation import build_observation
from .client_cleanup import CleanupOptions


@dataclass(frozen=True)
class CleanupQualification:
    status: bool = False
    online_coverage: bool = False
    protections: frozenset[str] = frozenset()


class CleanupRuntime:
    """Consume polls under the coordinator lock, before platform listeners.

    This step never invokes registry mutation or resolves ambiguous journals.
    Normal router polling remains independent of cleanup storage failures.
    """

    def __init__(self, engine, persistence, transaction, read_registry, entry_id, logger,
                 *, qualification=CleanupQualification(), clock=monotonic):
        self.engine = engine
        self.persistence = persistence
        self.transaction = transaction
        self.read_registry = read_registry
        self.entry_id = entry_id
        self.logger = logger
        self.qualification = qualification
        self.clock = clock
        self.status = "initializing"
        self.evaluation = None
        self._blocked = False
        self._generation = None
        self._last_save = clock()
        self._saved_exclusions = self._exclusions()

    def _exclusions(self):
        snapshot = self.engine.snapshot()
        return snapshot["suppressed"], snapshot["cleaned"]

    def invalidate(self):
        self.engine.invalidate()
        self.evaluation = None
        if not self._blocked:
            self.status = "waiting_for_poll"

    def _block(self, reason):
        self._blocked = True
        self.invalidate()
        self.status = reason
        self.logger.warning("TP-Link cleanup suspended: %s", reason)

    async def async_start(self):
        """Check journal and restored registry before allowing any observations."""
        try:
            pending = await self.transaction.pending()
            if pending is not None:
                self._block("pending_removal_review")
                return
            if self._saved_exclusions[0]:
                registry = self.read_registry()
                if (registry.complete is not True or registry.entry_id != self.entry_id
                        or any(self.engine.is_suppressed(client.mac) for client in registry.clients)):
                    self._block("exclusion_registry_review")
                    return
            self.status = "waiting_for_poll"
        except Exception:
            self._block("startup_evidence_error")

    async def async_observe(self, poll):
        """Called exactly once per completed poll, not by entity listeners."""
        if self._blocked:
            return
        if self._generation != poll.continuity:
            self.invalidate()
            self._generation = poll.continuity
        options = self.engine.options
        if not (options.rule1 or options.rule2 or self._exclusions()[0]):
            self.status = "disabled"
            return
        try:
            source = poll.evidence(
                qualified=self.qualification.status,
                online_coverage_qualified=self.qualification.online_coverage,
                qualified_protections=self.qualification.protections,
            )
            if source.status_reliable is not True:
                self.invalidate()
                self.status = "unqualified_observation"
                return
            evidence = build_observation(source, self.read_registry(), entry_id=self.entry_id)
            now = self.clock()
            result = self.engine.observe(evidence.observation, now=now)
            self.status = result.status
            self.evaluation = result
            exclusions = self._exclusions()
            if exclusions != self._saved_exclusions or now - self._last_save >= 300:
                await self.persistence.async_save(self.engine)
                self._last_save = now
                self._saved_exclusions = exclusions
            if self._generation != poll.continuity:
                self.invalidate()
        except Exception:
            self._block("observation_or_storage_error")


def cleanup_options(data):
    """Read independent entry flags; production deletion remains forced off."""
    return CleanupOptions(
        rule1=data.get("cleanup_rule1", False),
        rule2=data.get("cleanup_rule2", False),
        simulation=True,
        offline_seconds=data.get("cleanup_offline_seconds", 86400),
        rediscovery_allowed=data.get("cleanup_rediscovery_allowed", True),
    )


async def create_cleanup_runtime(hass, entry, logger, *, max_gap_seconds):
    from .cleanup_registry_delete import create_registry_deletion
    from .cleanup_transaction import create_removal_transaction
    from .client_cleanup_store import create_cleanup_persistence
    from .device_tracker import _wifi_sensor_keys

    persistence = create_cleanup_persistence(hass, entry.entry_id)
    engine = await persistence.async_load(cleanup_options(entry.data), max_gap_seconds=max_gap_seconds)
    transaction = create_removal_transaction(hass, entry.entry_id)
    registry = create_registry_deletion(hass)
    keys = _wifi_sensor_keys()
    runtime = CleanupRuntime(
        engine, persistence, transaction,
        lambda: registry.read_evidence(entry.entry_id, entry.unique_id, keys),
        entry.entry_id, logger,
    )
    await runtime.async_start()
    return runtime
