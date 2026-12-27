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
