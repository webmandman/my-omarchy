# My Omarchy implementation plan

[Project specification](SPEC.md) · Local implementation and staged rehearsal complete · [Verification and remaining release checks](docs/release.md)

## First working demonstration

In a disposable account, ask an agent to add a shortcut that opens a harmless test app. Verify that the shortcut works, its purpose appears in Git, and one press counts once. Stop the tracker and confirm the app still opens. Rename the shortcut, restore it on a clean account, then retire it. The dashboard should show one continuous history, including the interval when usage was unknown.

Build this example before broadening coverage. Use synthetic records and a local test app throughout development. Leave the owner's real registry empty until the first requested customization.

## Work sequence

| Milestone | Depends on | Deliverable |
| --- | --- | --- |
| M1 | Existing spec | Versioned records and a tested agent workflow |
| M2 | M1 | Repeatable desktop restore and optional app discovery |
| M3 | M1, then M2 for integration | Automatic collection and verified private recovery |
| M4 | M1, then M3 for live data | Offline read-only dashboard |
| M5 | M2–M4 | Evidence-based cleanup suggestions and release rehearsal |

After M1, desktop integration, tracker development and dashboard prototyping can proceed in parallel. Use the same synthetic fixtures across projects. Assign one maintainer to coordinate schema changes. Integrate each component against a pinned compatible version before release. No component should depend on a developer's sibling checkout at runtime.

## M1 · Establish the registry and agent workflow

- [x] Initialize local Git in my-omarchy. Preserve SPEC.md and PLAN.md. Add README.md, scoped AGENTS.md, ignore rules and a public-file allowlist check. Keep publication separate from local commits.
- [x] Define v1 JSON schemas for customization records, optional apps, usage summaries and dashboard query results. Include example records, unsupported versions, invalid references and expected outputs in tests/fixtures. Adopt a stable ID independent of file path or label.
- [x] Implement an offline validator and inventory command with machine-readable output. Reject duplicate or reused retired IDs, unsafe paths, cycles and missing references. Treat an uninstalled registered dependency as dormant. Keep desired state, observed state and measurement coverage separate.
- [x] Document the agent procedure for checking local skills, explaining purpose, implementing overrides, registering metrics, validating, reviewing the public diff and committing only task files. Capture history by ID across moves. Retain retired records.
- [x] Add tests for adding, renaming, disabling, retiring and reinstating one shortcut. Include an unrelated staged change and ensure it stays out of the task commit.

**Exit check.** A fresh checkout validates offline. Empty input returns an empty inventory. The fixture produces one traceable history across renames. Invalid records fail before any live file changes.

## M2 · Reproduce the desktop and discover independent apps

- [x] Implement restore.sh as a preview followed by an explicit apply path. Compare desired and live settings. Detect conflicts, back up changed files outside Git, record prior link targets and file hashes, and revert only untouched task changes on failure. Test against a temporary home first.
- [x] Preserve existing global instructions and agent links. Link ~/.agents/AGENTS.md to the repository only after resolving meaningful conflicts. Restrict the global rules to Omarchy tasks.
- [x] Start with a single managed Lua include. Inspect existing shortcuts with `omarchy menu keybindings --print`. Use o.bind for a free combination and o.rebind only for an intentional override. Run `hyprctl reload` and `hyprctl configerrors` after applying or rolling back. Compare against baseline errors.
- [x] Merge namespaced install.personal.* entries into ~/.config/omarchy/extensions/omarchy-menu.jsonc. Preserve comments and unrelated entries. Stop on malformed input. Route actions and status checks through a fixed helper with validated IDs. Never evaluate arbitrary catalog text during search.
- [x] Register a separate fixture repository pinned to an immutable revision. Present its source before installation. Invoke its own documented installer only on selection, verify the launch target, then reconcile dependent rules and shortcuts. Reconcile again after removal or at next login.
- [x] Build install.sh around restore.sh. Pin core releases, define how the initial bootstrap is trusted and verify downloaded artifacts before execution. Provide a preview path. Keep credentials out of scripts and logs. Wire in the tracker and dashboard as their releases become available.

**Exit check.** In a disposable graphical session, verify menu search before installation, disabled install action after installation and reappearance after removal. Test conflicting keys, malformed menu files and concurrent edits. A second restore produces no changes. Stock behavior returns when the fixture is retired.

