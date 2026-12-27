# Automatic client cleanup — development contract (HA-TP-03)

Status: implementation contract, 2026-12-27. HA-TP-04a decision engine and persistence implemented in isolation; integration qualification pending. Rule 2 activation blocked pending inventory qualification.

## Baseline and scope
Integration 2.54.0, commit 4f81c39e2117af163682f85ea615c6d4b2dcf13a; tplinkrouterc6u 5.48.0. Single development branch dev/automatic-client-cleanup. Installed integration previously observed at 2.53.0 / library 5.47.0; regression comparison remains required. Cleanup concerns Home Assistant registry entries, not deletion of router records. No router configuration writes. The user confirmed that a successfully cleaned client must disappear from the HA device list and that all its entry-owned client entities must be removed from the entity registry (including disabled entities); merely marking offline, hiding or disabling does not meet acceptance. Only internal per-entry MAC history/exclusion remains. Shared or otherwise protected devices are skipped rather than partially deleted.

## Functional requirements
- R1: optional automatic cleanup of unicast locally administered MAC clients continuously observed offline for more than 24 hours (default; configurable). No user-maintained allowlist required. U/L bit is a heuristic, not proof of randomization. Start timer on first reliable offline observation, reset on confirmed online, persist per config entry and normalized MAC. Do not infer historic offline duration at initial activation or count unobserved intervals as confirmed offline; suspend/requalify after failed observations or restart.
- R2: independently optional reconciliation on the first successful authoritative complete inventory that confirms a client no longer exists on the router, regardless of MAC type. No 24-hour delay. Ordinary absence from online status is not proof. Unsupported, incomplete, malformed or failed inventory must never authorize R2.
- Both disabled by default; simulation reports candidates, rule and protection reasons without registry mutations. Activation requires qualification and explicit user choice.
- Shared rediscovery policy (approved extension to HA-TP-04a): a single per-router diagnostic switch, "Allow rediscovery of removed clients", ON by default, independent of both cleanup rules and simulation. Confirmed automatic removals enter a persistent exclusion list. ON releases an excluded MAC only after a new reliable observation confirms it online; OFF retains exclusions even for online clients. Offline or unobserved excluded clients remain excluded in both modes. Previously released clients are not retroactively excluded when switching OFF; new clients and new MAC addresses follow normal discovery. Apply exclusions consistently across trackers, sensors and switches, without modifying network access, router blacklist or existing entities as a side effect of toggling.
- Positive independent protection (router, mesh, reservation, blocked, registry safety) overrides exclusion in both switch positions; online status alone still vetoes deletion but is not such an override. Apply fresh protection and online evidence before discovery. Unknown protection never authorizes removal, and infrastructure must not be hidden by an exclusion.
- The switch setting must persist per config entry; the exclusion list and distinct cleaned-MAC history persist independently of rule activation and simulation. Simulation adds no removals or new exclusions; previously committed exclusions still follow the switch. R2 must not recreate absent clients from stale cached state; it stays gated.
- Three read-only diagnostic sensors: number of distinct MACs ever automatically cleaned for this entry (not number of removal events), currently excluded MACs, and currently excluded MACs confirmed online. The last is unavailable until a reliable observation and after a failed observation or pause. History and exclusions are removed with the config entry; no per-MAC control is in scope.

## Common safety contract
Scope by config entry and verified client identity; normalize and validate MACs, reject ambiguous/multiple identities. Protect router, mesh infrastructure (including restored nodes), active clients, DHCP reservations and blocked clients. Unknown protection data must fail closed. Preserve shared devices and other integrations' entities; detach only this entry where supported and safe, otherwise skip. Protect user-customized or referenced entities/devices where safe removal cannot be established; never edit automations or dashboards to enable cleanup. Revalidate candidates immediately before mutation; serialize cleanup with polling and lifecycle changes. Use supported HA registry APIs, not .storage edits. Avoid repeated reloads; ensure in-memory platform tracking is consistent. Log decisions without credentials; persist minimal state, remove it when entry removed. No destructive operation during simulation.

