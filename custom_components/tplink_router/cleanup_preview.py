"""Read-only field evidence for a development installation, never a decision source."""


def summarize_capture(source):
    """Report structurally valid raw data without claiming semantic qualification."""
    if source.status_reliable is not True:
        return {"status": "unavailable"}
    return {
        "status": "unqualified",
        "reported_online": len(source.online),
        "reported_inactive": len(source.offline),
        "reported_local_mac_inactive": sum(int(mac[:2], 16) & 3 == 2 for mac in source.offline),
        "mesh_records": None if source.mesh.macs is None else len(source.mesh.macs),
        "reservation_records": None if source.reservations.macs is None else len(source.reservations.macs),
        "blocked_records": None if source.blocked.macs is None else len(source.blocked.macs),
    }


def setup_router_mac(coordinator, devices, entry_id):
    """Bind the setup identity to the registered router, not ConfigEntry.unique_id."""
    from .mac_identity import canonical_mac

    try:
        identifiers = coordinator.device_info_kwargs["identifiers"]
        matches = [value for kind, value in identifiers if kind == "tplink_router"]
        if len(matches) != 1:
            return None
        mac = canonical_mac(matches[0])
        if mac != canonical_mac(coordinator.status.lan_macaddr):
            return None
        if mac == "00:00:00:00:00:00" or int(mac[:2], 16) & 1:
            return None
        registered = devices.async_get_devices(identifiers=identifiers, config_entry_id=entry_id)
        if len(registered) != 1 or registered[0].config_entry_id != entry_id:
            return None
        if {canonical_mac(value) for kind, value in registered[0].connections if kind == "mac"} != {mac}:
            return None
        return mac
    except (AttributeError, TypeError, ValueError, KeyError):
        return None


def summarize_registry_comparison(source, registry, entry_id):
    """Compare MAC identities, not tracker states; missing is NOT confirmed offline."""
    from .mac_identity import canonical_mac

    unavailable = {"status": "unavailable"}
    if not source.status_reliable or registry.complete is not True or registry.entry_id != entry_id:
        return unavailable
    try:
        router = canonical_mac(source.router_mac)
        if canonical_mac(registry.router_mac) != router:
            return unavailable
        online = {canonical_mac(mac) for mac in source.online}
        inactive = {canonical_mac(mac) for mac in source.offline}
        if online & inactive or len(online) + len(inactive) != len(source.online) + len(source.offline):
            return unavailable
        known = {}
        devices = set()
        for client in registry.clients:
            mac = canonical_mac(client.mac)
            if mac in known or client.device_id in devices or not client.device_id:
                return unavailable
            if mac == "00:00:00:00:00:00" or int(mac[:2], 16) & 1:
                return unavailable
            known[mac] = client
            devices.add(client.device_id)
        if router not in known:
            return unavailable
        protected = {router}
        unknown_sources = 0
        for read in (source.mesh, source.reservations, source.blocked):
            if read.macs is None:
                unknown_sources += 1
            else:
                protected.update(canonical_mac(mac) for mac in read.macs)
        clients = {mac for mac, client in known.items() if mac != router and client.restored_mesh is not True
                   and any(entity.startswith("device_tracker.") for entity in client.entity_ids)}
        local = {mac for mac in clients if int(mac[:2], 16) & 3 == 2}
        missing = local - online - inactive
        vetoed = {mac for mac in missing if mac in protected or known[mac].protection_reason() not in
                  (None, "registry_safety_unknown")}
    except (AttributeError, TypeError, ValueError):
        return unavailable
    return {
        "status": "unqualified",
        "known_client_devices": len(clients),
        "known_local_mac_clients": len(local),
        "known_local_mac_online": len(local & online),
        "known_local_mac_inactive": len(local & inactive),
        "known_local_mac_missing": len(missing),
        "missing_local_mac_protected": len(vetoed),
        "missing_local_mac_without_observed_veto": len(missing - vetoed),
        "unknown_protection_sources": unknown_sources,
    }
