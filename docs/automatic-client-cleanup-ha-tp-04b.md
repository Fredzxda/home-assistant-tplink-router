# HA-TP-04b — Coordinator observations and common safe-removal mechanism

Date: 2026-12-27. Branch: dev/automatic-client-cleanup. Parent: 56dc81007576b4269752e8cb926d20005d681f28. Integration 2.54.0.

## HA-TP-04b.1 — Implemented, isolated local tests passed

- Added `cleanup_observation.py` with immutable polling evidence, protection evidence and entry-scoped registry facts. `PollCapture` snapshots boolean activity and normalized identities before they can be changed by later discovery. A completed collection and positive session/qualification flags are required. No inference from a missing row by default.
- Added optional `cleanup_capture` to existing `collect_status` and `collect_mesh_nodes` in coordinator.py. Reuse existing calls and keep their return tuple and fallback behavior. Mesh failure returning [] and blacklist failure retaining cached values do not become positive fresh protection evidence. A genuine fresh empty list is distinguishable. Skipped/unsupported/failed/malformed reads are unknown. No extra router requests in the tested collection scenarios.
- Builder requires matching config-entry identity and router LAN MAC; invalid/duplicate/multiple MAC, device or entity identities invalidate the observation. The engine now distinguishes incomplete protection evidence and per-client unknown registry safety from positively established protections. A positive protection may override an existing exclusion; uncertainty is not positive protection. Online status is still a deletion veto, not an independent exclusion override.
- Added `cleanup_removal.py`: read-only plan from a current live R1 decision and initial/fresh evidence. Reject simulation, stale decisions, wrong entry, changed entity/device identity, active or no-longer-confirmed-offline clients, protection or unknown safety. Return only the exact device and entity IDs. No registry mutation or suppression recorded by planning. R2 cannot produce plans.

## Important boundaries and decisions

- The R1 offline condition and R2 inventory condition are different. Library v5.48.0 c6u.py lines 588–593 discard history-only zero-onlineTime rows, lines 613–618 can explicitly mark an existing row inactive, and some optional reads fail internally without exposing the failure. The default adapter considers only explicitly inactive rows. A separate online_coverage_qualified flag allows absence from a positively qualified complete *active-client* view to count for R1; it never qualifies historical inventory for R2. Both qualification flags must be provided by the caller and default use is closed. No coverage qualification for the real BE800 is claimed. Without this qualification, clients disappearing from status may not become R1 candidates. Do not resume Tether investigations.
- Fresh API response alone is not proof of completeness or correct identity. Inspect library/provider semantics and controlled observations before assigning positive coverage or source qualification, including MLO and optional API failure. A source that internally returns [] on failure cannot be treated as known empty merely because the wrapper succeeded. Disabled/unsupported protections remain unknown until qualified as inapplicable. The collector currently observes only the reads already enabled by the existing integration.
- The RegistryEvidence facts are a contract for the upcoming HA registry adapter, not yet derived from actual HA registry APIs. Unknown ownership, references/customization or unsupported checks must not be coerced to false/clear. Preserve disabled entities and shared/foreign devices. The planner relies on the future caller to supply truly fresh serialized evidence and is not authority to delete.
- No changes to _async_update_data, setup/unload/remove-entry, discovery platforms, configuration, switch or sensors in this substep. Capture parameter is optional and not invoked by existing callers. No code path calls the removal planner in production. No modification to installed Home Assistant, router settings, version or main.

## Actual local verification before branch delivery

Local Python 3.13.5, pytest 9.0.2. Direct Git checkout attempted; failed to resolve github.com. GitHub connector read/write is available. Reused the isolated HA-TP-04a workspace; four baseline Python blob hashes matched parent. Re-ran previous suite: 51 passed. Created a separate scratch workspace with the new pure modules and a local collector harness containing the exact changed collector function slice, deferred annotations and a minimal safe_call implementation with the baseline fallback semantics. Mocked router, not actual HA or tplinkrouterc6u runtime.

```text
python -m pytest -q -p no:cacheprovider
100 passed in 0.15s
python -m compileall -q custom_components tests
PASS (scratch workspace)
120-character line length check: PASS (scratch workspace)
```

49 new cases: activity normalization/ambiguity, status and coverage gates, protection completeness, per-client uncertainty, entry/router identity, restored mesh/shared/customized/referenced safety facts, exclusion override, stale and changed candidate preflight, fresh vs cached/failed/skipped collector reads, preserved call sequence and payload, failed session and immutable snapshots. Original 51 cases still pass.

Git blob identity checked between local files and prepared GitHub objects:
- client_cleanup.py: 702d21b8ff4c9eac05a355dba4b3ad0a88295c6c
- cleanup_observation.py: e6fb73516e9fbeef14100b22eccbc2853db1e341
- cleanup_removal.py: 6fb325270e7524b2fd0872ddfe52a53cba123c16
- test_cleanup_observation.py: c9ba85e1bff8157ead8fa6d623a1bba31ba73c6a
- test_cleanup_capture.py: d11e29bf0d752cb876dc24e2f9fb63e1155c6c3f
- coordinator.py exact collector slice (collect_mesh_nodes through collect_status): parent blob identity 6576f05022ee800c5f865abc116cbd0f50580355; amended slice 66fb96933c8b97cdee041e88dca955c3dffa68ef. These slice hashes matched remotely; the complete coordinator module was not executed in this harness.

Limitations: no full HA/Python 3.14 integration regression suite, real registry/reference checks, full-module coordinator runtime, or flake8 execution. Existing requirements_test.txt pins tplinkrouterc6u 5.46.0 while manifest pins 5.48.0. Resolve before full qualification. No intentional CI dispatch; existing branch-push workflows may run automatically. Do not interpret these tests as acceptance of live cleanup.

## Resume — HA-TP-04b.2

1. Bind capture to _async_update_data and invalidation on errors/retries, pause and lifecycle; preserve normal polling and avoid extra router requests. Establish explicit R1 status/active coverage and protection-source qualification separately, with read-only evidence and no Tether investigation.
2. Implement actual HA registry adapter using supported APIs, including config-entry scope, entity identity, disabled entities, restored mesh, reference/customization safeguards. Incomplete proof remains a veto. Add per-entry Store lifecycle and bounded write strategy.
3. Implement serialized preflight/revalidation and durable removal/suppression transaction recovery before registry mutation; apply cross-platform exclusion checks before discovery and restoration. Wire config options and diagnostics including persistent global rediscovery switch, with R2 gated.
4. Run full local regression with the manifest library version, then intentional CI and real HA simulation qualification. No deployment until qualified.


## HA-TP-04b.2a — Coordinator lifecycle (implemented 2026-12-27)

Parent: 49dd538413630fd23ea67f22df008779f0ce172e.

### User clarification

A cleaned client must be genuinely removed from the HA device registry and all owned client entities from the entity registry, including disabled entities. Hiding, disabling or simply setting not_home is not cleanup. Only the internal per-entry MAC exclusion/history remains; shared/protected clients are skipped. No network access change or router deletion.

### Implementation

- `CleanupPollState` owns the current immutable poll evidence and a continuity generation on the event loop. Each executor attempt gets its own capture; a late completion after pause, stop, failure or a replacement attempt cannot publish.
- Existing coordinator now initializes that state and passes capture to the existing collector. Publication happens inside the existing lock after successful collection and session completion, before normal listeners. No additional router requests introduced. A normal new poll expires old evidence without breaking continuity.
- Failed authorization/collection, failed logout, cancellation, pause, unload and serialized router control requests invalidate evidence and increment continuity generation. Normal status behavior after a failed logout remains unchanged; only cleanup evidence is discarded. The existing scan switch continues using scan_stopped_at, now a property that invalidates on pause immediately.
- Explicit qualification is required at readout: status, coverage of active clients and each protection source are separate gates, closed by default. A raw successful result alone cannot authorize removal. The upcoming runtime must compare continuity generation with its last processed generation and invalidate the engine across a break, then process a fresh observation once per poll. No live engine consumer yet.
- Core 2026.12.0 source reviewed: device_registry.async_remove_device also removes child devices and unlinks via_device relationships; entity_registry.async_remove removes active registry entries but retains HA's standard deleted-entry tombstones. Therefore the next adapter must protect parent/child devices, composite/split identities, cross-entry ownership and all disabled/foreign entities before deletion. HA's standard internal tombstones are not visible devices; do not edit HA storage files. Core search/related uses automation/script/group/person/scene helpers, but it does not by itself establish absence of dashboard/dynamic references. Keep unknown safety as a veto; no production mutation yet.

### Actual local verification

Direct git ls-remote failed with DNS resolution for github.com. GitHub connector read/write verified. Local Python 3.13.5, pytest 9.0.2; Home Assistant, tplinkrouterc6u and flake8 are not installed. Created a scratch namespace-package harness with the existing PollCapture/ProtectionRead/PollEvidence slice and MAC normalization, exact amended coordinator lifecycle methods (mocked collector and other dependencies), and the three new files.

```text
python -m pytest -q -p no:cacheprovider
15 passed in 0.06s
python -m compileall -q custom_components tests
PASS (scratch harness)
120-character line length check: PASS (three new files)
```

Seven state tests and eight lifecycle tests cover explicit source qualification, snapshot expiry, continuity, retry, logout failure, cancellation, pause, unload, router control invalidation, late executor result, malformed status and fresh/unknown distinction. Mock success used one authorization, one collection and one logout. Existing full suite not rerun this turn; do not add these counts to earlier results as a new verified total.

Local git blob identities matched prepared GitHub objects:
- cleanup_poll.py: 1875801622fb3ee10232434939ea362978beaa4f
- test_cleanup_poll.py: 58911f94784dd27718c65e5d4b2ea124ae63f48b
- test_cleanup_coordinator_lifecycle.py: 208bfe574fe329fe31d479d63689eb9280b7a72e
- coordinator lifecycle property/request/control slice: 7c143ac4e0cc178e5a28b50286c4e1126faf8b93
- coordinator _async_update_data slice: b1a42f7aeac5f95d23b5afe5450b3032a4cd34bc
- existing capture slice (plus one terminal newline for comparison): 78661b9954960261b9b904910a2df4bc9e72566a