## Evidence and limitations
- Integration __init__.py: _device_macs, _protected_macs, _is_mesh_node_device, _schedule_reload_after_removal; device_tracker.py: async_prune_unlisted_clients, update_items, last_seen. Existing protection includes inactive status devices; last_seen is updated even for inactive rows and initialized at creation. Neither is sufficient unchanged.
- Library source: https://github.com/AlexandrErohin/TP-Link-Archer-C6U/blob/v5.48.0/tplinkrouterc6u/client/c6u.py (blob 7f89ffa4f5dcdd23315e88706301a19e07a00d57). Lines 588–593 discard history-only zero-onlineTime rows; lines 613–618 mark lingering primary rows inactive. MLO filtering also exists. status.devices is not an authoritative historical inventory.
- Read-only BE800 diagnostics TP-03b.1, 2026-12-27 10:48:29 UTC and 17:15:47 UTC, before/after manual Tether offline-client cleanup: primary 45/45, Smart Network 48/48, IMB 48/48, ARP 51/51, NAT 48/48, DHCP 49/50, consolidated 53/54. Both 10/11 API successes; NETWORK_MAP ClientError; logout successful. Aggregate counts cannot establish individual MAC membership or prove Tether inventory equivalence. HA registry observed 124 previously and 105 after; causality not established.
- R2 remains blocked: no qualified complete inventory source. Do not substitute union of online/ARP/DHCP sources or a timeout. Ask upstream about historical inventory if needed; no renewed Tether reverse engineering planned.
- R1 can proceed subject to reliable offline evidence and protection qualification.

## Acceptance tests (full integration qualification pending)
1. Defaults preserve existing behavior; independent options and simulation are non-destructive.
2. R1: valid local unicast vs universal/multicast/invalid MAC; before, exactly at, and after threshold; reconnect resets; restart persistence; failed/partial polls and unknown status never authorize removal.
3. R2: authoritative complete absence immediate for local and universal MAC; offline but retained client preserved; unsupported/partial/error/ambiguous inventory never deletes; no delay or R1 dependency.
4. Both: router, mesh, reservations, blocked, active, shared, referenced and ambiguous devices protected; other config entries untouched; disabled entities considered; no router writes.
5. Lifecycle: concurrent poll/reload, returning client, suppression across platforms, no repeated removal/reload loops, persistence migration and entry removal.
6. Existing tracker allowlist, mesh, sensors, access control, offline timeout and manual removal regression tests. Run local tests before intentional CI delivery; qualify simulation on real HA before enabling deletion.
7. R2 must remain unavailable for live deletion until positive controlled inventory evidence distinguishes retained offline from manually deleted clients.
8. Rediscovery switch ON/OFF, reliable reconnection, offline and unobserved exclusions, no retroactive re-exclusion, new clients, protection overrides, restart and independent rule/simulation state. Verify persistent switch setting and three diagnostic sensors, including unavailable online count on failed observation. No router writes.

## HA-TP-04a — Decision engine and persistence

See [HA-TP-04a development record](automatic-client-cleanup-ha-tp-04a.md) for implementation, local evidence, limitations and the next step. No production changes or integration qualification are claimed.

## HA-TP-04b.1 — Observation adapter and read-only safety preflight

See [HA-TP-04b development record](automatic-client-cleanup-ha-tp-04b.md). Optional collector capture is implemented and unit-tested, with no additional router requests in the tested scenarios. The collector capture is now bound to the coordinator lifecycle (HA-TP-04b.2a below); no registry mutation path has been enabled. A qualified active-client view can establish R1 offline evidence for absent clients, independently of R2's complete historical inventory; neither coverage claim may be assumed from get_status success alone.

## HA-TP-04b.2a — Polling lifecycle

Fresh capture is published only after the router session completes, under the existing polling lock. Pause, failed attempts (including logout), control operations, cancellation and unload invalidate evidence and break continuity. Qualification of status, online coverage and each protection source remains explicitly gated. See the HA-TP-04b record for isolated local tests and limitations.

## HA-TP-04b.2b — Physical registry deletion and journal (implementation)

Added a registry adapter using the public HA device/entity registry API, and an isolated removal transaction with a durable per-entry intent/receipt journal. The executor checks scope, MAC identity, related devices and the exact entity set, removes all owned entities (including disabled entities) and then the device, and verifies absence. The executor is not invoked by the coordinator. Reference/customization clearance, durable registry reconciliation, runtime persistence and discovery suppression remain qualification gates. See the HA-TP-04b record.

## Next step
HA-TP-04b.2c: integrate the qualified reference/customization checks and removal transaction with the engine, entry storage lifecycle and coordinator. Reconcile pending receipts and already suppressed MACs against registries on startup, including registry persistence lag. Keep the live executor closed until all gates pass. Integrate platform suppression, independent options, simulation, persistent diagnostic rediscovery switch and three diagnostic sensors before any live removal. Keep R2 gated. Complete baseline regression comparison and full local regression tests before intentional CI qualification.
