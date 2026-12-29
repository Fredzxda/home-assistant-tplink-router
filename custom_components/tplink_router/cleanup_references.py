"""Read-only positive reference checks; absence is not yet a clearance proof."""


def positive_reference(device, entries, device_checks, entity_checks):
    """A positive static reference protects the client even if other checks fail."""
    def found(checks, identifiers):
        for check in checks:
            for identifier in identifiers:
                if not isinstance(identifier, str) or not identifier:
                    continue
                try:
                    if check(identifier):
                        return True
                except Exception:
                    # An unsupported or failed check cannot prove absence.
                    continue
        return False

    if found(device_checks, (device.id, getattr(device, "composite_device_id", None))):
        return True
    for entry in entries:
        if found(entity_checks, (entry.entity_id, getattr(entry, "id", None))):
            return True
    return None


def create_reference_reader(hass):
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
    return partial(positive_reference, device_checks=device_checks, entity_checks=entity_checks)