Full coordinator module, actual router, HA registry, HA 3.14 dependency environment and full regression suite not tested. No intentional CI dispatch, no deployment, no change to main, no R2 investigations.

### Resume — HA-TP-04b.2b

Implement actual HA registry evidence and physical deletion transaction, including persisted pending intent and recovery from interruption, with final revalidation and proof that device and all owned entities disappear. Do not call mutation until scope, reference protection, suppression and persistence are qualified. Wire lifecycle of Store, simulation, independent options, rediscovery switch and diagnostics; qualify R1 active-client coverage and protections separately. Keep R2 closed. 


## HA-TP-04b.2b — Physical deletion and journal (implemented, isolated tests)

Parent: a24db98b2bc4d34085ff6d3b31028d68410faafd.

- `cleanup_registry_delete.py`: read-only adapter for the existing RegistryEvidence contract; verifies MAC identity, per-entry ownership, tracker/blocked-switch/Wi-Fi sensor identity, restored mesh markers, shared/composite devices, children and via-device relationships, visible customization flags, and includes disabled entities. Reference evidence is provided by an explicit callback. No negative reference or customization clearance is assumed by default; renamed entities and external references remain unqualified. The caller must pass the entry router identity and actual Wi-Fi keys from the existing tracker helper.
- The deletion implementation calls entity_registry.async_remove for every exact owned entity, checks absence, calls device_registry.async_remove_device, then verifies that the device, MAC lookup and planned entity IDs are absent from the active registries. It does not merely set not_home, hide, or disable. Scope and device/entity identity are checked again before the first removal. No router writes, no modification of automations or dashboards. Standard HA deleted-entry tombstones are not visible devices and remain under HA ownership.
- `cleanup_transaction.py`: per-entry private HA Store journal (tplink_router.cleanup_removal.<entry_id>, version 1). Default live gate closed. Save intent before mutation; revalidate again after the asynchronous write; no await between final revalidation, physical removal and absence check. Persist a removal receipt only after observed absence. Finalization requires an idempotent async callback to durably persist confirmed history/exclusion before clearing the receipt. An interrupted or partial intent stays pending and is not automatically replayed. A completed receipt can be finalized after checking absence again. Config-entry removal method provided, not wired yet.
- Caller is responsible for a shared lifecycle lock, suspending discovery throughout the transaction, freshly evaluating the engine's live decision and all protection/reference checks immediately before mutation, and idempotent confirmed state persistence. The module is not invoked in the live integration.
- Reviewed HA Core registry source at 2026.12.0 and checked the same main-device APIs/child lookup/composite support exist at minimum supported 2026.9.0. Core BaseRegistry uses delayed persistence (10 seconds in normal running state, 180 seconds during startup). The journal receipt proves in-memory absence, not atomic persistence of the HA registries. A crash after clearing the receipt could restore an old HA registry snapshot. Therefore reconcile persistent exclusions and pending receipts with actual registry state before enabling discovery on startup; report an inconsistency and do not blindly repeat deletion. No forced private storage flush or direct .storage edit. This remains a live qualification gate.

### Actual local verification

Direct git ls-remote failed (Could not resolve host: github.com). GitHub connector read/write verified. Python 3.13.5, pytest 9.0.2; Home Assistant, tplinkrouterc6u and flake8 not installed. Used a scratch namespace-package harness with the exact canonical_mac implementation (parent blob 7258ea5fd163acdae34a17546f3edbc38b839d21) and minimal reproductions of the existing RemovalPlan, RegistryClient and RegistryEvidence dataclass fields. The new implementation files and new test file were executed verbatim with simulated HA registry and journal backends.

```text
python -m pytest -q -p no:cacheprovider
25 passed in 0.08s
python -m compileall -q custom_components tests
PASS (scratch harness)
120-character line length check: PASS (three new files)
```

Cases: physical removal of active and disabled entities, closed gate, revalidation after journal save, failed intent/receipt/history save, partial entity deletion, restart recovery, foreign/shared/composite/child/via identity checks, changed entity set, malformed plan, journal removal, registry reference/customization uncertainty and positive protections. No real HA registry, HA Store, full previous suite or flake8 execution. Prior test totals are historical, not re-executed in this step.

Local git blob hashes matched the prepared GitHub blobs:
- cleanup_transaction.py: c206de0742260cd5a3d204ed61ba02e2284fce56
- cleanup_registry_delete.py: 9932eaaa793262223011602b024fc55a291abb06
- test_cleanup_transaction.py: 9b9bbe1ca8141038e8b97d6beb9707973c91d215

### Resume — HA-TP-04b.2c

Wire the coordinator consumer, per-entry Store and journal lifecycle; establish actual reference/customization checks (including renamed IDs), qualified active-client/protection coverage, and idempotent history persistence/recovery. Reconcile delayed HA registry persistence at startup before platform discovery. Provide uniform suppression on tracker/sensor/blocked-switch discovery and restoration, and reuse the existing debounced reload or equivalent safe in-memory eviction. Expose rule options, simulation, persistent global rediscovery switch and diagnostics. Keep destructive calls disabled until complete qualification. R2 remains blocked; no Tether investigation, deployment, release, version change, intentional CI dispatch or main change.


## Upstream synchronization — v2.55.0 (2026-12-29)

User requested upstream integration before HA-TP-04b.2c. Official release published 2026-12-28 13:12:38 UTC: https://github.com/AlexandrErohin/home-assistant-tplink-router/releases/tag/v2.55.0.

- Original base: 4f81c39e2117af163682f85ea615c6d4b2dcf13a (2.54.0).
- Fork head before merge: 7f946dc055f7c33858b1efc4229a3d5770ed9f80, including both recent BE800 incident/roadmap documentation commits.
- New tagged upstream commit: f0fbdce9fe394d2e9bcc53d8e423756132cf1670.
- Two-parent merge: de4b3b09204e6e16f8da7a542e19ce1c5a0dd1aa, tree e486f722a57c3d045ae816b73ce139c2c187116f. Recursive three-way tree comparison: 23 upstream paths, 18 fork paths, zero overlaps, 89 files in merged tree; all fork-specific blobs preserved byte-for-byte, all upstream changes match tag. No rebase or force-push. Main and installed HA untouched.
- Integration 2.55.0, library 5.49.0. Align requirements_test.txt from 5.46.0 to 5.49.0 so subsequent tests exercise the production dependency. Keep other pins unchanged. Historical test results under previous baseline are not renewed by this merge.
- Integration changes: LTE/NR cell identifiers, Basque translations, stable object IDs and upstream sensor/config-flow tests. No upstream change to coordinator, cleanup-specific modules, device tracker or access-control platform files. All 15 locale JSON objects parsed, same leaf-key sets as English, both new sensor names present in every locale. Include Basque when adding future configuration and diagnostics translations.
- Library source comparison v5.48.0 to v5.49.0: TplinkBaseRouter.get_status, get_mesh_nodes, get_mesh_clients, get_ipv4_reservations, _load_ipv4_reservation_rows, get_blocked_devices and logout bodies unchanged; SG supports/request transport changed; Deco get_mesh_clients added and may skip a failed AP. New LED/VPN/DHCP-write handling, no qualified historical inventory source established. No change to R1 evidence qualification or R2 gate. Requalify transport/optional-source behavior on the new pin; do not treat successful partial mesh client lists as complete.

### Verification performed before publication

GitHub connector read/write, immutable tag and merge-parent checks, exact recursive tree union and locale validation passed. Local checkout attempt failed DNS (github.com); local Python 3.13.5, pytest 9.0.2; Home Assistant, tplinkrouterc6u and flake8 absent. Executed four upstream LTE/NR value tests in an isolated harness with exact helper source and the nine serving-cell configurations used by those tests, using SimpleNamespace in place of HA entity descriptions/config classes. Git hashes matched upstream-extracted slices: helpers ee1fab061300c1808648daa1ebf75b2a71eec03d, selected configs bcaff162818e4fd142069a9b3e42e6ee255a6ae1, test slice ffee82d079bc0af0f23fd2753041c3184bffb794. pytest: 4 passed in 0.10s; py_compile: PASS. This is not a full integration regression or a test of the 5.49.0 library. Previous cleanup tests not rerun this turn. No intentional CI dispatch, no deployment.

### Resume

HA-TP-04b.2c unchanged in scope, now on 2.55.0 / 5.49.0. Run the full local regression with the aligned dependency in the correct Python/HA environment before intentional CI qualification. Keep physical deletion gated and retain all previously agreed BE800 diagnostic roadmap items.


## HA-TP-04b.2c.1 — Runtime observation and storage wiring (2026-12-29)

Parent: 91f8321a149c33e31b950151d432df8e899a1e03 (2.55.0 / 5.49.0).

- Added cleanup_runtime.py, with per-entry engine loading, journal startup check, registry evidence callback and qualified observation consumption. Setup initializes it after registering the router device, before platform forwarding. Coordinator calls it under the polling lock after capture completion and invalidates it on continuity breaks. No extra router query. Config-entry removal now removes both cleanup stores, not merely the Wi-Fi password change store.
- Conservative defaults: independent R1 and R2 flags false, simulation forced true, all runtime qualification flags false; no operational registry mutation call. Existing production behavior remains the intended default. Runtime reads internal data keys only; config UI and diagnostics not yet implemented.
- Startup suspends cleanup for any pending journal, any detected restored excluded device, incomplete registry evidence in the presence of exclusions, or storage/observation errors. Does not replay intents or finalize receipts yet; complete orphan-entity reconciliation remains necessary. This stage does not suppress normal discovery. Persistence is checkpointed at 300 seconds, with immediate saves for changed exclusion/history; continuity threshold chosen as twice the configured scan interval (minimum one second). These choices are provisional until qualification.
- Local git checkout failed DNS; Python 3.13.5, pytest 9.0.2. Exact runtime and test sources executed in a scratch namespace harness using minimal options/builder stubs and mocked engine, registry, persistence, transaction and polling boundaries. Ten tests passed in 0.16s; compileall and 120-character line length check passed for the new files. Verified GitHub blob hashes: runtime 37cbfae405b1b45adbb062b0efab7340bfe932fc; tests 2dd859f8f6438a5214af876a8c8b6ffce25d6283. This does not execute the real HA setup/coordinator hooks, actual registry, actual HA Store, library or prior full suite. No intentional CI dispatch, deployment, release or main change.

