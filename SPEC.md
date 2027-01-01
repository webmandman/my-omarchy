# My Omarchy

Project specification · Draft 1 · 2026-12-31

## Purpose

A year from now, the owner should be able to open My Omarchy and understand what changed on their desktop, why each change exists, how often it helps, and what deserves review. Every intentional change should be reproducible on a fresh Omarchy installation.

The owner works by talking to a coding agent in a terminal. The agent makes and tests changes and commits them locally. A read-only dashboard explains the result. Statistics run unattended after initial setup. The owner decides what to keep, change or remove.

This document describes planned behavior. Paths, formats and schedules below are proposed implementation defaults.

## Everyday experience

### Start with stock Omarchy

One public bootstrap command downloads the installer, checks prerequisites, clones the configuration repository into ~/Work/my-omarchy and runs restore.sh. Show the selected release and planned changes. Offer an inspectable download and a dry run. Use a versioned release and verify it before execution.

On first setup, request authorization to create or connect to the private statistics repository. Verify its identity and private visibility before uploading anything. If authorization is unavailable, keep working locally and show that remote protection is pending. Never fall back to a public destination.

An empty registry shows zero personal customizations. Stock settings are context for comparisons. Do not import the desktop, install optional apps or rewrite unrelated settings.

### Ask for a customization

For example, the owner asks the agent to open Todo with a shortcut in a centered floating window. The agent should do the following in one task.

1. Read the personal instructions, applicable local Omarchy skills, registry and live settings. Check existing bindings and window rules.
2. Record the purpose in plain language. Assign stable IDs to the shortcut and window rule and link them to the Todo application.
3. Write the smallest user overrides. Validate conflicts, preserve prior files, apply changes and verify the result. For Hyprland Lua changes, run hyprctl reload and check hyprctl configerrors.
4. Register supported measurements automatically. A shortcut activation and a matching window are separate observations. If a match cannot be measured reliably, mark it unknown.
5. Update the inventory, restore logic where needed, and tests. Review the diff for private information and unrelated changes. Commit the relevant files locally and report the commit, verification and any remaining limitations.

On failure, undo only the agent's changes and report what happened. Never overwrite concurrent edits. Public pushes require owner authorization. Scheduled private statistics pushes are authorized separately during setup.

### Create an application

The agent follows the installed omarchy-make-app skill and creates an independent project under ~/Work. The application owns its code, tests, dependencies, installer, update and removal instructions, launcher entry and in-app shortcuts. It must work independently of My Omarchy.

Once a release is available, register it with one catalog entry. A local-only project may remain pending until a reproducible source exists. Publishing code requires authorization. Registering an app must never install it automatically.

### Review and clean up

The owner browses the dashboard or asks the agent for an assessment. Show supporting evidence and gaps in coverage. Removal requires an explicit request. The agent removes the requested override, checks dependent entries, restores inherited behavior where appropriate and commits the change. Retire its ID and retain its history. Reinstating the same customization reuses its ID.

## Components and ownership

| Repository | Visibility | Contents |
| --- | --- | --- |
| my-omarchy | Public | Agent instructions, spec, registry, overrides, catalog, schemas, bootstrap and restore |
| my-omarchy-dashboard | Public | Native read-only inventory, history and analytics viewer |
| my-omarchy-tracker | Public | Local collection, query interface, private export and recovery code |
| my-omarchy-stats | Private | Per-machine historical summaries and coverage records |
| Each optional app | Owner's choice | Independent application and release lifecycle |

Keep credentials, machine identifiers, personal data, logs, statistics and local backups out of public repositories. Review public metadata including purposes, paths and commit messages. Keep public-safe explanations concise. A local commit becomes recoverable remotely only after a successful push.

### Configuration repository

~~~text
my-omarchy/
  SPEC.md
  README.md
  AGENTS.md
  install.sh
  restore.sh
  catalog/<app-id>.json
  customizations/<category>/<id>/record.json
  customizations/<category>/<id>/...implementation files...
  schemas/
  scripts/
  tests/
~~~

Link ~/.agents/AGENTS.md to the tracked AGENTS.md, preserving the previous file and existing agent links. Scope the instructions to Omarchy work. Leave packaged skills and /usr/share/omarchy untouched. Use documented user extensions and overrides. Preserve unrelated entries in shared files. Avoid linking files that an application rewrites or replaces.

### Customization record

~~~json
{
  "schema_version": 1,
  "id": "todo-quick-launch",
  "category": "keybinding",
  "name": "Open Todo",
  "purpose": "Capture a task without leaving the current workspace.",
  "created": "2027-01-14",
  "state": "enabled",
  "depends_on": ["app:my-todo"],
  "related": ["todo-floating-window"],
  "files": ["binding.lua"],
  "measurement": "activation"
}
~~~

IDs are unique, immutable and independent of display names. File paths are relative to the record directory. Validate references, paths, dependency cycles and schema versions before applying changes. Supported states are enabled, disabled and retired. Report actual conditions such as missing dependencies or live configuration drift separately. Derive change dates and commit links from Git. Never store a commit's own hash inside its record.

### Optional app catalog

Each entry specifies an ID, display name, description, repository URL, pinned revision, installation instructions or installer path, installed-state check and launch target. Keep dependency installation and uninstallation logic in the app repository. Validate sources and revisions before running code. Never execute downloaded metadata during search.

