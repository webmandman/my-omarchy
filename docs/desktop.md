# Desktop integration

Use this workflow from a reviewed checkout. Run it as the owner inside the Omarchy session. Keep `~/.local/bin` on the session PATH. The desktop integration needs Python 3, Git, Bash and the installed Omarchy tools. Live binding changes need a working Hyprland session. Menu installs open a terminal through `xdg-terminal-exec`.

## Restore and compare

- `./restore.sh --preview` compares desired and current user files. It reports inactive records, file changes and conflicts. It leaves live binding queries to apply because Omarchy caches menu output.
- `bin/my-omarchy drift` prints changed home-relative paths as JSON. An unresolved conflict exits with code 2. An empty list means managed files match the desired configuration.
- `./restore.sh --apply` validates the registry, links personal instructions and the CLI, stages desktop changes and writes the eligibility map. Optional apps stay uninstalled.
- `bin/my-omarchy reconcile` recalculates the same configuration after changes outside My Omarchy, including manual app removal.
- `./restore.sh --rollback` undoes the latest completed desktop transaction if the files still match the applied versions. It leaves Git history, tracker data and independent app installations alone. A later reconcile reapplies the current registry.

The instructions link is `~/.agents/AGENTS.md`. Leave existing agent links pointing there. Restore accepts the stock placeholder, empty content or the same instructions. Resolve a divergent target manually before retrying. Review personal instructions for secrets before copying anything to a public checkout. Treat changes to a linked checkout as changes to live agent instructions and tools.

Backups under `~/.local/state/my-omarchy/desktop-backups/` contain the original text, permissions or link targets, a pre-change hash and the intended result. Keep this directory private. A failed reload triggers rollback with a second validation. Changes made by another editor are checked before replacement and reversal. If recovery is interrupted, inspect the saved journal and current files before restoring by hand. File replacement is atomic per path. The set of files and a third-party installer do not form one atomic operation.

## Shortcut example

Use [the example record](../tests/fixtures/shortcut.json) as a template. Pair it with a reviewed app entry. The example app's all-zero revision is a placeholder. In the record directory, create `binding.lua` with a literal chord matching `"shortcut": "SUPER + SHIFT + F12"`.

```lua
o.bind("SUPER + SHIFT + F12", "Open example", "my-omarchy run demo-open -- my-omarchy run demo-app -- my-omarchy-fixture")
```

The outer action records shortcut activation. The inner action launches the app and records the observed launch. A direct launch outside this wrapper is outside coverage. Use unknown for actions without reliable observation. Keep unrelated code out of the snippets. Enabled Lua files execute as the user on configuration reload. Files other than Lua snippets and the Bash hooks below are unsupported and apply refuses them.

Use `omarchy menu keybindings --print` to check the existing combination. Record an intentional replacement using `o.rebind` and a human-readable `replaces` field naming the previous action. The automatic guard recognizes literal `o.bind` and `o.rebind` calls at the start of a line. Inspect dynamic or hardware-dependent bindings manually. After a Lua change the tool runs `hyprctl reload` and compares `hyprctl configerrors` to the baseline.

The generated file `~/.config/hypr/my-omarchy.lua` contains active snippets in ID order, each inside its own Lua block. One managed include goes in `~/.config/hypr/bindings.lua`. Keep manual edits outside marked sections. Update source records in Git and reconcile. The owner-local `~/.local/state/my-omarchy/eligible.json` maps active measurable IDs and installed apps to metric types.

## Independent application lifecycle

Register one [catalog entry](../tests/fixtures/app.json) per app. Pin the exact reviewed 40-character Git commit on GitHub. Only the test suite uses local repositories. The installer and uninstaller must be regular Bash scripts within that commit, run from the checkout root. They own their dependencies and must add or remove the declared executable on PATH.

Restore manages only a marked `install.personal` section of `~/.config/omarchy/extensions/omarchy-menu.jsonc`. Omarchy supports whole-line // comments and trailing commas. Avoid competing entries in that namespace. Search and status checks use local metadata and PATH.

