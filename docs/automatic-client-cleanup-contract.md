# Automatic client cleanup — development contract (HA-TP-03)

Status: implementation contract, 2026-12-27. HA-TP-04a decision engine and persistence implemented in isolation; integration qualification pending. Rule 2 activation blocked pending inventory qualification.

## Baseline and scope
Integration 2.54.0, commit 4f81c39e2117af163682f85ea615c6d4b2dcf13a; tplinkrouterc6u 5.48.0. Single development branch dev/automatic-client-cleanup. Installed integration previously observed at 2.53.0 / library 5.47.0; regression comparison remains required. Cleanup concerns Home Assistant registry entries, not deletion of router records. No router configuration writes.

## Functional requirements
- R1: optional automatic cleanup of unicast locally administered MAC clients continuously observed offline for more than 24 hours (default; configurable). No user-maintained allowlist required. U/L bit is a heuristic, not proof of randomization. Start timer on first reliable offline observation, reset on confirmed online, persist per config entry and normalized MAC. Do not infer historic offline duration at initial activation or count unobserved intervals as confirmed offline; suspend/requalify after failed observations or restart.
- R2: independently optional reconciliation on the first successful authoritative complete inventory that confirms a client no longer exists on the router, regardless of MAC type. No 24-hour delay. Ordinary absence from online status is not proof. Unsupported, incomplete, malformed or failed inventory must never authorize R2.
- Both disabled by default; simulation reports candidates, rule and protection reasons without registry mutations. Activation requires qualification and explicit user choice.
- R1 suppression must prevent offline clients from being recreated by trackers, sensors or switches; clear suppression on confirmed reconnection. R2 must not recreate absent clients from stale cached state. Preserve normal discovery of returning clients.

## Common safety contract
Scope by config entry and verified client identity; normalize and validate MACs, reject ambiguous/multiple identities. Protect router, mesh infrastructure (including restored nodes), active clients, DHCP reservations and blocked clients. Unknown protection data must fail closed. Preserve shared devices and other integrations' entities; detach only this entry where supported and safe, otherwise skip. Protect user-customized or referenced entities/devices where safe removal cannot be established; never edit automations or dashboards to enable cleanup. Revalidate candidates immediately before mutation; serialize cleanup with polling and lifecycle changes. Use supported HA registry APIs, not .storage edits. Avoid repeated reloads; ensure in-memory platform tracking is consistent. Log decisions without credentials; persist minimal state, remove it when entry removed. No destructive operation during simulation.

## Evidence and limitations
- Integration __init__.py: _device_macs, _protected_macs, _is_mesh_node_device, _schedule_reload_after_removal; device_tracker.py: async_prune_unlisted_clients, update_items, last_seen. Existing protection includes inactive status devices; last_seen is updated even for inactive rows and initialized at creation. Neither is sufficient unchanged.
- Library source: https://github.com/AlexandrErohin/TP-Link-Archer-C6U/blob/v5.48.0/tplinkrouterc6u/client/c6u.py (blob 7f89ffa4f5dcdd23315e88706301a19e07a00d57). Lines 588–593 discard history-only zero-onlineTime rows; lines 613–618 mark lingering primary rows inactive. MLO filtering also exists. status.devices is not an authoritative historical inventory.
- Read-only BE800 diagnostics TP-03b.1, 2026-12-27 10:48:29 UTC and 17:15:47 UTC, before/after manual Tether offline-client cleanup: primary 45/45, Smart Network 48/48, IMB 48/48, ARP 51/51, NAT 48/48, DHCP 49/50, consolidated 53/54. Both 10/11 API successes; NETWORK_MAP ClientError; logout successful. Aggregate counts cannot establish individual MAC membership or prove Tether inventory equivalence. HA registry observed 124 previously and 105 after; causality not established.
- R2 remains blocked: no qualified complete inventory source. Do not substitute union of online/ARP/DHCP sources or a timeout. Ask upstream about historical inventory if needed; no renewed Tether reverse engineering planned.
- R1 can proceed subject to reliable offline evidence and protection qualification.

## Acceptance tests (not yet executed)
1. Defaults preserve existing behavior; independent options and simulation are non-destructive.
2. R1: valid local unicast vs universal/multicast/invalid MAC; before, exactly at, and after threshold; reconnect resets; restart persistence; failed/partial polls and unknown status never authorize removal.
3. R2: authoritative complete absence immediate for local and universal MAC; offline but retained client preserved; unsupported/partial/error/ambiguous inventory never deletes; no delay or R1 dependency.
4. Both: router, mesh, reservations, blocked, active, shared, referenced and ambiguous devices protected; other config entries untouched; disabled entities considered; no router writes.
5. Lifecycle: concurrent poll/reload, returning client, suppression across platforms, no repeated removal/reload loops, persistence migration and entry removal.
6. Existing tracker allowlist, mesh, sensors, access control, offline timeout and manual removal regression tests. Run local tests before intentional CI delivery; qualify simulation on real HA before enabling deletion.
7. R2 must remain unavailable for live deletion until positive controlled inventory evidence distinguishes retained offline from manually deleted clients.

## HA-TP-04a — Decision engine and persistence

See [HA-TP-04a development record](automatic-client-cleanup-ha-tp-04a.md) for implementation, local evidence, limitations and the next step. No production changes or integration qualification are claimed.

## Next step
HA-TP-04b: qualify and wire the R1 observation/protection adapter and shared safe-removal mechanism. Integrate per-entry storage lifecycle and platform suppression; expose independent options and simulation before any live removal. Keep R2 gated. Complete baseline regression comparison and full local regression tests before intentional CI qualification.