Generate searchable install actions in ~/.config/omarchy/extensions/omarchy-menu.jsonc while preserving unrelated entries. Disable redundant install actions when installed. On selection, show the source, install the chosen revision using its own instructions, verify installation and launch on success. Keep dependent shortcuts and rules dormant while the app is absent. Reconcile them after installation or removal.

## Read-only dashboard

Build a native keyboard-accessible viewer following Omarchy's theme and language. It must open offline and without GitHub credentials. No installation, editing, deletion, Git publishing or statistics reset controls.

| View | Questions answered |
| --- | --- |
| Overview | How many personal changes exist? Which need review? How current is the data? |
| Inventory | Which apps, shortcuts, window rules, appearance settings, hooks, plugins and packages are managed? |
| Detail | What was the purpose? Which files, dependencies, commits and measurements explain it? |
| History | What was introduced, changed, disabled, removed or restored over time? |
| Insights | Which entries appear unused, broken, redundant or different from the recorded configuration? |

Support search, date ranges and filtering by category, state and machine. Separate registered apps from installed apps. Show uncommitted differences for managed files. Distinguish intentional records from detected drift. An untracked manual change cannot be assumed to have a known purpose.

For example, flag a shortcut for review after 90 observed eligible days with no activations. Show the observation window, last use and missing coverage. Exclude periods when the feature was disabled, unavailable or unobserved. Always-on settings such as window gaps have no meaningful activation count. Show their effective value and change history. Never equate missing data with zero use or automatically remove anything.

## Unattended statistics

### Collection and privacy

Start automatically at boot or login as appropriate. Use event-driven observation and bounded, nonblocking writes. A failed tracker, full queue or offline remote must never prevent an action from running. Record gaps when delivery cannot be confirmed.

| Feature | Evidence when available |
| --- | --- |
| Shortcut | Registered action activations |
| Application | Observed launches and focused duration |
| Window rule | Verified matches or unknown coverage |
| Automation | Runs, failures and duration |
| Theme or setting | Observed active periods and changes |

Count a launch once even when triggered by a tracked shortcut. Distinguish observed launch paths from complete application coverage. Never collect raw keys, clipboard content, window titles, URLs, commands, document contents or secrets. Use opaque machine IDs. Expose only read-only summaries to the dashboard and agents.

### Durability and synchronization

- Keep SQLite under /var/lib/my-omarchy with a dedicated service identity and restricted write access. Keep repository credentials outside Git and scope them to the private destination.
- Aggregate by machine, stable ID and UTC day. Include schema version, metric units, observation coverage and last observed use. Use daily JSON files under machines/<opaque-id>/YYYY/MM/DD.json. Keep exports sufficient to rebuild displayed historical metrics.
- Automatically commit and push closed days. Catch up at startup and after connectivity returns. Track pending exports durably and retry with backoff. Confirm remote content before marking a day synchronized.
- Treat published summaries as append-only. Use uniquely identified correction records for late data. Deduplicate retries and imports. Preserve both copies of conflicting data for review. Never force-push, silently replace history or propagate remote deletions into local storage.
- Check remote visibility before every upload. Stop uploads on a visibility or identity mismatch. Keep collecting locally. Show last verified sync discreetly and notify only when persistent failures require intervention.
- Preserve history through updates, migrations, app removal, repository deletion and tracker uninstall. Validate migrations against a backup. Provide no casual purge path. Intentional destruction requires separate administrative authorization and explicit scope.
- Verify exports periodically with a test rebuild. Private Git history can be rewritten or deleted. Use an independent encrypted backup for stronger protection once a destination is available.

### Recovery

After a fresh install, authenticate once if needed, fetch private history, validate it, rebuild into a temporary database and verify totals before activating it. Merge any new local observations without double counting. Keep previous machines distinguishable. Resume collection automatically. A factory reset can lose unsynchronized observations, including the current partial day. Show the last recoverable date.

## Restore contract

The bootstrap installs the core tools and delegates repeatable work to restore.sh. A preview lists changes, conflicts, prerequisites and dormant entries. Apply only registered changes, back up affected files outside Git, validate each component and report failures. A second run on an unchanged system produces no duplicate includes, menu entries, shortcuts, services or commits.

A clean restore must work without the dashboard. Missing optional apps never block unrelated settings. Preserve existing personal instructions and request a merge decision if they conflict. Do not assume that machine-specific monitor names or hardware settings transfer across devices.

## Delivery and acceptance

| Stage | Demonstration required |
| --- | --- |
| 1. Registry and agent workflow | Start empty, add one shortcut, verify its purpose and local commit, rename it without changing its ID, then retire it. |
| 2. Bootstrap and catalog | Restore twice on a clean test account. Preserve unrelated settings. Discover one independent app before installation and activate its dependent shortcut afterward. |
| 3. Tracking and recovery | Exercise a shortcut with the tracker stopped, simulate offline days and retry uploads. Rebuild from a private test repository and compare totals. Reject a public destination. |
| 4. Dashboard | Browse offline, trace a record to its Git change, distinguish zero from unknown and show retired history without write privileges. |
| 5. Insights | Test known activity, incomplete coverage, broken dependencies and drift. Verify that no recommendation changes the system. |

Before release, test the complete bootstrap and recovery flow in a disposable environment. Confirm that a public checkout contains no private telemetry or credentials. Document supported measurements, known blind spots and the recovery window.