### Resume — HA-TP-04b.2c.2

Complete durable recovery, reference/customization/source qualification, common discovery filtering and safe in-memory eviction before connecting the mutation executor behind the live gate; expose config, rediscovery switch and three diagnostics. No live activation until real integration qualification. R2 remains blocked. Preserve the BE800 diagnostics roadmap.


## HA-TP-04b.2c.2 — Receipt recovery, shared discovery guard and positive references (2026-12-29)

Parent: 3c69057ee47a8346f720ce284e93883bb420a8c9. Baseline 2.55.0 / 5.49.0.

- Receipt recovery: the runtime now invokes RemovalTransaction.async_finish at startup for a journal in phase removed only. Absence of the exact device and entity IDs is required, together with a device lookup and scan of entry-owned client unique IDs for the MAC; checks are repeated by the existing journal finalizer before clearing the receipt. The engine can idempotently record a confirmed local-unicast MAC; history/exclusions are saved before clearing the receipt. This is completion of a prior confirmed deletion, not permission to initiate deletion in simulation. Intents without receipts, reappearing devices/entities and failed writes remain pending for review; no automatic deletion replay.
- Startup reconciliation now also checks matching active devices and orphan client entity identities, independent of display entity ID and disabled status. It supplements the entry-scoped registry evidence check. No registry mutation on startup. A missing, conflicting or unreadable registry suspends cleanup.
- Added a common client_discovery_allowed guard in cleanup_discovery.py. Wired into device_tracker setup restoration and update_items, sensor update_wifi_client_sensors, and access_control setup restoration and new blocked switch creation. Mesh tracking and router summary metrics are unchanged. Existing allowlist rules are retained. The guard checks only committed, durable exclusions; a fresh engine release does not take effect until saved. It is independent of R1/R2 and simulation flags. Positive router, mesh, reservation or blocked evidence bypasses filtering without altering persisted state; ordinary online status alone does not bypass the switch. Previously saved filtering survives a running storage error after successful startup.
- Discovery readiness is set only after successful startup reconciliation, and explicit discovery qualification defaults to false. With unresolved startup or malformed protection data the helper conservatively allows ordinary discovery rather than risk hiding infrastructure. This is a deliberate provisional choice, not complete live exclusion semantics: a previously excluded client may be rediscovered in those circumstances, or a stale positive protection may bypass the guard. Actual production suppression stays closed until safe handling and end-to-end testing are available. No in-memory entity eviction or reload is wired in this step.
- Added positive_reference / create_reference_reader with the same static-reference helpers used by HA Core search/related (automation, script, group, person, scene). Checked helper signatures in Core 2026.9.0. Checks include current entity IDs, registry UUIDs and current/legacy device IDs. Positive match protects; empty results and failed/unsupported checks are not negative clearance, including dynamic templates or dashboard references. Customization clearance remains false/unknown by default. Reference lookup is now connected to the registry adapter; performance and completeness need qualification. No user automation/dashboard edits.
- Neither live removal nor discovery qualification is enabled in the factory; all existing source gates remain false and simulation forced. R2 remains blocked. No additional router requests introduced by this change.

### Actual local verification

Direct git ls-remote failed DNS for github.com. GitHub connector read/write verified. Python 3.13.5, pytest 9.0.2; Home Assistant, tplinkrouterc6u and flake8 absent. Local scratch namespace contains the exact parent engine, MAC identity, transaction and prior runtime/tests (verified Git hashes), with modified engine, runtime, discovery/reference helpers and new tests. The builder is a minimal stub patched by the prior runtime tests, RemovalPlan a matching dataclass stub, registry and journal backends simulated (real transaction and engine code executed). New tests: 26 cases; prior runtime suite: 10 cases rerun.

```text
python -m pytest -q -p no:cacheprovider
36 passed in 0.31s
python -m compileall -q custom_components tests
PASS (scratch workspace)
120-character line length check: PASS (scratch workspace)
```

New cases cover receipt ordering, idempotency, ambiguous/returned registry state, write failure, orphan reconciliation, durable exclusion/release, switch OFF and reconnect, protected-source bypass, malformed/nonlocal receipt identities, running error and positive reference detection. Exact GitHub blob checks for tested code:
- client_cleanup.py: 6ee683f56bc70e480ba5d8adc61c99b0ead978d8
- cleanup_runtime.py: d48e793654c7b865775a960f539eecb30fc507a5
- cleanup_discovery.py: 829fafc280eb1a375f171c3a62d62771d1f96283
- cleanup_references.py: f33b7e06e2006b536419891031ada2402b8e950a
- test_cleanup_recovery_discovery.py: 31c962d8c5477b639d2bf267df44ddbf265f1c3f
- unchanged cleanup_transaction.py: c206de0742260cd5a3d204ed61ba02e2284fce56
- unchanged prior runtime test: 2dd859f8f6438a5214af876a8c8b6ffce25d6283

The three actual HA platform hook modules, Core helper calls, real Store and actual registry behavior were not executed here; the guard itself and receipt paths were tested. Full regression and flake8 still pending. No intentional CI dispatch, production change, version bump, release or main change.

### Resume — HA-TP-04b.2c.3

Connect the removal executor behind a closed qualification gate. Its final router evidence must be genuinely refreshed after journal intent persistence, not just reused from an earlier poll; registry checks and mutation must be serialized with lifecycle. Resolve startup conflict/malformed-protection handling and the in-memory eviction/reload behavior before enabling exclusion filtering. Qualify source completeness, references/customizations, then expose independent options, switch and diagnostics in all 15 locales. Preserve BE800 observational roadmap. No Tether investigation. 


## HA-TP-04b.2c.3 — Closed-gate removal consumer (2026-12-29)

Parent: e10f3be5aef15e6ea8b5578ca340df2100a4afdb. Baseline 2.55.0 / 5.49.0.

- Runtime now connects a live R1 decision to prepare_removal, the existing RemovalTransaction, the real registry removal callback, absence check, confirmed history persistence and existing debounced reload callback. A new CleanupQualification.live flag defaults false. Live execution requires rule 1, non-simulation, explicit live/status/discovery and all three protection-source qualifications, valid lifecycle and unchanged continuity. Factory still forces simulation and leaves all qualification flags false; positive reference reader/customization checks also remain conservative. No live operation is enabled.
- Transaction supports an asynchronous post-intent refresh before its final synchronous revalidation/mutation. Runtime always supplies that refresh. Strict read-only refresh uses an independent authorized session under the existing coordinator polling lock, reads mesh/reservations/blocked and finally activity status, uses no cached values, rejects failed read/logout, and does not publish to platform listeners. No additional read in normal polling or simulation. No router writes. Optional-source semantic qualification, especially library-internal fallback, is still required. It does not establish an atomic snapshot of router state.
- Recheck current registry identities and protections after the last await, reject changes in references/entities, reconnect, failed/partial observation, changed qualification, pause/unload, invalid continuity or a refresh window beyond the engine's maximum gap. Journal intent precedes extra session. Confirmed receipt is committed to persistent exclusions before journal clear and scheduling reload. Candidate gets a temporary in-memory hold while the transaction runs; release when no mutation has begun, retain if partial mutation/persistence error is possible. Unresolved intent on restart is not replayed.
- Provisional limit: at most one candidate per normal poll, one additional read-only session per attempt (three protection reads and one status read, plus login/logout; library methods may make multiple HTTP calls). Reuse existing reload debounce only after committed removal; no reload when a veto or failure occurs. **Throughput gate:** existing engine intentionally restarts all offline intervals on reload. With a 24h threshold this approach could remove only one client per interval if the reload occurs before the next poll. Must resolve using a bounded batch or safe in-memory eviction without resetting unrelated evidence; do not enable live as written. Startup conflict/malformed-protection behavior from .2c.2 also remains unresolved. Actual platform in-memory eviction, lock/unload races and registry persistence lag still require end-to-end tests.

### Actual local verification

Direct git ls-remote failed DNS for github.com. GitHub connector read/write available. Reused the prior scratch namespace workspace; restored the complete real cleanup_observation.py and cleanup_removal.py from the pinned parent and checked their Git hashes (e6fb73516e9fbeef14100b22eccbc2853db1e341, 6fb325270e7524b2fd0872ddfe52a53cba123c16). Verified parent runtime, transaction, engine and discovery hashes before edits. Python 3.13.5, pytest 9.0.2. Re-ran the 36 previous runtime/recovery tests plus 24 new cases with actual engine, observation builder, preflight, journal and runtime modules; simulated HA registry, router session, persistence and callbacks. No actual HA or library installed/tested.

```text
python -m pytest -q -p no:cacheprovider
60 passed in 0.46s
python -m compileall -q custom_components tests
PASS (scratch workspace)
120-character line length check: PASS (scratch workspace)
```

New cases cover intent/refresh/removal/persistence/reload ordering, closed live/simulation/source gates, reconnect and changed registry/qualification, timeout, pause, failure/cancellation, incomplete evidence, failed intent/receipt storage and partial mutation, strict session read order and logout failure. Git blob hashes of the four locally tested changed/new files matched prepared GitHub objects:
- cleanup_runtime.py: e6c635330a9fa7e45c85779f30a8ab1eb799df3f
- cleanup_transaction.py: 4a381d40ed60faf63c753e5c6d6aefc8e0d0cc04
- cleanup_refresh.py: 71b3c9b45305730280d4165c7a8ff42196ce6082
- test_cleanup_execution.py: 637fe049604bb8030ebb178f0c4a1a55eb0be04e

