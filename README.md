# My Omarchy

Use a coding agent to customize Omarchy. Open the native dashboard to remember what changed, why, and which changes might be worth revisiting. This checkout starts with an empty catalog and registry. Examples live only in tests.

[Specification](SPEC.md) · [Plan](PLAN.md) · [Desktop integration](docs/desktop.md) · [Release checks](docs/release.md)

## Try it without changing the desktop

From this checkout, run these commands with the two component repositories in the parent directory.

~~~bash
bin/my-omarchy validate
bin/my-omarchy inventory
./install.sh --preview
./install.sh --stage ..
~~~

The preview lists planned file changes. Staging fetches the exact component commits in components.json from the supplied directory, builds the native viewer, runs the suites and tests the integration in a disposable home. The fixture uses a real Hyprland configuration parser when available and substitutes live session commands. Staging never activates a service or registers a real app.

With the dashboard already built locally, launch a preview from this checkout using the following command.

~~~bash
PATH="$PWD/bin:$PATH" ../my-omarchy-dashboard/build/my-omarchy-dashboard
~~~

## Install deliberately

The local installation command is `./install.sh --apply ..`. Run in an interactive terminal as the desktop owner after reviewing all three repositories and the preview. It requires Omarchy, Git, Python 3.11+, Bash, CMake, a C++ compiler, Qt 6 Base, Declarative, SVG and Wayland, systemd and administrative access. Keep ~/.local/bin on the desktop PATH. Use the locally installed Omarchy app skill for build dependencies.

The installer repeats staging checks, provisions a protected service account and timers with sudo, installs the viewer under ~/.local and applies the registry. Sign out and back in to activate group membership and the user observer. The command does not publish code. A failed component installation may require rerunning setup. Desktop rollback covers the managed user files only.

At the private repository prompt enter an existing private GitHub OWNER/REPO initialized with a README, or use the new-repository option with an authenticated GitHub CLI. Supply a repository-scoped Contents read/write token at the hidden terminal prompt only. Leave the prompt blank for local-only operation. Existing credentials survive an upgrade. Recovery uses the same private repository. Old summaries return on successful synchronization. Unsynced observations can be lost. The remote stores private plaintext summaries. Use the tracker's independent encrypted backup option for stronger protection.

For a fresh machine after publication, obtain bootstrap.sh from a reviewed release and verify it independently. Run `bash bootstrap.sh OWNER FULL_COMMIT --stage` to rehearse or substitute --apply to install. The bootstrap clones into ~/Work/my-omarchy. It expects three repositories under the same GitHub owner and checks out exact commits. It stops if the destination contains uncommitted changes or a different revision. The local checkout and its hooks execute trusted code, so review changes before pulling.

## Day-to-day use

Ask an agent for a change and a local commit. Follow [AGENTS.md](AGENTS.md) to register the purpose and dependencies. Keep manual edits outside managed blocks. Use the [desktop guide](docs/desktop.md) for shortcuts, automation hooks, menu registration and recovery.

| Command | Purpose |
| --- | --- |
| bin/my-omarchy inventory | Offline JSON with registration, effective state and Git history |
| bin/my-omarchy report | Add drift, findings and local statistics when available |
| bin/my-omarchy report --from 2026-01-01 --to 2026-12-31 | Inclusive UTC usage range |
| bin/my-omarchy drift | Compare current managed files with the registry |
| ./restore.sh --preview | Review configuration changes |
| ./restore.sh --apply | Apply the reviewed configuration |
| ./restore.sh --rollback | Reverse the latest desktop transaction if unchanged |
| python3 scripts/public_check.py | Check the Git index for unexpected paths and common secrets |

### Reading usage

Shortcut activations, app starts through instrumented paths and hook success or failure are observable. Unwrapped launches and native actions can be missed. No key logs, focus surveillance or raw window titles are collected. Use unknown for unobservable rules and always-on for persistent settings. A review suggestion requires 90 fully observed eligible UTC days after the last recorded use in the selected range. Partial days and unobserved intervals do not count. A laptop that sleeps regularly may never reach that threshold. Recommendations never remove anything.

### Development

Run `python3 -m unittest discover -s tests -v` and `python3 tests/rehearse.py ../my-omarchy-tracker`. JSON schemas in schemas/ describe data exchange. The Python loader adds path, dependency and identity checks. Keep the application catalog independent of installed state. Update components.json only after testing compatible component revisions. Check the staged public diff manually. The public-file check is a basic guard and cannot prove absence of private data.