## M3 · Collect evidence and prove recovery

- [x] In my-omarchy-tracker, implement an unprivileged session observer, bounded nonblocking event delivery, a dedicated SQLite writer under /var/lib/my-omarchy, a read-only query interface and a separate synchronization job. Install automatic startup and restart handling. Restrict queries to the owner.
- [x] Begin with registered shortcut activations and confirmed test app launches. Link related events by invocation ID and deduplicate retries by event ID. Record metric units, eligible observation periods, gaps, last use and opaque machine IDs. Allowlist fields at ingestion. Exclude command lines, titles, keys and personal content.
- [x] Add durable UTC daily summaries, immutable corrections and a pending export queue. Prove a local round trip before enabling remote writes. Rebuild into a temporary database, compare totals and coverage, merge observations collected during recovery and switch only after verification.
- [x] Implement one-time authorization to create or connect to my-omarchy-stats. Store scoped credentials outside Git. Verify stable repository identity and private visibility before each upload. Fail closed on any uncertainty. Preserve local operation, retry transient failures with backoff and surface persistent failures discreetly.
- [x] Confirm remote content before marking a day recoverable. Never force-push or mirror remote deletions. Preserve conflicting copies for review. Schedule integrity checks and test rebuilds. Keep history through uninstall and upgrades. Support a separate encrypted backup when an independent destination is configured.

**Exit check.** Simulate stopped services, full queues, disk errors, offline days, expired credentials, a public or replaced remote, duplicate imports, interrupted restoration and a crash between push and acknowledgment. Actions still work. Recovered totals, retired IDs, last use and gaps match. A failed verification preserves the original database. Use mocks followed by an authorized private test repository with synthetic data.

## M4 · Make the history readable

- [x] Scaffold my-omarchy-dashboard with the installed Omarchy app skill. Use C++ and Qt Quick with live theme and language support. Run bin/test after each increment. Start with fixture data, then use the local read-only interfaces.
- [x] Build inventory and detail first. Include purpose, source files, effective state, dependencies, related changes, Git history and measurement coverage. Add overview, timeline, keyboard navigation, search and date, category, machine and state filters.
- [x] Show the last verified recoverable date, pending sync and data gaps. Handle an empty registry, absent Git history, unavailable tracker and incompatible schemas explicitly. Keep ordinary operation quiet.

**Exit check.** Run offscreen tests and an offline desktop walkthrough without credentials or write access to managed data. Trace the fixture through rename and retirement. Verify distinct presentations for zero use, unknown usage, dormant dependencies and always-on settings. Expose no edit, purge, install or publish action.

## M5 · Evaluate usefulness and rehearse release

- [x] Add deterministic findings for missing dependencies, failed automations, drift and possible duplicates. Explain each finding with evidence, dates and limitations. Keep cleanup decisions with the owner.
- [x] For the first inactivity rule count only fully observed, enabled, eligible days since last use. Test 89 and 90 days, partial days, outages, reinstalls and disabled intervals. Exclude unsupported metrics. Report possible inactivity only with sufficient evidence.
- [ ] Expand measurement adapters one at a time for automation outcomes, window matches, app focus and theme changes. Publish a coverage matrix. Leave unsupported native actions unknown. Test privacy and overhead for each adapter.
- [ ] Rehearse a fresh installation in a disposable environment, including first authorization, offline catch-up, uninstall, reinstall with a new machine ID and historical recovery. Verify no telemetry or credentials enter public artifacts. Document the potential loss of unsynced data and the open day.
- [ ] Record tested component revisions, migration and rollback steps, known limitations and independent backup status. Review public diffs before requesting release authorization. Keep publishing and real desktop rollout separate from test execution.

**Release check.** Repeat the first demonstration from a clean checkout. Verify the same history after recovery, no duplicate counts or configuration, and no automatic cleanup. Record pass or failure for each milestone in a release checklist.

## First implementation task

Complete M1 locally. Deliver the validator, fixtures, scoped agent instructions and a short walkthrough from empty inventory to retired shortcut. Do not link global instructions, change the real desktop, create remote repositories or enable live tracking during this task.
