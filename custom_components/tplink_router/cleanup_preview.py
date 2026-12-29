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
