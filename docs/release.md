# Local release rehearsal

The first build is staged and tested locally. Live rollout and publication are separate operations. See components.json for exact component revisions. A clean checkout of the main project at 10506c2 was tested with tracker 06d61cd and dashboard 602de50. Later documentation updates do not change those pins.

## Evidence

| Milestone | Verified locally | Still requires a real deployment |
| --- | --- | --- |
| M1 | Empty inventory, Git lifecycle, reference checks, task-only commit and public-file guard | Review the actual public diff before first publication |
| M2 | Temporary homes, preserving existing settings, rollback, pinned fixture app, hook lifecycle, menu generation, Hyprland configuration parsing | Live menu search, reload and keyboard interaction in an Omarchy session |
| M3 | Separate SQLite stores, socket owner checks, offline retries, queue saturation, integrity checks, simulated remote conflicts, corrections, recovery and 90-day coverage | System account provisioning, login observer, real GitHub authorization and encrypted media recovery |
| M4 | Clean release build, Qt tests offscreen, real CLI empty state, simulated inventory, keyboard controls and staged installation | Interactive session and launcher registration |
| M5 | Shortcut and launch counted once each, application launch with service stopped, retirement, inactive threshold and duplicate checks | Real-world coverage and overhead over time |

The clean bootstrap used Git URL substitution to route the planned GitHub URLs to temporary local sources. Only the file transport was permitted. It checked out fixed revisions, ran 17 main-project tests, 13 tracker tests and the native Qt test executable. It staged the desktop entry, icon and executable in a temporary location. A second run refused a divergent checkout and preserved the edit. Bash syntax checks and systemd-analyze verify also passed with the service owner and executable paths substituted in temporary unit files.

Run `python3 tests/bootstrap.py` from this checkout with both component Git repositories in the same parent folder to repeat the rehearsal. The test operates on committed files. Inspect `git status` first.

## Coverage and limits

| Item | What a result means |
| --- | --- |
| Shortcut | Activation of a managed wrapper, including a failed downstream action |
| Application | Process successfully started through the wrapper. Direct launches are outside coverage |
| Hook | Exit status of the managed Bash script. Event arguments are passed through and excluded from telemetry |
| Window rule | Git history, dependencies and configuration drift. No inferred match counts |
| Theme | A theme-set hook can record execution. No per-theme time estimates |
| Continuous setting | Registered state and file comparison, with no inactivity verdict |
| Focus and workspace time | Unknown. No window title or raw input collection |

Missing coverage can hide usage. Inactivity recommendations apply only to registered activation and automation paths. No automatic cleanup occurs. Admin users can still remove data. The private repository is a recoverable copy of verified closed days and does not guarantee immutability.

## Rollout checklist

- [ ] Confirm intended desktop owner and review preview paths, installer scripts and branch sources.
- [ ] Install on a disposable graphical session first. Check launcher search before and after a fixture app install, trigger a real shortcut, then remove the fixture.
- [ ] Check the protected service, session observer after login and all timers. Ensure an unrelated user cannot read the database or query either socket.
- [ ] Authorize a dedicated private test repository. Verify a closed day, interruption, retry, recovery into a fresh state and unchanged old counts. Avoid sending real usage to a test remote.
- [ ] If enabled, decrypt an independent backup with the separately held key and test recovery.
- [ ] Before promoting, review each Git tree for personal data and confirm which repositories may be published.

## Rollback and upgrades

Use ./restore.sh --rollback for an unchanged last desktop transaction. Restore prior component revisions from the lock file of the last working main commit. Validate the old registry and database format before downgrading. Version 1 has no prior database migrations. Stop writers and make an independent consistent backup before any future migration. Retain historical statistics, the owner account and archive credentials during ordinary updates. The tracker README explains how to stop collection without deleting history.