Actual HA setup/coordinator hooks are source-reviewed, not executed here. Full regression and flake8 remain pending. No intentional CI dispatch, production changes, version bump, release or main change. R2 remains blocked; no Tether investigation.

### Resume — HA-TP-04b.2c.4

Resolve throughput/reload resetting unrelated timers, exclusion handling on unresolved startup, malformed protection, in-memory lifecycle and full HA source/reference qualification before live activation. Wire independent options, simulation, rediscovery switch and three diagnostics (15 locales). Preserve BE800 diagnostics roadmap.


## HA-TP-04b.2c.4 — Targeted platform eviction and continuity (2026-12-29)

Parent: ce75f957b4fb43b90a268ec8b1fe50de76558585. Baseline 2.55.0 / 5.49.0.

- Automatic cleanup no longer schedules the existing full-entry reload. Per-coordinator CleanupPlatformCaches registers the three client-only platform caches at setup and unregisters at config-entry unload. On a committed removal it forgets only that canonical MAC (including its per-metric keys). Mesh, router/global metrics, unrelated clients and other entries are not evicted. Manual removal's existing reload path is unchanged.
- Inspected HA Core 2026.9.0 entity.py and entity_platform.py: registry remove events schedule entity teardown, which removes platform membership and eventually state. Use Core's normal removal path rather than call entity removal twice or modify private storage. A retirement hold blocks rediscovery, including positive protection bypass, until the removed entity IDs are absent from all integration platforms and HA states. The hold remains on cache eviction failure; cleanup suspends. Durable exclusion is independent of the hold. It applies after successful startup or on a startup review conflict when discovery has been qualified. Inconsistent restored registry records are not automatically deleted.
- Malformed protection rows no longer cause an unconditional discovery bypass for every excluded MAC; individually valid positive router/mesh/reservation/blocked identities still bypass durable filtering after teardown. No negative source qualification claimed. No change to R1 threshold or R2 gate. One candidate per normal poll remains the provisional load limit, with one additional strict read-only session per attempt. A successful removal no longer resets the timers of unrelated clients. A veto or failed observation still conservatively invalidates continuity.
- Current production factory still forces simulation, with status/discovery/live/source qualifications false. No actual automatic removals or new filtering enabled. Need real HA tests for asynchronous registry event delivery, pending entity-add jobs, state removal, renamed IDs, unload races and repeat discovery; the platform/state absence predicate alone does not prove that no queued addition exists. Retiring plans are process-local. Startup recovery and delayed registry persistence conflicts remain review-only. Do not claim that existing restored registry records disappear automatically.

### Actual local verification

Direct git ls-remote failed DNS for github.com. GitHub connector read/write verified. Python 3.13.5. Copied the previous scratch workspace with exact parent engine, runtime, journal, observation, preflight, discovery, reference and refresh sources (Git blob hashes verified). Executed the existing 60 runtime/recovery/execution cases (updated the removal callback fixture for eviction instead of reload) plus 8 new tests, with mocked router, registry, persistence, platform and state boundaries. Real engine/runtime/journal modules executed.

```text
python -m pytest -q -p no:cacheprovider
68 passed in 0.56s
python -m compileall -q custom_components tests
PASS (scratch workspace)
120-character line length check: PASS (five changed/new locally tested files)
```

New cases: MAC-specific eviction, per-entry isolation and unregister, platform AND state absence, two consecutive eligible clients removed on successive polls while preserving offline age, teardown hold overrides positive bypass until completion, cache failure hold, malformed row handling, retained exclusions on startup conflict. Exact tested Git hashes:
- cleanup_runtime.py: cb51776dcb2b74fac2c272913b42ef13776133ae
- cleanup_discovery.py: b21e75feacb31730ed702a03baa3778ad9e12796
- cleanup_platforms.py: 67901dfc44bc719ba407338bfcf6bed0ea677b4b
- test_cleanup_execution.py: 28c8d1340d7992040fa9c83507b207e23f2a97f4
- test_cleanup_eviction.py: 0be61ee025820fa3cb44aad1b94c0dab0d6b0379

Actual HA setup/coordinator/platform hook edits source-reviewed, not executed locally. Full non-regression, Flake8, actual HA and tplinkrouterc6u 5.49.0 qualification pending. No intentional CI dispatch, deployment, release, version bump or main change. No Tether investigation.

### Resume — HA-TP-04c

Wire user-facing options, switch and diagnostics in all 15 locales; qualification gates remain closed. Finish end-to-end HA platform and registry tests, reference/customization and router-source qualification, startup conflict policy, and full regression before live use. Keep BE800 diagnostic roadmap and R2 blocked.


## HA-TP-04c — Configuration and diagnostics (2026-12-29)

Parent: cd35237275fedd4fa698182e286bed00d711ace4. Baseline 2.55.0 / 5.49.0.

- Config/custom and options/init expose cleanup_rule1, cleanup_rule2, cleanup_simulation and cleanup_offline_seconds. Rule requests default false independently; requested simulation defaults true; threshold is positive integer seconds (86400 = 24h, matching existing configuration units). Existing entry data remains compatible. Simulation stays forced true by the production factory and live/status/source/discovery gates remain false. The request to disable simulation is stored but is not authorization for live deletion. UI explicitly states qualification restriction and R2 block.
- Added router-scoped diagnostic switch cleanup_rediscovery_allowed (ON by default). Changes are serialized with cleanup under the existing lock, stored in ConfigEntry.data and applied to the engine without touching offline timers or releasing MACs immediately. Options flow preserves the current switch value when submitting other fields. Entry update listener bypasses reload only when the isolated data change matches the runtime rediscovery flag. Real HA update-listener scheduling and concurrent configuration edits remain to be tested. No router write or refresh requested by the switch.
- Three diagnostic sensors use durable history/exclusion counts, and an unavailable online-exclusion count unless reliable online coverage is qualified. Invalidation notifies these sensors immediately without invoking client discovery listeners; listener errors are isolated. Cleaned-client sensor attributes expose requested/effective simulation, R1/R2 requests, R2 status, cleanup status and live qualification. No per-MAC data exposed. Entities are created only when the runtime exists and use stable English object IDs and localized names.
- Updated all 15 existing locales (ar,bg,cs,en,es,eu,fr,it,ja,nl,pl,pt,sk,sv,tr), 12 new leaf keys per locale (four fields in each form, three sensor names, one switch name). Parsed JSON and identical flattened key sets verified. Localized text drafted, no native-speaker review. README and UNRELEASED changelog updated; no release version change.
- Local checkout failed DNS. Python 3.13.5, pytest 9.0.2 available; HA, probatio, voluptuous and tplinkrouterc6u absent. Copied prior exact scratch workspace; verified parent runtime blob cb51776dcb2b74fac2c272913b42ef13776133ae. Executed prior 68 cases plus seven new preference/diagnostic cases; actual engine/runtime and pure preference helper, mocked HA boundaries. 75 passed in 0.41s; compileall passed; 120-character line length check passed for new/changed scratch files. Entity module compiled but not imported against actual HA. Added tests/test_cleanup_ui_ha.py for actual form serialization, entity IDs/categories/availability and translation coverage; those three tests are not executed locally, nor are actual platform/config-flow/setup hooks or full regression. Exact local hashes: cleanup_preferences.py aa96c9c12f60c746dfee928ba1ba84829e326785; cleanup_runtime.py e36d2131a3a7f2bed022fd6270f83b38e6aa33ac; cleanup_entities.py d576847c1757afa329a47b4f541539386df5d7b0; tests/test_cleanup_preferences.py 1d92c5f25c5c61624d84a5e2f73829b1eeaa8378.
- No intentional CI dispatch, main change, production deployment, release or router change. R2 remains blocked. No Tether investigation.

### Resume — HA-TP-05 (qualification)

Do not add further user-facing features before addressing the remaining qualification gates. Obtain an actual compatible local Python/HA/library environment, run full regression/flake8, then intentional CI. Verify actual HA platform/entity add/remove races, update listener behavior, registry/customization/reference safety and source completeness; qualify BE800 simulation before any explicit live approval. Do not equate this implementation with operational cleaning. Preserve the independent BE800 diagnostic workstream.


## HA-TP-05a — Direct field-test build preparation (2026-12-29)

User requested direct testing on the existing HA installation. Read-only MCP preflight confirmed HA Core 2026.12.3 running, one loaded tplink_router config entry, official Marketplace repository installed v2.55.0, compatible minimum HA 2026.9.0. Fork is public, detected as a custom integration but not currently registered. Latest full HA backup listed 2026-12-28 05:14 local (ced0b46c). No deployment, config entry modification, or restart yet. Source version changed to 2.55.0-dev.1 on development branch only; library remains 5.49.0.

The factory retains simulation and closed gates. Added a strictly observational field preview when R1 or R2 is requested and status remains unqualified. It summarizes existing captures without a new router request, does not call the engine to authorize decisions, and exposes no client MACs, credentials or exclusion changes. Unknown reads remain null rather than zero. Failure invalidates preview. Actual raw structural counts cannot prove offline continuity, complete association coverage or eligibility. This makes the initial trial useful while safety qualification is incomplete.

Local scratch source blobs matched pinned parent. Python 3.13.5: 77 tests passed (75 previous + 2 new), compileall and 120-character line length checks passed for changed/new Python files. HA-specific UI tests, full regression, actual library, flake8 remain unexecuted. GitHub direct checkout still failed DNS; GitHub connector read/write available. Exact tested source blobs checked before publication. No CI dispatch, main change, live removal authorization or rule 2 investigation.

Deployment path should preserve the existing config entry and the original v2.55.0 directory. Do not remove the integration or edit .storage. Do not reboot the NAS or HA VM. First observe startup, new diagnostics, field_preview and switch persistence; retain all protections and do not claim a simulated deletion candidate from unqualified capture counts.