1. Search for the app in the Omarchy menu or run `my-omarchy install APP-ID --launch`.
2. Check the displayed repository and commit before approving execution. A pinned commit identifies the exact source revision. Review both scripts and any downloaded dependencies. The explicit `--yes` flag skips confirmation.
3. Verify with `my-omarchy status APP-ID`. Exit codes 0, 1 and 2 mean present, absent and error respectively. PATH presence alone cannot distinguish another program with the same executable name.
4. Run `my-omarchy remove APP-ID` to invoke the pinned uninstaller. Successful install and removal automatically reconcile dependent settings. If a third-party script fails or reconciliation reports a conflict, inspect the actual app state before retrying.

## Automation hooks

Use category `automation`, measurement `automation`, one Bash file in `files` and a `hook` event. Supported events are `battery-low`, `font-set`, `post-boot`, `post-update`, `pre-refresh-pacman` and `theme-set`. Review scripts before applying, especially package hooks that can run during an authorized system update.

Restore creates one executable `~/.config/omarchy/hooks/<event>.d/my-omarchy-task-<id>` per active hook. The wrapper calls `my-omarchy run ID -- bash PATH "$@"`, passing through the original event arguments. Omarchy passes the theme slug, font name or battery percentage as the first argument for the corresponding event. The script lives in the checkout, so edits take effect at the next event. Disabling or retiring the record removes the managed wrapper on apply and preserves unrelated files. Rollback restores its previous state.

When a catalog exists, a separate post-boot hook reconciles installed app availability at login. It skips automatically applying changes if Git checks fail or the instructions, catalog, customizations, scripts or CLI have pending edits. Review pending changes and reconcile manually when appropriate. Removing the final catalog entry and applying removes this hook.

## Verification

Run `python3 -B tests/test_desktop.py` for local integration tests with a temporary home, mock Hyprland and a pinned disposable app. Before release, repeat in a disposable graphical session with the installed Omarchy shell. Confirm menu discovery, disabled state after installation, actual shortcut behavior, reactivation after removal, and restoration of existing settings. Confirm a second restore yields no drift.

## My Omarchy bar widget

Select the My Omarchy monogram (an M with a diamond) in the right section of the bar. The popup reads the local checkout each time it opens. Refresh after edits from another terminal. The icon counts uncommitted rows plus unpushed commits and hides the number at zero. Hover to see both counts. Local file events from inotifywait update the count without polling or contacting GitHub. Refresh the popup to reload the rows too.

- Each customization groups its record and implementation files. Other repository files get individual rows. Git-ignored files are excluded. Use Git directly for partially staged, oversized or unsupported files.
- **Undo** asks for confirmation, saves a private working copy under ~/.local/state/my-omarchy/undo-*, then restores that row to the last local commit. The desktop adapter reconciles affected settings. Undo does not uninstall apps or rewrite commits.
- **Save** checks the public tree, commits only the selected row and pushes to the current branch on origin. It requires a matching tracking branch. Existing local commits travel with the push, so the popup asks for confirmation when any are waiting. Check the diff and history before publishing. A basic file check cannot detect every secret.
- **Push** retries committed work without creating another commit. If the remote has diverged, reconcile manually. No force pushes.
- For an experiment, ask the agent to apply and validate it and leave it uncommitted for the bar. Changes already committed by an agent appear only in the waiting commit count.

The CLI bridge is `my-omarchy changes list`. The bar sends snapshot identifiers for actions so an edit after opening the popup requires a refresh. The plugin is restored with its registered files and the existing shell layout is preserved. Disable the record and apply to remove its bar entry.

Click a row to open a centered, floating terminal. Waiting commits use `git show`. Working changes show staged and unstaged patches separately, along with new files compared against /dev/null. The selected files share one Git pager. Press **q** in less to close, even for a one-line diff. A missing or disabled pager falls back to less. Viewing a diff never stages or publishes files. Refresh the bar if the checkout changed.
