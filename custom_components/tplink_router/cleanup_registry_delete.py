"""Physical HA registry mutation, called only inside a qualified transaction."""
from .cleanup_observation import RegistryClient, RegistryEvidence
from .cleanup_removal import RemovalPlan
from .mac_identity import canonical_mac


class RegistryDeletion:
    """Use public registry APIs; no state-only hiding or disabling.

    The caller must independently verify references, customizations, router
    protection, ownership and current offline evidence before calling remove.
    """

    def __init__(self, devices, entities, entries_for_device, children_for_device, all_devices):
        self.devices = devices
        self.entities = entities
        self.entries_for_device = entries_for_device
        self.children_for_device = children_for_device
        self.all_devices = all_devices

    def _entries(self, plan):
        return self.entries_for_device(self.entities, plan.device_id, include_disabled_entities=True)

    def _related(self, device_id):
        return bool(self.children_for_device(self.devices, device_id)) or any(
            item.via_device_id == device_id for item in self.all_devices()
        )

    def read_evidence(
        self, entry_id, router_mac, wifi_keys, *, references=lambda device, entries: None,
        customization_complete=False,
    ) -> RegistryEvidence:
        """Registry ownership and identity are observed, not inferred from router rows.

        Negative reference/customization proof is deliberately not assumed. The
        caller must qualify checks for renamed entities and external references.
        """
        invalid = RegistryEvidence(entry_id)
        clients = []
        prefix = f"{entry_id}_tplink_router_"
        try:
            router_mac = canonical_mac(router_mac)
            for device in self.all_devices():
                if device.config_entry_id != entry_id:
                    continue
                entries = self.entries_for_device(self.entities, device.id, include_disabled_entities=True)
                identities = {canonical_mac(value) for kind, value in device.connections if kind == "mac"}
                identities.update(canonical_mac(value) for kind, value in device.identifiers
                                  if kind == "tplink_router")
                if len(identities) != 1:
                    return invalid
                mac = identities.pop()
                if int(mac[:2], 16) & 1 or mac == "00:00:00:00:00:00":
                    return invalid
                mesh = any(item.unique_id.startswith(prefix + "mesh_") for item in entries)
                shared = (device.is_composite_device or device.composite_device_id is not None
                          or any(item.id != device.id for item in self.devices.async_get_devices(
                              connections={("mac", mac)})))
                client_only = (not device.identifiers and device.connections == {("mac", mac)}
                               and mac != router_mac and not self._related(device.id) and bool(entries)
                               and all(_client_entity(item, entry_id, mac, wifi_keys) for item in entries))
                customized = _customized(device, entries)
                clients.append(RegistryClient(
                    mac, device.id, not shared, client_only, mesh,
                    True if customized else False if customization_complete is True else None,
                    references(device, entries), tuple(sorted(item.entity_id for item in entries)),
                ))
        except (AttributeError, TypeError, ValueError, KeyError):
            return invalid
        return RegistryEvidence(entry_id, tuple(clients), True, router_mac)

    def remove(self, plan: RemovalPlan) -> None:
        device = self.devices.async_get(plan.device_id)
        entries = self._entries(plan)
        if (device is None or device.config_entry_id != plan.entry_id or device.is_composite_device
                or device.composite_device_id is not None or device.identifiers
                or self._related(plan.device_id)):
            raise ValueError("Protected or changed device")
        if (len(device.connections) != 1
                or any(kind != "mac" or canonical_mac(value) != plan.mac for kind, value in device.connections)
                or int(plan.mac[:2], 16) & 3 != 2):
            raise ValueError("Changed MAC identity")
        matches = self.devices.async_get_devices(connections=device.connections)
        if len(matches) != 1 or matches[0].id != plan.device_id:
            raise ValueError("Shared or ambiguous MAC")
        if (not entries or len(entries) != len(plan.entity_ids)
                or set(plan.entity_ids) != {item.entity_id for item in entries}
                or any(item.config_entry_id != plan.entry_id or item.platform != "tplink_router"
                       for item in entries)):
            raise ValueError("Changed entity ownership or identity")
        for entity_id in plan.entity_ids:
            self.entities.async_remove(entity_id)
        if self._entries(plan) or any(
            self.entities.async_get(item) is not None for item in plan.entity_ids
        ):
            raise RuntimeError("Entity removal incomplete")
        self.devices.async_remove_device(plan.device_id)
        if not self.absent(plan):
            raise RuntimeError("Device removal incomplete")

    def absent(self, plan: RemovalPlan) -> bool:
        return (self.devices.async_get(plan.device_id) is None
                and not self.devices.async_get_devices(connections={("mac", plan.mac)})
                and not self._entries(plan)
                and all(self.entities.async_get(item) is None for item in plan.entity_ids))


def _client_entity(entity, entry_id, mac, wifi_keys):
    prefix = f"{entry_id}_tplink_router_"
    if (entity.config_entry_id != entry_id or entity.platform != "tplink_router"
            or not entity.unique_id.startswith(prefix)):
        return False
    rest = entity.unique_id[len(prefix):]
    if entity.domain == "switch" and rest.startswith("blocked_"):
        rest = rest[len("blocked_"):]
    elif entity.domain == "sensor":
        rest = next((rest[:-len(key) - 1] for key in wifi_keys if rest.endswith("_" + key)), "")
    elif entity.domain != "device_tracker":
        return False
    try:
        return canonical_mac(rest) == mac
    except ValueError:
        return False


def _custom_options(entity):
    options = entity.options
    if not options:
        return False
    # Core stores the default non-exposure of diagnostic/config entities and trackers.
    if (entity.entity_category is not None or entity.domain == "device_tracker"):
        conversation = options.get("conversation")
        if (set(options) == {"conversation"} and conversation is not None
                and set(conversation) == {"should_expose"} and conversation["should_expose"] is False):
            return False
    return True


def _customized(device, entries):
    if device.name_by_user or device.area_id or device.labels or device.disabled_by == "user":
        return True
    return any(item.name or item.icon or item.area_id or item.labels or item.aliases or item.categories
               or _custom_options(item) or item.disabled_by == "user" or item.hidden_by == "user"
               for item in entries)


def create_registry_deletion(hass) -> RegistryDeletion:
    from homeassistant.helpers import device_registry as dr, entity_registry as er

    devices = dr.async_get(hass)
    return RegistryDeletion(devices, er.async_get(hass), er.async_entries_for_device,
                            dr.async_entries_for_parent_device, lambda: list(devices.devices))