## HA-TP-05a.1 — Manual cleanup button (2026-12-29)

Parent: 7ac373398711317dd11b256e9350fd4270e32f18. User reported the missing manual cleanup button and approved the proposed addition. Field installation of dev.1 was verified through HA MCP after a Core-only restart: manifest 2.55.0-dev.1, entry loaded, setup 6.94 s, 105 associated devices before and after, three cleanup sensors and rediscovery switch present, counters zero and online-excluded unavailable as expected. Logs: zero integration errors, one transient VPN SSL retry warning. Rule 1 and 2 still disabled at time of verification, effective simulation true, live qualification false. 101 trackers unavailable; two sampled histories already unavailable before installation, so full tracker regression not established.

- Added CleanupRunButton, diagnostic category, stable ID cleanup_run and localized names in all 15 existing locales. Uses normal coordinator async_request_refresh (debounced). Rejects requests with both rules off, paused fetching, stopped/unavailable runtime or a suspended cleanup. Runtime exposes read-only manual_cleanup_blocked property. No direct registry mutation or additional special-purpose router session. A request can be delayed/coalesced by the normal coordinator; it is not an immediate bulk delete. Existing one-candidate-per-poll limit, thresholds and gates unchanged.
- Manifest version 2.55.0-dev.2; library unchanged 5.49.0. No automatic deletion enabled. User-facing button errors currently English. Updated README, changelog, translations and HA-specific UI tests. The field preview remains unqualified and separate from the decision engine.
- Local tests: reused exact dev.1 scratch runtime and entity blobs; 77 previous cases passed before change, 86 passed after (9 new manual-request cases). compileall and 120-character checks passed in scratch workspace; GitHub exact tested blobs checked. The HA coordinator was mocked for manual refresh requests; actual entity import, debounce and button platform setup still need real HA validation. No intentional CI dispatch. Direct git checkout still fails DNS. Tests of actual HA UI, full regression and library remain pending.
- Tested changed/new blobs: cleanup_manual.py c77c95e75460f49a441a2084ab1da31371796e76; cleanup_runtime.py 49bbd7bb04828c50fc08769f991850783a7de3cb; cleanup_entities.py 0a41c44570dba6959f52250a4dad2842f249f46f; tests/test_cleanup_manual.py 3085e28a1ee958db5429fe3263953a89f33dcbe2.
- Resume: install dev.2 with rollback copy, restart Core only (no VM/NAS restart), enable R1 with simulation, test button and field diagnostics. R2 remains blocked. No live mutation or rule/source qualification changes.


## HA-TP-05a.2 — Automatic execution switch (2026-12-29)

Parent: bca5fdc60093c8a0e09562ce29bca03cf61838ec. User requested an on/off diagnostic control for automatic cleanup. User also pressed the manual button on dev.2; MCP confirmed the button press at 09:39:41 local, entry loaded, both rules disabled, effective simulation true, live qualification false, counters zero and field preview null. Websocket service log confirmed the expected refusal: Enable at least one cleanup rule in the integration options. No cleanup took place. No live HA changes made during this step.

- Added per-entry cleanup_automatic_enabled setting and diagnostic switch, default OFF, preserved across options edits. Switch applies under existing coordinator lock; ongoing transaction completes before the setting changes. OFF suppresses automatic removal only, preserving ongoing observation, ages, exclusions, history and manual action. ON permits ordinary poll-driven execution only when the existing live gates and rule are valid. Rediscovery policy is separate. Switch-only reload bypass extended to the two settings, checking runtime matches both. Rapid concurrent update-listener scheduling still needs real HA tests.
- Manual trigger now awaits Core async_refresh rather than debounced async_request_refresh. Reviewed HA 2026.12.3 update_coordinator.py: async_refresh acquires the shared debouncer lock and calls _async_refresh directly in the same task. Runtime holds manual permission only for this exact task, releases it in finally on success/failure/cancellation, rejects concurrent manual requests, and checks refresh failure. Ordinary scheduled polls cannot inherit the permission. No separate router or registry path; existing one-removal-per-poll limit remains. This replaces the earlier debounced-manual-request behavior. Actual HA button/refresh-lock interactions still untested.
- Automatic switch state added to cleaned-client diagnostic attributes; stable IDs and 15 locale labels. Version 2.55.0-dev.3; dependency 5.49.0 unchanged. No qualification flags changed, simulation still forced. R2 blocked. Existing disabled rule requests are not silently enabled by the new switch.
- Local scratch namespace copied from exact dev.2 files; Git blob hashes checked. Python 3.13.5, pytest: 94 passed in 0.63s (86 prior, eight new). Tests execute engine/runtime and manual scope with simulated registry, persistence, refresh and config entry. Cover automatic OFF with age retained and manual removal in qualified test only, task isolation, concurrent request refusal, cancellation cleanup, refresh error, simulation, switch persistence and save failure, option preservation. compileall and 120-character checks pass. Actual HA UI tests not run locally; direct git DNS still fails. All 15 locale keysets equal; actual HA setup/platform hooks source-reviewed. No intentional CI dispatch or live changes.
- Exact tested blobs: cleanup_preferences.py 99f415d3f4dcfbb7e94a35dd400f0a8a769d17f6; cleanup_runtime.py 3b7c1cdb0fb8a5daf011ff62e5980b4b92ac2af0; cleanup_manual.py 678745f6147e39c2f645eb200385460f177920b8; cleanup_entities.py 36dccbcf20c5a5bb21c72e4f9b71c5f81b69f75a; test_cleanup_execution.py 7d49f553e57206abc49af762b7657827442421a4; test_cleanup_manual.py 98066e89a26ab44bc770ab7b2c16c6aa678f71af; test_cleanup_automatic.py 42ed2fc23bda62b7bf91e703ac5b31f73cd594c9.
- Resume: install dev.3 with rollback copy and Core-only restart, enable R1 with simulation via options, leave automatic switch OFF initially, press manual button and verify field preview; exercise both switch positions and config persistence without reload. No real deletion before qualification.


## HA-TP-05a.3 — Notification feedback and production-style configuration (2026-12-29)

Parent: be5d6717f706743549e8f925200dda384385e6bd. Dev.3 field test verified loaded with automatic switch OFF, R1 enabled, R2 disabled and effective simulation true. Manual press 10:05:01 local accepted, no integration log errors found in recent window. Latest capture at 10:05:42: 48 reported online, 0 explicitly inactive, 0 inactive locally administered MACs, 2 mesh records, 19 reservations, 0 blocked records. The user reported no feedback. These raw counts are unqualified, not a count of eligible devices; do not infer zero candidates or complete online coverage.

- User requested native feedback with simulated device removal count, production-style labels and no R2 UI. Config/custom and options/init remove R2; both submissions discard any legacy R2 key, runtime forces rule2 false even on an existing legacy setting. Remove R2-specific public sensor attributes; preserve only the internal disabled seam and roadmap. R1 and simulation labels simplified in 15 locales. Requested/effective simulation remain distinguishable in diagnostics; production factory still forces effective simulation and qualification flags remain false.
- Added immutable CleanupReport, captured within the manual task's actual observation cycle, not from stale shared state after another poll. Skipped/no-observation cycle returns unknown count. Qualified evaluation counts eligible decisions, not cumulative cleaned MACs. Unqualified field preview reports indeterminate eligibility and raw online/inactive counts, never labels raw inactive count as simulated removals. Committed real removal reports one device (existing one-per-poll limit). Incomplete live operation does not falsely claim zero deletions. Manual button sends a persistent notification for its result or handled refusal. Automatic execution notifies only committed removals and new suspension status while automatic mode and R1 enabled. No ordinary periodic simulation notification spam. Same notification ID tplink_router_cleanup_<entry_id> replaces previous notification for each entry. Notification errors are isolated and logged. HA native notification center rather than Browser Mod-specific popup.
- Checked Core 2026.12.3 helpers/translation.py and persistent_notification/helpers.py signatures. Backend common translation strings loaded at startup with English fallback. Seven message keys in all 15 locales with matching placeholders and flattened key sets verified. No native speaker review. The actual HA loading of these translations and persistent notification creation remain field-test items.
- Local tests: exact parent scratch sources checked; 94 baseline passed, 102 passed after edits (8 new). Python 3.13.5, pytest 9.0.2; final run 0.44 s. compileall passed. Direct git checkout still fails DNS. Tests exercise actual runtime/engine/report formatter and simulated HA boundaries, not complete HA or library. Actual config schema tests updated but not executed locally. Verified tested blobs before branch update. No deliberate CI dispatch, no live installation changes, no actual deletion, no router writes. Dependency remains 5.49.0; manifest 2.55.0-dev.4.
- Resume: install pinned dev.4, no persistent local version copies (Git rollback, temporary staging only), restart Core only. Verify R2 absence, labels and French notification on manual press. Continue qualification of online coverage and registry/protection evidence; no live activation until those gates pass.


## HA-TP-05b.1 — Field evidence and same-poll registry comparison (2026-12-29)

Parent: 1e54b97a14d97efa0499dedb521aa221dab73d3f. Dev.4 loaded, no errors/warnings. User confirmed browser translation cache resolved after refresh and native French notification visible; the screenshot explicitly reports undetermined simulated eligibility with 49 reported online, zero explicit inactive. UI feedback verified visually, not deletion qualification.

Read-only MCP registry census (all 105 devices, five paginated reads, 105 distinct device IDs) and single HA template snapshot joined by normalized MAC. 101 devices have regular tracker entries, four others; all 101 trackers unavailable, including 36 registry clients appearing in the Wi-Fi clients attribute. 39 of 101 registry client devices use local unicast MACs, four are in the Wi-Fi list and 35 are absent from it. 38 Wi-Fi MACs, 49 total reported clients (11 other/typically wired), 19 reservations, two mesh records, zero explicit inactive or blocked records. The Wi-Fi list is not the full association set; do not infer 35 offline clients. Of the 35, one matches DHCP reservation, two have registry identifiers, all 35 meet the current broad customization predicate (includes any nonempty entity.options). These overlap and are conservative veto indicators, not proof of actual user edits. Review default conversation exposure/metadata versus intentional customization. The trackers cannot supply negative connection evidence; whether platform tracking is disabled or another cause remains to check. No MAC/name/device IDs or credentials stored in this record.

