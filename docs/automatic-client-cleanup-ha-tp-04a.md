# HA-TP-04a — Decision engine and persistence

Date: 2026-12-27. Branch: dev/automatic-client-cleanup. Parent: 3e1e855a64aee47f2823cb455f3732e2fd20f413. Integration baseline 2.54.0.

## Result

Implemented an isolated, side-effect-free decision engine, canonical MAC helper and per-entry persistence adapter. No existing coordinator, platform, registry-removal, configuration or lifecycle code changed. No HA or router calls, releases, main branch changes or deployment. This is implementation of the core, not qualification of automatic cleanup on a router.

- `client_cleanup.py`: independent flags (both disabled, simulation enabled by default); configurable strict greater-than threshold (86400 seconds by default); explicit qualified online/offline evidence and verified identities supplied by the future adapter. MACs must be locally administered unicast for R1; absence from an unqualified list is not offline evidence. Invalid/conflicting observations and ambiguous identities fail closed. Current unknown protection data prevents candidates. Each decision carries MAC, rule, elapsed time, simulation flag and reason; live candidates are proposals only, never registry permissions. R2 always reports inventory_unqualified when requested; no fallback or deletion.
- `mac_identity.py`: pure canonicalization using the same valid-hex/separator convention as existing utils.normalize_mac. Kept existing utility untouched to avoid changing legacy behavior without regression coverage; share/reconcile normalization during adapter work.
- `client_cleanup_store.py`: version 1 private HA Store, key tplink_router.client_cleanup.<entry_id>, minimal normalized-MAC durations and suppression list; validation, changed-state saves, removal method and propagated I/O errors. Follows the existing Wi-Fi change-store approach. Actual lifecycle integration remains pending.

## Conservative decisions

- Use monotonic time and an explicit maximum gap supplied by the adapter. Only consecutive reliable offline observations contribute time; missing evidence, reconnect, failure, pause, clock reversal or excessive gap break continuity. Persist elapsed values, but after process restart/reload retain them as historical state only until the first new reliable observation starts the interval at zero. This deliberately does not stitch offline periods across an unobserved interruption. It can delay cleanup after restart or repeated failures.
- Simulation cannot record new suppression. A successful future removal may record suppression only using a current live candidate object. The initial suppression policy has been superseded by the approved global rediscovery extension below. The future adapter must process fresh online/protected evidence before discovery and must not apply suppression to protected infrastructure.
- Store errors are surfaced, not silently ignored. Caller must suspend cleanup and serialize polling, persistence and mutation. Do not treat an engine decision as a substitute for immediate registry and protection revalidation. Define durable suppression/removal ordering and recovery from interrupted mutation before enabling live cleanup.

## Initial local evidence (before updating branch)

Python 3.13.5, pytest 9.0.2; isolated new source and tests in a scratch directory with namespace-package imports (no HA integration initializer). Executed:

```text
python -m pytest -q -p no:cacheprovider tests/test_client_cleanup.py
42 passed in 0.09s
python -m compileall -q custom_components tests
PASS
120-character line length check: PASS
```

Coverage: defaults/independence, MAC format and type, strict 24-hour boundary, custom threshold, reconnect, missing/partial/conflicting evidence, ambiguous identities, gaps, invalid clock, protection gates, simulation, stale/forged candidate rejection, suppression and restart, corrupt state, persistence round-trip/isolation/removal and read/write failure propagation. Persistence tests use an in-memory JSON backend, not real HA Store. Git blob hashes of the four Python files matched the locally tested bytes before branch delivery.

Limitations: local container cannot resolve github.com for checkout; GitHub connector read/write is available. Full project checkout and HA/Python 3.14 regression suite not executed. flake8 not installed; line-length and compilation checks are not equivalent to flake8. Existing requirements_test.txt pins tplinkrouterc6u 5.46.0 while manifest pins 5.48.0; reconcile test environment before integration qualification. No intentional CI run yet; existing push-triggered workflows may run automatically. Full acceptance checklist remains open.

## Approved extension — global rediscovery policy

Parent a1812736ddb4fa63b6b5d901490e15cd647e6aa8. The user approved a single global switch rather than per-MAC controls, plus three diagnostics. Core amended in isolation:

- CleanupOptions.rediscovery_allowed defaults to true; set_rediscovery_allowed changes the policy without resetting offline timers. Release happens on the next reliable observation of a connected excluded client, not from stale status. OFF keeps excluded clients hidden even when connected. ON does not release clients still offline or unobserved. OFF does not re-exclude clients that were already released, and neither position changes the router's access control.
- Preserve exclusions independently of cleanup flags and simulation. Positive independent protection overrides the switch; ordinary online status protects against deletion but must not be included as an independent suppression override. Simulation records no new removals. The adapter must keep protection of infrastructure and safety-critical clients ahead of discovery filtering.
- Separate current exclusions from distinct cleaned-MAC history, and expose three diagnostic values. Online exclusion count is unknown after invalidation/restart until a reliable poll. The distinct count does not double-count a MAC removed repeatedly. Legacy development payloads without cleaned history infer it from existing exclusions only; earlier released identities cannot be reconstructed. No production migration is needed yet. Store version 1 stays readable and gains an additive field; both lists are scoped to one entry. Current persisted identity validation covers R1 local unicast MACs only; extend for universal unicast identities when R2 is qualified.
- The switch and sensors are not actual HA entities yet. Persist the switch via the existing config-entry mechanism when wiring the UI; the engine's setter is in-memory only. Ensure disabled cleanup and simulation do not bypass processing of pre-existing exclusions. Only filter discovery/restoration, not router status or protection collection. No per-MAC controls or retroactive deletion on switch change.

### Extension verification

Reused the isolated local source workspace, confirmed all four original Python blob hashes against the parent tree, and re-executed the original suite: 42 passed in 0.06s. After the extension, Python 3.13.5 / pytest 9.0.2:

```text
python -m pytest -q -p no:cacheprovider tests/test_client_cleanup.py
51 passed in 0.11s
python -m compileall -q custom_components tests
PASS
120-character line length check: PASS
```

The two amended Python blobs in the prepared GitHub tree match the tested local files:
- client_cleanup.py: 97fa86e5d8c1e01f06aefb60662ef407e897a4e7
- tests/test_client_cleanup.py: fa801b3b459ac8235c8b3b31561eb1e5639a589e

No full HA suite, flake8 or actual HA entity test; direct Git checkout remains blocked by DNS in the local container. No intentional CI run or deployment. Rule 2 remains gated.

## Resume — HA-TP-04b

Implement/qualify the R1 evidence adapter from reliable polling and entry-scoped client identities. Distinguish unsupported, stale and failed protection reads from genuine empty sets; do not reuse _protected_macs unchanged (it includes inactive rows). Reuse existing registry identity, restored-mesh and reload helpers where safe. Wire Store load/save/removal, options, fresh evidence before platform discovery, common registry safety/revalidation and serialization. Add the persistent global diagnostic switch and three diagnostic sensors; ensure fresh protection precedes filtering across all client platforms. Address safe suppression/removal transaction ordering and cross-platform recreation. Establish protection reasons by category. Run full regression tests with the manifest library version, then CI and HA simulation qualification before any live deletion. R2 remains blocked; do not resume Tether investigations.
