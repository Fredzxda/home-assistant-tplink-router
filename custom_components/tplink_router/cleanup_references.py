"""Read-only static reference checks; dynamic/dashboard references are not exhaustive."""


def positive_reference(device, entries, device_checks, entity_checks, *, clear_static=False):
    """A positive static reference protects the client even if other checks fail."""
    failed = not device_checks or not entity_checks

    def found(checks, identifiers):
        nonlocal failed
        for check in checks:
            for identifier in identifiers:
                if not isinstance(identifier, str) or not identifier:
                    continue
                try:
                    result = check(identifier)
                    if result:
                        return True
                    if not isinstance(result, (bool, list, tuple, set, frozenset)):
                        failed = True
                except Exception:
                    failed = True
        return False

    if not isinstance(device.id, str) or not device.id:
        failed = True
    if found(device_checks, (device.id, getattr(device, "composite_device_id", None))):
        return True
    for entry in entries:
        registry_id = getattr(entry, "id", None)
        if (not isinstance(entry.entity_id, str) or not entry.entity_id
                or not isinstance(registry_id, str) or not registry_id):
            failed = True
        if found(entity_checks, (entry.entity_id, registry_id)):
            return True
    return False if clear_static and not failed else None


def create_reference_reader(hass, *, clear_static=False):
    """Reuse the same static-reference helpers as Core search/related."""
    from functools import partial
    from homeassistant.components import automation, group, person, script
    from homeassistant.components.homeassistant import scene

    device_checks = tuple(partial(check, hass) for check in (
        automation.automations_with_device, script.scripts_with_device,
    ))
    entity_checks = tuple(partial(check, hass) for check in (
        automation.automations_with_entity, script.scripts_with_entity,
        group.groups_with_entity, person.persons_with_entity, scene.scenes_with_entity,
    ))
    return partial(positive_reference, device_checks=device_checks, entity_checks=entity_checks,
                   clear_static=clear_static)