Observed installed ConfigEntry.unique_id is null. The previous registry adapter call with entry.unique_id therefore returned invalid evidence. Fix binding from the router's setup device identifiers and LAN MAC, verify an entry-scoped unique registered device and matching connection. Pin canonical setup identity for subsequent reads. Missing or ambiguous binding stays unknown; do not invent an identity. No config-entry migration or user setting changes.

Added read-only same-poll registry_comparison under field_preview: known regular tracker devices (registry identities, not states), local MACs, local reported online/inactive/missing, missing with positive veto, missing without observed veto (not clearance), unknown protection-source count. Excludes router and known restored mesh devices; rejects duplicate/foreign/invalid or missing router registry evidence. Reuses RegistryDeletion.read_evidence without reference callback for preview only; actual removal reader still uses reference checks. No extra router query. Registry read errors leave comparison unavailable without failing normal polling. Existing simulation notification remains truthful: candidate count unknown until qualification. Effective simulation and all qualification flags unchanged. No R2 implementation. New preview is a diagnostic not authority to delete.

Local checkout DNS still fails. Exact parent scratch runtime, engine, observation and preview blobs checked. Python 3.13.5, pytest 9.0.2: 102 baseline passed, 111 after change (9 new, 0.57s), compileall and 120-character checks pass. Real engine/runtime and pure comparison tested against mock registry/HA; actual setup registry API and full regression still unexecuted. GitHub tested blobs: cleanup_preview.py 0325938b57267074c851e8e42884de40f4198caf; cleanup_runtime.py 189c2537553bedbabd7c8ecf031228596b79d1a4; tests/test_cleanup_registry_preview.py 72a2c04f546af1cffefc60e8fbf4425524a947a0. Manifest dev.5, same library 5.49.0. No intentional CI dispatch, main change, production mutation or router write.

Resume: install pinned dev.5, Core restart only, inspect comparison fields under cleaned-client diagnostics. Controlled nonessential Wi-Fi client disconnect/reconnect, verify fresh full status presence and recovery, account for mesh/transport coverage. Qualify observation continuity, actual registry safety and customization before enabling any real removal. User deployment preference: no persistent local version backup copies; temporary staging removed, rollback from pinned Git commit. Capitalized in AGENTS.md.


## HA-TP-05b.2 — Correct false customization veto and activate isolated indicative simulation (2026-12-29)

Parent: 6c192ad618ccdad62a1bff94f8822cbc55b47705. Dev.5 field result verified via MCP: 101 client devices, 39 local MACs, 5 in full reported online list, 0 explicitly inactive, 34 missing, all 34 protected by the earlier conservative check, 0 missing without observed veto; all 3 optional protection reads structurally present. 49 reported online, 2 mesh records, 19 reservations, 0 blocked. No integration errors/warnings. Separate Wi-Fi-only census of 35 absent local MACs: all 35 had exactly conversation.should_expose=false options, no other observed user customization, two identifier-bearing devices, one DHCP-reserved, 32 without those observed vetoes. The census does not prove offline status. User approved correction.

- Reviewed Home Assistant Core 2026.12.3 homeassistant/components/homeassistant/exposed_entities.py: async_should_expose writes computed default into registry options; _is_default_exposed returns false for categorized entities, and device_tracker is not in the default exposed domains. Ignore only exact sole conversation.should_expose=False on categorized entities or trackers, retaining all other options, names, icons, areas, aliases, labels and user disable/hide vetoes. No production customization completeness enabled.
- New FieldSimulation reuses pure CleanupEngine, always simulation=True and R2=False. Isolated instance, never persisted, never connected to live transaction. Only the what-if calculation assumes full online coverage and absence of undetected customization/reference protections. It retains positive registry/protection/reference vetoes, unknown ownership/client type/mesh, strict duration and gap checks. It requires valid same-poll identity comparison, all three raw protection reads present and nonempty online list. Preview reader now includes existing positive static reference checks. Source/protection semantic qualification is NOT established. No actual device removal, exclusion, storage or additional router session. Invalidation resets hypothetical time; actual engine remains invalidated in preview path. Counts are conditional, not confirmed eligibility. No retroactive age from existing trackers or registry dates; initial age zero.
- Diagnostic field_preview.indicative_simulation reports candidates, waiting, longest_seconds; manual notification reports conditional simulation count and number below configured delay. Explicit assumptions stated in 15 locale messages. Incomplete data still returns unknown. No periodic simulation notifications.
- Local scratch work copied prior dev.5 isolated tests, baseline 111 passed. Exact changed code and new test hashes validated before publication. Python 3.13.5, pytest 9.0.2: 133 passed (22 new), final run 0.57 s; compileall and 120-character checks pass. Tests cover exact default option exception, preservation of other settings, threshold boundary, reconnect/reset, protected/unknown clients, missing reads/gap, runtime isolation and report. Full HA/CI not executed locally (Git DNS unavailable; local isolated namespace excludes HA package). Locale key and placeholder parity checked. Actual source coverage and reference completeness need field qualification; no live gates changed.
- Resume: install dev.6 pinned commit, no persistent version copies, restart Core only. Inspect field_preview and manual notification, confirm new waiting count and age increase. Observe controlled Wi-Fi disconnect/reconnect against full status list (including mesh); investigate all trackers unavailable separately. Preserve the 24h configured delay unless user changes it. Live removal remains locked. R2 remains roadmap only.


## HA-TP-05b.3 — Correct default computed-name alias protection (2026-12-29)

Parent: f6b6b52da7114912ff6fc433c4c9e98c05b0fc0f. User screenshot shows dev.6 notification with 0 indicative candidates and 0 waiting. MCP confirms version 2.55.0-dev.6 loaded, no errors/warnings, automatic OFF, effective simulation true, live qualification false. At 11:58:12 local: 101 known clients, 39 local MACs, 4 reported online, 35 missing, all 35 vetoed, 0 without observed veto; all three protection reads present. 48 reported online, 2 mesh records, 19 reservations, 0 blocked. The new indicative path executes but cannot start age tracking for eligible hypothetical clients due to positive protection checks. No actual removals.

Investigated actual registered client entries rather than guessing: six ordinary single-tracker local-MAC devices with no identifiers returned aliases=[null] from config/entity_registry/get, default conversation.should_expose=false, no custom name. One sampled search/related returned only device/config_entry/integration, no static reference. Read Core 2026.12.3 helpers/entity_registry.py: COMPUTED_NAME is an enum singleton, serialized to null; migration adds [None, *legacy_aliases]. Consequently a sole automatic alias was treated as a user customization by the existing truthiness check. The earlier summary registry listing omitted aliases. This is a demonstrated additional false veto, not proof it is the only remaining veto. Other identifier-bearing devices, reservations and real references remain protected.

- Extract customization predicates into pure cleanup_customization.py; retain exact dev.6 default conversation exception. Ignore only a sole actual Core COMPUTED_NAME sentinel by identity; empty aliases accepted, all other alias values (including raw null, extra or duplicate aliases) remain vetoes. Factory passes getattr(er, "COMPUTED_NAME", None); absent marker is conservative. RegistryDeletion.read_evidence forwards the marker. Customization completeness remains false by default; no live authorization or change in FieldSimulation assumptions/thresholds. No configuration edits, new persistent state or router requests.
- Local tests: 19 focused cases passed (0.21 s), compileall and 120-character checks pass for exact new helper/test files. Git hashes verified: helper 779fa869c8e6d3bd91fe6b5293ec5f521d39dad3, test da6b6eb8d7f15269065511ceaf08ad78bd4b0937. Direct git ls-remote failed DNS; previous scratch checkout unavailable in this execution environment. Full regression and actual HA adapter integration tests NOT rerun. Existing runtime and registry mutation unchanged except passing the sentinel to the read-only customization predicate. No intentional CI dispatch. Version dev.7; library unchanged.
- Resume: install pinned dev.7 with temporary staging only, restart Core only. Verify missing_local_mac_protected/without_observed_veto and indicative waiting/age. Do not promise a fixed candidate count. Continue actual online coverage/reconnect and registry/reference qualification. No live deletion or R2 work.


### HA-TP-05b.3 — Field acceptance of the corrected default alias filter (2026-12-29)

User screenshot confirms a French manual notification with 0 indicative removals and 32 devices below the configured delay. Read-only MCP verification at 12:15:48 Europe/Paris: dev.7 loaded, integration log health 0 errors / 0 warnings, rule 1 requested, effective simulation true, live qualification false, automatic execution OFF. Last manual press 12:14:04 local.

Same-poll comparison: 101 known tracker client devices, 39 local MACs, 3 reported online, 0 explicitly inactive, 36 missing, 4 with positive vetoes, 32 without observed veto; all three protection reads structurally present. Router reports 48 online, 2 mesh records, 19 reservations, 0 blocked. Indicative simulation: 0 candidates, 32 waiting, longest observed absence 145 seconds. Cleaned count 0. The earlier all-protected false-veto symptom is resolved in this field sample; age calculation now starts. The actual reasons for the four remaining vetoes have not been independently enumerated in this sample.

Do not infer production eligibility, full online coverage, sustained 24-hour continuity or negative reference clearance from this result. Retain the current build and configured delay; next qualify age progression and controlled disconnection/reconnection (including mesh). No settings or operational code changed in this acceptance record. No new release or restart needed.


### HA-TP-05b.4 — Accelerated indicative threshold field test (2026-12-29)

