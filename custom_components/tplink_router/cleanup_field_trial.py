"""Explicit one-identity field authorization; never qualifies general cleanup."""
from dataclasses import dataclass, replace
import json
from pathlib import Path

from .cleanup_observation import CleanupEvidence, build_observation
from .client_cleanup import Observation
from .mac_identity import canonical_mac


@dataclass(frozen=True)
class FieldTrial:
    entry_id: str
    mac: str
    witness_mac: str
    device_id: str
    entity_ids: tuple[str, ...]

    @classmethod
    def load(cls, data, entry_id):
        """The local permit is deliberately exact and not a production option."""
        if not isinstance(data, dict) or set(data) != {
            "entry_id", "mac", "witness_mac", "device_id", "entity_ids",
        }:
            raise ValueError("Invalid field trial permit")
        mac, witness = canonical_mac(data["mac"]), canonical_mac(data["witness_mac"])
        ids = data["entity_ids"]
        if (not entry_id or data["entry_id"] != entry_id or mac != data["mac"]
                or witness != data["witness_mac"] or int(mac[:2], 16) & 3 != 2
                or int(witness[:2], 16) & 3 != 0 or witness == "00:00:00:00:00:00"
                or not isinstance(data["device_id"], str) or not data["device_id"]
                or not isinstance(ids, list) or not ids
                or any(not isinstance(item, str) or not item for item in ids)
                or len(set(ids)) != len(ids) or not any(item.startswith("device_tracker.") for item in ids)):
            raise ValueError("Invalid field trial identity")
        return cls(entry_id, mac, witness, data["device_id"], tuple(sorted(ids)))

    def matches(self, plan):
        return (plan.entry_id == self.entry_id and plan.mac == self.mac
                and plan.device_id == self.device_id and tuple(sorted(plan.entity_ids)) == self.entity_ids)

    def execution_allowed(self, options, *, requested_simulation, automatic_enabled, manual_request, cleaned):
        """One actual deletion, only from the manually requested polling task."""
        return (options.rule1 is True and options.simulation is False and requested_simulation is False
                and automatic_enabled is False and manual_request is True and self.mac not in cleaned)

    def evidence(self, source, registry):
        """Accept only the reviewed identity; a hardware-MAC witness is required for absence.

        Positive vetoes always win. Missing semantic coverage and negative reference/
        customization proof are accepted only for the explicitly reviewed trial target.
        Positive online evidence for that target supports the rediscovery test even
        when its original registry record is gone. Other identities are never observed
        by this trial engine (including for exclusion release).
        """
        invalid = CleanupEvidence(Observation())
        full = build_observation(replace(source, online_coverage_qualified=False), registry, entry_id=self.entry_id)
        obs = full.observation
        if (obs.reliable is not True or obs.protection_complete is not True or obs.protected is None
                or canonical_mac(source.router_mac) in (self.mac, self.witness_mac)):
            return invalid
        online = self.mac in obs.online
        protected = self.mac in obs.protected
        matches = [c for c in full.clients if canonical_mac(c.mac) == self.mac]
        if len(matches) > 1:
            return invalid
        clients = ()
        if matches:
            client = matches[0]
            if (client.device_id != self.device_id or tuple(sorted(client.entity_ids)) != self.entity_ids
                    or client.owned_by_entry is not True or client.client_only is not True
                    or client.restored_mesh is not False):
                # A changed target is not an authorization or an exclusion-release proof.
                return invalid
            else:
                client = replace(client, customized=False if client.customized is None else client.customized,
                                 referenced=False if client.referenced is None else client.referenced)
                protected = protected or client.protection_reason() is not None
                clients = (client,)
        # Never infer absence of the target while the reviewed hardware identity is missing.
        offline = not online and self.witness_mac in obs.online and bool(clients) and not protected
        return CleanupEvidence(
            Observation(known=(self.mac,) if clients else (), online=(self.mac,) if online else (),
                        offline=(self.mac,) if offline else (), protected=(self.mac,) if protected else (),
                        reliable=True, protection_complete=True),
            clients=clients, entry_id=self.entry_id,
        )


def load_local_trial(entry_id, logger):
    """No permit is shipped in Git. Malformed/unreadable permits never enable trial execution."""
    path = Path(__file__).with_name("cleanup_trial_scope.json")
    try:
        with path.open(encoding="utf-8") as file:
            data = file.read(8193)
        if len(data) > 8192:
            raise ValueError("Field trial permit too large")
        return FieldTrial.load(json.loads(data), entry_id)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, TypeError):
        logger.warning("TP-Link local cleanup trial permit rejected")
        return None
