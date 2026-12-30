# HA-TP-07 — Upstream 2.56.0 synchronization

2026-12-30. PR #501 was merged by AlexandrErohin at 12:00:44 UTC (f9fd8652bb16d5f996550202455d1bf19ce42395); release v2.56.0 published at 13:02:27 UTC, tag c03c793039a864e53ea3fdbe3be4dc4ac8c73c14. The maintainer consolidated the cleanup modules, changed missing-API protection semantics and empty-online-list handling, gated diagnostic controls, and flattened notification translation keys. Treat these changes as requiring qualification, not as demonstrated equivalence to dev.13.

Synchronization strategy: retain both Git parents; use the exact official source and tests; preserve fork documentation, deployment instructions and local trial-file ignore rule. Historical dev.13 implementation and tests remain accessible at 86174c97097ac410d984aae42e8489e74dcbf6ad. No development-only trial execution code is carried forward. No version bump at this baseline synchronization step. The eventual development version is 2.56.0-dev.1, subject to qualification.

HA-TP-06a remains unimplemented; resume only after R1 qualification on the new base. Revised R2/R3 contract remains in docs/automatic-client-cleanup-contract.md; do not activate universal MAC cleanup or change native removal yet. Preserve existing persisted history/exclusions and verify journal compatibility, protection semantics, empty-online continuity, reference checks, discovery and configuration before any field deployment. No local or field tests claimed by this synchronization record. No change to PR #501 or its branch. No installation authorized by this record.

## HA-TP-07c.1 — Targeted engine qualification (2026-12-30)

Local Git clone failed with DNS resolution error (exit 128). Reconstructed the exact official client_cleanup.py in a temporary local namespace-package test harness and verified Git blob e6ec06f1520d98076700e76fbd083bd34594ff23 before executing Python 3.13.5 / pytest 9.0.2. Home Assistant, tplinkrouterc6u and pytest-homeassistant-custom-component are absent in this environment. No claim of full integration qualification.

Initial independent targeted suite: 34 passed, 2 failed (36 cases, 0.31 s). Confirmed a first incomplete poll after restart can retain persisted elapsed duration and produce a premature live candidate (12 s rather than 0 s, threshold 10 s). Also confirmed a valid poll following incomplete coverage can credit an unobserved resume interval (11 s rather than 9 s, threshold 10 s). Six dedicated regression cases (test_cleanup_coverage_continuity.py) reproduced three failures on the exact official blob (3 passed, 3 failed), including one and repeated incomplete polls. These are decision-engine failures, not observed physical deletions.

Minimal correction: track held coverage process-locally; discard persisted elapsed time on a first incomplete poll; keep already qualified in-process durations during incomplete coverage, but credit no time on the first complete poll afterward. Preserve positive-online resets, gap/clock checks, strict threshold, history/exclusion semantics and existing official no-decision incomplete-poll behavior. No storage format change. After correction: 42/42 targeted cases passed (0.22 s), comprising 36 independent checks and six committed regression cases. Compileall and 120-column checks passed for modified source and committed regression file. Exact locally tested blobs verified against candidate Git tree: client_cleanup.py cb91295901303e94ba9b25a0907c143f53f5c202; tests/test_cleanup_coverage_continuity.py 82661c5fd682dfafb244fc4e92478c433f9b77d1. A synthetic legacy state with 34 locally administered unicast MACs retained all 34 history entries and exclusions with R1 enabled or disabled; this is not a read of the actual installation. Full official regression suite, journal/runtime compatibility, optional protection API semantics, registry protections and field qualification still pending. No version bump, no deployment, no change to PR #501 or its branch. Do not start R2 implementation until the R1 qualification gate is addressed.

## HA-TP-07c.2 — Protection qualification fixtures

Added persistent executable synthetic tests for unsupported APIs, supported read failures, malformed values, protection vetoes, recovery without cached evidence, disabled DHCP reservations and strict removal reads. Run `python tools/qualify_cleanup.py` from a checkout with pytest installed. The runner bypasses the HA initializer only for isolated pure-module tests. No production changes, no deployment, no claim of test execution yet. Actual library exception semantics and full runtime/HA qualification remain pending.

GitHub Actions run 52809770398 at commit 08dc63f: 95 passed in 0.11 s (Python 3.14); hassfest passed. HACS failed separately on fork settings (issues disabled and topics absent). Actual library semantics remain unverified.

## HA-TP-07c.3 — Journal compatibility

Static comparison: dev.13 and official PendingRemoval/RemovalTransaction retain the same wire format, state transitions and HA Store version/key. Added 13 explicit legacy-format and recovery cases, and enabled the existing official registry/runtime suites in the persistent isolated runner. Results pending CI. No operational source change, no deployment.

GitHub Actions run 52810455682 at bc5868b: 389 passed in 0.79 s. Includes isolated official registry/runtime suites and legacy journal compatibility cases. Hassfest passed; HACS failed only on fork settings (issues disabled, topics absent). HA-TP-07c.3/c.4 synthetic qualification passed; actual installation storage and runtime remain unverified.

## HA-TP-07c.5 — Full regression

Enabled the existing full upstream Tests workflow on the development branch, retaining Python 3.14, pip cache and pinned requirements. Added a 20-minute job limit and manual dispatch. This run exercises the actual integration initializer and full suite rather than the isolated namespace harness. No production changes or deployment. Results pending.