Dev.7 retained. At 18:27:04 local, longest indicative absence was 22421 seconds, 32 waiting, 0 candidates; 39 known local MACs, 5 reported online, 34 missing, 2 protected. Increase from earlier 145-second sample consistent with elapsed time (not proof of continuous coverage of every client). User temporarily changed configured delay to 120 seconds, reloading entry at approximately 18:28:58. At 18:32:54: 32 indicative candidates, 0 waiting, longest 201 seconds, no real removals, effective simulation true, automatic execution OFF. No notification on threshold crossing alone, as designed. Manual press 18:35:52, user screenshot confirms French notification of 32 simulated removals and 0 waiting. MCP at 18:36:30 confirms 32 candidates, 417 seconds maximum, 2 protected absent, 5 reported online local MACs, 0 cleaned, live qualification false. Threshold, manual feedback and observed timer progression accepted for indicative simulation only. Actual source coverage and reference clearance remain unqualified. Next perform controlled disconnect/reconnect of a known nonessential local-MAC Wi-Fi client, observe individual or aggregate transitions; retain temporary 120-second delay during test, then restore 86400 seconds. No operational change or settings mutation by assistant.


### HA-TP-05b.5 — Legacy identifier correction (2026-12-29)

Parent: a7b8169910f6ca7a5b3768610e626213062013c3. Controlled ASUS ROG Phone 9 Pro test: user changed to random MAC; Tether notified a new connection before HA had refreshed. Subsequent capture confirmed random MAC connected at 6 GHz and previous hardware MAC absent, 6 local MACs online, 33 missing (1 protected), 32 indicative candidates. User restored hardware MAC without turning off Wi-Fi. At 18:45:59 local HA capture, hardware MAC connected, random MAC absent, 5 local MACs online, 34 missing (2 protected), 32 candidates, 0 waiting, 986 s longest. Thus the raw membership transition was observed; the random identity was vetoed. No actual deletion. Full BE800/mesh online coverage remains unqualified.

Read-only device/entity inspection confirmed the random-MAC registry device belongs only to this entry, with a matching canonical tplink_router identifier and MAC connection, nine matching entities (regular tracker, blocked switch, seven Wi-Fi metrics including integration-disabled entities). No observed user name, custom alias, area, label, icon or foreign platform. The aliases were the default computed-name marker, and the tracker had only default conversation non-exposure metadata. No reservation found, and the device-level related search returned only config entry/integration/own tracker. Negative reference/customization proof is still incomplete; the actual tracker states remain unsuitable for offline proof. Exact MACs and device IDs are not retained in this documentation.

- Dev.8 accepts only an empty identifier set or a sole canonical matching tplink_router MAC identifier (the latter additionally requires a regular client tracker); requires exact MAC connection, same entry, non-router MAC, no dependent devices and all attached entities matching client identities. The same predicate is used in observation and final mutation, with the verified router MAC and current Wi-Fi keys explicitly bound by the runtime. Both identity uniqueness and post-removal absence checks query MAC connection AND/OR canonical identifier using Core async_get_devices union semantics, unscoped across entries. Foreign/extra/noncanonical identifiers, shared/composite devices, mesh, different entity MAC/platform, customization/reference positives and all prior runtime gates remain protected. No change to source qualification, timer, R2 or forced simulation.
- Local tests before publication: reconstructed exact parent registry adapter, transaction tests and five supporting pure source modules from GitHub with matching Git blob hashes; Python 3.13.5, pytest. Parent 25/25, updated 37/37 (12 added cases), compileall and 120-character checks pass. Cover legacy matching identity and isolated mocked transaction, foreign/additional/mismatched/noncanonical identifiers, router/mesh/sensor-only/wrong-entity/foreign-platform checks, identifier collisions (also absence check) and positive customization/reference vetoes. Tests use actual pure modules and mocked HA registry, not live HA. Tested updated blobs cleanup_registry_delete.py cb694566dd221ed0a5b89896991da135360a5175; tests/test_cleanup_transaction.py a6e4405d9cb37ed30f2ada3576b2dbe99cd08a1c. Direct git checkout still fails DNS; full HA/CI regression not executed locally, runtime factory binding source-reviewed. No deliberate CI dispatch or live changes.
- Resume: install pinned dev.8, no persistent local version copies, Core-only restart. Keep 120-second threshold and simulation with automatic switch OFF. Check whether missing legacy identities now enter indicative waiting then candidates; aggregate may change for other devices too. Test reconnect of the same random MAC (verify MAC unchanged if reused) and return to hardware MAC; then restore 86400 seconds. Retain all live gates until source and reference/customization coverage are qualified.


### HA-TP-05b.5 — Dev.8 field verification (2026-12-29)

MCP verification at 19:28:38 local: dev.8 loaded, integration log health 0 errors / 0 warnings, effective simulation true, live qualification false, automatic OFF, cleaned 0. Registry comparison: 101 known tracker client devices, 39 local MACs, 5 reported online, 34 missing, 0 positive vetoes, 34 without observed veto; all three protection reads structurally present. Indicative simulation: 34 candidates, 0 waiting, longest 717 seconds, with temporary 120-second threshold. Previous dev.7 comparison had 32 candidates and 2 positively vetoed missing identities. ASUS hardware MAC remains reported online, prior random MAC absent from Wi-Fi list and still registered in the same TP-Link entry with matching canonical identifier and nine entities. Aggregate evidence is consistent with the legacy-identifier correction allowing both previously vetoed absent identities into the indicative calculation; individual decision records are not exposed, so no independent per-MAC candidate proof is claimed.

User is migrating ESP devices to IoT Wi-Fi. Router aggregate counters at this check: 34 main Wi-Fi, 3 IoT, 0 guest, 11 wired, 48 total. Treat this as a changing environment, not a controlled coverage comparison. Changing SSID alone must not trigger cleanup of a globally administered hardware MAC. Do not equate aggregate counts with exhaustive per-SSID/mesh coverage. No HA setting, device, router or operational code modified during this check. Next: verify controlled reuse/reconnection of same local MAC and remaining coverage/registry safety gates; restore normal delay after accelerated tests. No real deletion authorized.


### HA-TP-05c.1 — Bounded live field trial preparation (2026-12-29)

User approved exactly one real removal for the reviewed obsolete random-MAC phone record, before general activation. Fresh HA observations still report its real MAC online and its random MAC absent; 34 indicative candidates, automatic OFF and requested simulation true. Read-only inspection reconfirmed exact device/entry/connection/identifier and nine entity IDs. Core search/related on each of all nine entities (including disabled) returned only the device, config entry and integration. This is positive evidence from supported static lookups, not exhaustive dynamic/dashboard reference clearance. No user customizations observed in earlier review. Do not store actual household identifiers in Git.

Implemented FieldTrial explicit local permit, one-shot manual-only scope with hardware-MAC witness, exact target plan checks before/after durable intent and immediately before mutation; use existing runtime/engine, strict revalidation, journal/receipt, cache eviction and rediscovery guard. No global live or discovery qualification granted; simulation remains forced in default installations. Trial-specific raw evidence projects only target MAC; unknown negative customization/reference clearance provisionally accepted only for reviewed target with exact identity and all positive vetoes retained. Scope not loaded from a router or arbitrary HA UI input. Local permit retained for reconnection/receipt recovery, excluded from Git. Actual field trial has not yet been executed. No HA or router configuration changes by assistant.

Local qualification before publishing: reconstructed exact parent runtime and ten supporting pure modules from GitHub source (verified Git blob hashes); Python 3.13.5, pytest, 53/53 new targeted tests PASS (including actual runtime with mocked HA/router callbacks and real decision engine, observation, transaction and discovery policy). Exact tested blobs: cleanup_field_trial.py 6806813640bc4ad0d35cf1060eb7b60ca2f9f212, cleanup_runtime.py e98515267669e3c8dd4e01b43a3e9719665443c1, tests/test_cleanup_field_trial.py 58f2d52c3ebdccefe4526aea841bdc8e1ff7a87c. Compileall and 120-character checks pass. Tests include missing/invalid permit, exact scope and other client retention, all structural/positive vetoes, threshold/reconnection, task/manual/simulation/automatic/one-shot gates, actual runtime fresh revalidation, journal intent/receipt, scoped discovery OFF/ON, discontinuity and mutation failure hold. No full HA integration test or full CI regression; direct Git checkout in local sandbox fails DNS. Factory binding source-reviewed; actual HA setup/teardown, registry durability and restore behavior are next field checks. Preserve scope permit on reload/restart until trial closed, never publish real identifiers, no persistent local version backups. No deliberate CI dispatch.

Resume with pinned dev.9 deployment containing one local permit for the reviewed ASUS identity; keep simulation ON initially, automatic OFF and 120 s delay. Verify live_qualified false, targeted_trial present, no deletion; then explicit requested simulation OFF and verify target decision before manual press. Expect exactly one device and its nine entities removed, no change to physical-MAC client or 33 other indicative candidates. Do not infer this outcome in advance. Verify redetection and exclusions before restoring normal delay or generalizing.


### HA-TP-05c.1 — First real targeted deletion (2026-12-29)

User screenshot confirms one actual removal at approximately 21:32 local. Read-only MCP at 21:33:39 confirms dev.9 loaded, cleaned=1, excluded=1, excluded-online=0, automatic OFF, requested/effective simulation false in scoped trial, global live qualification false, manual-only permit consumed, target offline and hardware witness online. Manual button timestamp 21:32:25 local. Exact reviewed random-MAC device lookup returns RESOURCE_NOT_FOUND; direct registry lookup of all nine original entity IDs returns count=0. Entry-scoped full census now 104 devices vs 105 before, no remaining matching target device/entity and real hardware-MAC record remains present and reported online by Wi-Fi capture. This validates immediate scoped registry deletion, not durability across reload/restart or rediscovery. No additional removal or configuration mutation by assistant. No household identifiers published.

