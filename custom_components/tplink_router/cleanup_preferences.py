"""Entry-data preferences for cleanup, independent of evidence qualification."""

CONF_CLEANUP_RULE1 = "cleanup_rule1"
CONF_CLEANUP_RULE2 = "cleanup_rule2"
CONF_CLEANUP_SIMULATION = "cleanup_simulation"
CONF_CLEANUP_OFFLINE_SECONDS = "cleanup_offline_seconds"
CONF_CLEANUP_REDISCOVERY = "cleanup_rediscovery_allowed"
DEFAULT_CLEANUP_OFFLINE_SECONDS = 86400


def preserve_rediscovery(data, current):
    """The options form does not own the diagnostic switch's setting."""
    return {**data, CONF_CLEANUP_REDISCOVERY: current.get(CONF_CLEANUP_REDISCOVERY, True)}


def rediscovery_only_change(before, after):
    """Skip a reload only for an isolated change of the rediscovery preference."""
    return (before != after and
            {k: v for k, v in before.items() if k != CONF_CLEANUP_REDISCOVERY} ==
            {k: v for k, v in after.items() if k != CONF_CLEANUP_REDISCOVERY})


async def async_set_rediscovery(hass, coordinator, entry, allowed):
    """Serialize setting changes with cleanup; never request router writes or release a MAC here."""
    if type(allowed) is not bool:
        raise ValueError("Invalid rediscovery preference")
    async with coordinator._lock:
        runtime = coordinator.cleanup_runtime
        if runtime is None or coordinator._should_stop_polling():
            raise RuntimeError("Cleanup runtime unavailable")
        if entry.data.get(CONF_CLEANUP_REDISCOVERY, True) != allowed:
            hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_CLEANUP_REDISCOVERY: allowed})
        runtime.engine.set_rediscovery_allowed(allowed)