Startup incident before successful trial: setup_error at 21:10:51, repeated 21:19:23, 21:19:58 and 21:25:40, TplinkRouterSG Login failed: user conflict during authorize() before cleanup setup. Dev.8 to dev.9 diff has no authentication or coordinator change. Integration loaded at acceptance; historical health still reports seven errors, zero warnings, newest matching error 21:25:40, none observed during removal in available log window. Exact recovery action not observed. Roadmap: qualify transient session-conflict classification and bounded HA setup retry (ConfigEntryNotReady where appropriate), without masking permanent credential errors or forcing another session off. No router reboot or authentication changes by assistant.

Next: test exclusion/rediscovery OFF then ON using same random MAC, confirm identity before interpreting results and preserve manual-only consumed permit. Verify persistence at a safe reload boundary, restore simulation and normal 86400 s threshold, close permit explicitly only after receipt/exclusion state is reconciled. General live qualification and automatic removal remain closed; other clients are not authorized for real deletion.


### HA-TP-05c.2 — Generalized execution implementation (2026-12-29)

Parent ba0e0aaecc84f7814c52171320896f7364da4c64. User requested generalization, noting the phone might not reuse the identical random MAC, so the proposed same-MAC field rediscovery test would not demonstrate the exclusion behavior. Preserve this as a terrain qualification limitation rather than assuming success. Current dev.9 observation at 21:37:37 local: cleaned=1, excluded=1, automatic OFF, target permit consumed, hardware witness online, random target absent, global live qualification false. No HA change by assistant.

Dev.10 implements a separately accepted observed-absence policy, closed by default, with safe re-arm through the existing simulation and automatic controls. It does not silently set qualification flags true or treat failed static checks as absence of references. New flag is in both configuration/options forms across all 15 locales. New runtime ignores former local permit, maintains committed exclusions and history, positive-only release when generalized policy disabled, and reports separate diagnostic policy state and candidate/waiting/protected/unknown counts. Manual and automatic execution both use existing journalled strict revalidation and one removal per poll. R2 remains unavailable. See contract for assumptions and risks.

Local qualification before publication: Python 3.13.5, pytest 9.0.2, 48/48 targeted tests PASS on reconstructed exact existing pure modules (Git hashes checked against parent tree), actual updated runtime, engine, observation, transaction and persistence using mocked registry/router/clock/storage callbacks. Compileall and 120-character checks pass. Tested blob hashes: cleanup_runtime.py 170af43dd26597acf82717662f6fce606531314f; cleanup_rollout.py bd9678154496ad835649d21d6d9dae537b790936; cleanup_preferences.py a1590fb4d8010d3ea6f43afacf6f8338bfebc189; cleanup_references.py d1bea2f3b7fd588e51575ced881c1b1663f6070c; tests/test_cleanup_rollout.py c3349decd689e6af0edf8d2ea363184e8fea8ef6. Coverage includes multi-candidate sequential manual/automatic removal, closed gates, invalid captures, all positive/unknown registry checks, fresh reconnection/protection/identity/policy/failure vetoes, exact threshold and continuity, static-reference success/failure, persisted history/reload and positive-only rediscovery in both policy states. Direct git checkout unavailable (DNS), full HA/CI regression and actual HA factory/UI/schema behavior not executed locally. New UI tests prepared for compatible HA CI. No deliberate CI dispatch.

Resume: install pinned dev.10 preserving prior state and old inert permit, Core-only restart or reload as supported. Verify cleaned/excluded still 1, no new deletion, effective simulation true, observed_absence_policy false. Set delay 86400, explicitly accept policy (simulation resets ON, auto OFF), then check actual policy counts and unknowns. Only after explicit user choice disable simulation and activate automatic execution or use manual button. Real generalization not executed by assistant. Do not promise coverage or field rediscovery acceptance; R2 blocked.


### HA-TP-05c.2a — Generalized field startup and static-reference input correction (2026-12-29)

User installed dev.10 and retained the accelerated 120 s delay. MCP 22:18:07 local: integration loaded, 0 errors/0 warnings; cleaned=1, excluded=1, excluded-online=0; observed absence policy true, automatic ON, requested/effective simulation true, global live qualification false. Raw reads: 48 online, zero explicit inactive, 2 mesh records, 19 reservations, zero blocked. Generalized diagnostic: 0 candidates, 0 waiting, 0 protected, 33 unknown. Persistence of the first committed removal across the Core restart is demonstrated by the counters; same-MAC field rediscovery still not tested. No new deletion or settings change by assistant.

Source inspection of Core 2026.12.3: homeassistant/components/person/__init__.py persons_with_entity calls split_entity_id; homeassistant/core.py split_entity_id raises ValueError for registry UUIDs without domain/object ID. Our factory sent both the entity ID and registry UUID to all entity-reference helpers, causing unknown clearance once person is loaded. Core search/related sends only entity IDs to person/group/scene; automation/script helpers compare raw referenced IDs. Dev.11 now splits those inputs, retains UUID checks for automation/script and preserves positive references, exceptions, missing IDs and unsupported results as vetoes. No weakening of simulation, policy, source or other registry protections. Root cause reproduced with a mock reflecting the actual Core helper contract; count correction still requires HA field verification.

Local Python 3.13.5 / pytest 9.0.2: parent source exact Git blob d1bea2f3b7fd588e51575ced881c1b1663f6070c; new factory regression test on parent 1 FAIL / 9 PASS, after fix 10/10 PASS; compileall and 120-column checks PASS. Tested code blob 581fda9fff3def1ed3fea44f245b4cf979f1db71, tests/test_cleanup_reference_ids.py 74b2f6c5d27fe4b9198db8e95509daa4e5f8f427. Isolated factory tests with mocked Core helpers, not full HA regression. Resume: install dev.11 with temporary staging, keep simulation ON and 120 s only for accelerated field check, inspect waiting/candidates/unknowns; do not activate real cleanup without explicit choice. Restore 86400 s before ordinary automatic operation. R2 remains blocked.


### HA-TP-05c.2a — Dev.11 field verification (2026-12-29)

User confirmed Core restarted after dev.11 installation, without reconfiguring or pressing the cleanup button. Read-only MCP at 22:28:31 Europe/Paris: dev.11 loaded, zero errors and zero warnings; cleaned=1, excluded=1, excluded-online=0, observed absence policy true, R1 requested, automatic ON, rediscovery ON, requested/effective simulation true, live qualification false. Raw reads: 48 online, zero explicit inactive, 2 mesh records, 19 reservations, zero blocked. Generalized diagnostic: status ok, 33 candidates, zero waiting, zero protected, zero unknown, longest observed absence 137 seconds (temporary 120-second threshold retained). Manual button timestamp unchanged from the previous trial. Compared with dev.10 (33 unknown, zero candidates), the static-reference input correction resolves the observed all-unknown veto. Configuration and prior removal counters survive restart; no new removal while simulation active. This validates the generalized decision path in simulation on the current field sample, not exhaustive online coverage, dynamic/dashboard references or actual rediscovery. No HA setting, device or router changed by assistant. Next: explicit user choice before disabling simulation; recommend restoring normal 86400-second delay for ordinary automatic operation. If user explicitly retains 120 seconds for a bounded real field test, observe sequential one-per-poll removals, counters and registry reconciliation, then restore normal delay. R2 stays blocked.


### HA-TP-05c.2b — First generalized real manual removal (2026-12-29)

User explicitly disabled simulation, disabled automatic execution and retained the 120-second accelerated threshold. Read-only MCP at 22:31:35 local showed 33 waiting, zero candidates and unknown protections, longest absence zero, cleaned/excluded=1. User pressed the manual cleanup button at 22:34:17 local. MCP at 22:34:57: dev.11 loaded, zero errors and warnings, rule 1 and observed-absence policy enabled, requested/effective simulation false, automatic OFF, rediscovery ON, semantic live qualification false. Cleaned and excluded counters increased from 1 to 2; excluded-online=0; remaining candidates decreased from 33 to 32, no waiting/protected/unknown, longest observed absence 202 seconds. Raw online count unchanged at 48, no explicit inactive, 2 mesh records, 19 reservations, zero blocked. Entry device census total: 103. Manual generalized transaction outcome consistent with exactly one additional committed removal and continuity retained for remaining candidates. No per-device identity asserted because diagnostics do not expose the newly removed MAC. This is field evidence under the accepted operational policy, not exhaustive source or dynamic reference qualification. No HA change by assistant. Next: user may explicitly enable automatic execution for accelerated trial; observe one removal per successful collection, counters, device census and log health. Restore normal 86400-second delay after the test; R2 remains blocked.


### HA-TP-05c.2c — Automatic switch reload incident (2026-12-29)

User enabled automatic cleanup and reported temporary unavailability on switching manual/automatic in either direction. HA recorder confirms simultaneous unavailable transitions of cleaned-client sensor, automatic switch and Wi-Fi client sensor at 22:37:13 local, recovery at 22:37:20 (approximately 7 s). Full reload is consistent with the symptom; exact listener branch/cause is not yet demonstrated. Current source already attempts to skip switch-only reloads via cleanup_switches_only_change, entry-data snapshot and runtime equality checks. Investigate actual listener invocations/order and other reload triggers before changing the guard; preserve real config-change reloads. Add regression tests for both switch directions, redundant updates and no interrupted timers.

At 22:37:54, 22:38:27 and 22:39:00 MCP: dev.11 loaded, automatic ON, simulation false, cleaned/excluded=2 unchanged, status unreliable_observation, raw reservations null, mesh=2, blocked=0, online=48, explicit inactive=0. Excluded-online unknown; DHCP reservation sensor unavailable since 22:37:13. At previous successful manual test 19 reservations were observed. Setup probes get_ipv4_reservations once and leaves None on exception; collect_status polls only while reservations is not None. A failed/unsupported setup probe could explain the persistent unknown, but no matching error-log entry confirms the specific failure (setup probe logs at debug). This is separate from semantic source completeness; missing protection correctly prevents any deletion. Investigate bounded retry/reprobe of formerly available protection reads, without interpreting errors as empty lists. Automatic field trial blocked until reliable capture resumes. No settings, code or router changed by assistant. No need to weaken safety or restart NAS/VM.
