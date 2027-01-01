"""Integration rehearsal. Git, home, app and Hyprland are disposable fixtures."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import time

ROOT = Path(__file__).resolve().parents[1]


class DesktopTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.repo = base / "test checkout"
        self.home = base / "home"
        self.home.mkdir()
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        for name in ["AGENTS.md", "scripts/desktop.py", "scripts/registry.py", "scripts/report.py", "bin/my-omarchy"]:
            dest = self.repo / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, dest)
        self.env = dict(HOME=str(self.home), PATH=f"{self.bin}:/usr/bin:/bin",
                        MY_OMARCHY_TEST="1", GIT_CONFIG_NOSYSTEM="1",
                        PYTHONDONTWRITEBYTECODE="1")
        self.agents = self.home / ".agents/AGENTS.md"
        self.agents.parent.mkdir()
        self.agents.write_text("\n")
        self.menu = self.home / ".config/omarchy/extensions/omarchy-menu.jsonc"
        self.menu.parent.mkdir(parents=True)
        self.bindings = self.home / ".config/hypr/bindings.lua"
        self.bindings.parent.mkdir()
        self.lua = self.bindings.with_name("my-omarchy.lua")
        self.catalog = self.repo / "catalog/test-app.json"
        self.catalog.parent.mkdir()
        self.record = self.repo / "customizations/keybinding/test-key/record.json"
        self.record.parent.mkdir(parents=True)
        self.state = self.home / ".local/state/my-omarchy"
        self.stub("omarchy", 'echo "SUPER SHIFT + Q → Quit"')
        self.stub("hyprctl", """
echo "$1" >> "$HOME/log"
if [ "$1" = configerrors ] && grep -q BROKEN "$HOME/.config/hypr/my-omarchy.lua" 2>/dev/null; then
    echo "bad syntax"
fi
""")

    def stub(self, name, code):
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + code)
        path.chmod(0o700)

    def invoke(self, *args, code=0):
        proc = subprocess.run([sys.executable, "scripts/desktop.py", *args], env=self.env,
                              cwd=self.repo, text=True, capture_output=True, input="n\n", timeout=15)
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        return proc.stdout + proc.stderr

    def shortcut(self, key="T", dependency=False):
        binding = f"SUPER + SHIFT + {key}"
        self.record.write_text(json.dumps(dict(
            schema_version=1, id="test-key", name="Test", category="keybinding",
            state="enabled", purpose="Fixture", created="2027-01-01",
            files=["binding.lua"], depends_on=["app:test-app"] if dependency else [],
            shortcut=binding, measurement="activation")))
        self.record.with_name("binding.lua").write_text(
            f'o.bind("{binding}", "Test", "my-omarchy run test-key -- test-app")\n')

    def app(self):
        path = self.home / "fixture app"
        path.mkdir()
        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=Fixture", "-c",
                                            "user.email=local@localhost", *args],
                                           env=self.env, cwd=path, text=True).strip()
        git("init", "-q")
        script = path / "install.sh"
        script.write_text("""#!/bin/bash
cat > "$HOME/.local/bin/test-app" <<'EOF'
#!/bin/sh
echo launched > "$HOME/launched"
EOF
chmod +x "$HOME/.local/bin/test-app"
""")
        (path / "remove.sh").write_text('unlink "$HOME/.local/bin/test-app"\n')
        git("add", ".")
        git("commit", "-qm", "Functional release")
        revision = git("rev-parse", "HEAD")
        script.write_text("exit 42\n")
        git("commit", "-qam", "Do not run HEAD")
        self.catalog.write_text(json.dumps(dict(id="test-app", name="Test app",
            description="Example", repository=str(path), revision=revision,
            executable="test-app", installer="install.sh", uninstaller="remove.sh")))

    def test_automation_hook_lifecycle(self):
        folder = self.repo / "customizations/automation/test-hook"
        folder.mkdir(parents=True)
        record = folder / "record.json"
        data = dict(schema_version=1, id="test-hook", name="Test", category="automation",
                    state="enabled", purpose="Fixture", created="2027-01-01",
                    files=["test.sh"], depends_on=[], hook="theme-set", measurement="automation")
        record.write_text(json.dumps(data))
        (folder / "test.sh").write_text('printf "%s\\n" "$@" > "$HOME/arguments"\n')
        hooks = self.home / ".config/omarchy/hooks/theme-set.d"
        hooks.mkdir(parents=True)
        custom = hooks / "my-omarchy-task-personal"
        custom.write_text("# personal")
        wrapper = hooks / "my-omarchy-task-test-hook"
        self.assertIn(str(wrapper.relative_to(self.home)), json.loads(self.invoke("drift")))
        self.invoke("apply")
        self.assertTrue(os.access(wrapper, os.X_OK))
        subprocess.run([wrapper, "two words", "$literal"], check=True, env=self.env)
        self.assertEqual((self.home / "arguments").read_text(), "two words\n$literal\n")
        self.assertEqual(json.loads(self.invoke("drift")), [])
        for state in ("disabled", "retired"):
            record.write_text(json.dumps(dict(data, state=state)))
            self.invoke("apply")
            self.assertFalse(wrapper.exists())
            self.assertEqual(custom.read_text(), "# personal")
            self.invoke("rollback")
            self.assertTrue(wrapper.exists())
        wrapper.write_text("# mine")
        record.write_text(json.dumps(data))
        self.assertIn("unmanaged hook", self.invoke("apply", code=2))
        self.assertEqual(wrapper.read_text(), "# mine")

    def test_boot_reconcile_only_with_clean_managed_sources(self):
        self.app()
        self.shortcut(dependency=True)
        for cmd in (["init", "-q"], ["add", "."], ["commit", "-qm", "Fixture"]):
            subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=local@localhost",
                            *cmd], cwd=self.repo, env=self.env, check=True)
        self.invoke("apply")
        hook = self.home / ".config/omarchy/hooks/post-boot.d/my-omarchy-reconcile"
        self.assertTrue(hook.exists())
        self.stub("test-app", "exit 0")
        source = self.record.with_name("binding.lua")
        original = source.read_text()
        source.write_text(original + "-- uncommitted edit\n")
        subprocess.run([hook], env=self.env, check=True)
        self.assertFalse(self.lua.exists())
        source.write_text(original)
        subprocess.run([hook], env=self.env, check=True, capture_output=True)
        self.assertIn("o.bind", self.lua.read_text())
        (self.bin / "test-app").unlink()
        subprocess.run([hook], env=self.env, check=True, capture_output=True)
        self.assertEqual(self.lua.read_text(), "")

    def test_empty_restore_and_undo(self):
        self.assertIn("AGENTS.md", self.invoke("preview"))
        self.assertFalse(self.state.exists())
        self.assertFalse(self.agents.is_symlink())
        self.invoke("apply")
        self.assertEqual(self.agents.resolve(), self.repo / "AGENTS.md")
        self.assertFalse(self.menu.exists())
        self.assertEqual(json.loads(self.invoke("drift")), [])
        self.assertIn("current", self.invoke("apply"))
        self.invoke("rollback")
        self.assertFalse(self.agents.is_symlink())
        self.assertEqual(self.agents.read_text(), "\n")
        self.assertFalse((self.bin / "my-omarchy").exists())

    def test_manual_instructions(self):
        self.agents.write_text("Do not replace")
        self.assertIn("merge existing", self.invoke("apply", code=2))
        self.assertEqual("Do not replace", self.agents.read_text())

    def test_catalog_lifecycle(self):
        self.app()
        self.shortcut(dependency=True)
        original = '{\n  // personal\n  "old": {"label": "retain"},\n}\n'
        self.menu.write_text(original)
        self.bindings.write_text("-- mine\n")
        self.invoke("apply")
        self.assertIn("install.personal.test-app", self.menu.read_text())
        self.assertIn("// personal", self.menu.read_text())
        self.assertFalse(self.lua.exists())
        self.invoke("status", "test-app", code=1)
        self.stub("my-omarchy-tracker", 'echo "$@" >> "$HOME/metrics"')
        self.invoke("install", "test-app", "--yes", "--launch")
        self.invoke("status", "test-app")
        for _ in range(100):
            if (self.home / "launched").exists() and (self.home / "metrics").exists():
                break
            time.sleep(0.02)
        self.assertTrue((self.home / "launched").exists())
        self.assertIn("emit test-app launch", (self.home / "metrics").read_text())
        self.assertEqual(json.loads((self.state / "eligible.json").read_text()),
                         {"test-app": "launch", "test-key": "activation"})
        self.assertIn("o.bind", self.lua.read_text())
        self.assertEqual(self.bindings.read_text().count("dofile"), 1)
        self.assertIn("current", self.invoke("reconcile"))
        self.invoke("remove", "test-app", "--yes")
        self.assertEqual(self.bindings.read_text(), "-- mine\n")
        self.invoke("status", "test-app", code=1)
        self.catalog.unlink()
        self.record.unlink()
        self.invoke("apply")
        self.assertEqual(self.menu.read_text(), original)

    def test_conflicts(self):
        self.shortcut("Q")
        self.assertIn("shortcut conflict", self.invoke("apply", code=2))
        self.assertFalse(self.agents.is_symlink())
        self.menu.write_text("{broken")
        self.invoke("apply", code=2)
        self.assertEqual(self.menu.read_text(), "{broken")

    def test_rollback_preserves_later_changes(self):
        self.shortcut()
        self.invoke("apply")
        self.bindings.write_text("-- concurrent edit")
        self.assertIn("changed since restore", self.invoke("rollback", code=2))
        self.assertEqual(self.bindings.read_text(), "-- concurrent edit")

    def test_modified_block_and_deliberate_rebind(self):
        self.shortcut("Q")
        source = self.record.with_name("binding.lua")
        source.write_text(source.read_text().replace("o.bind", "o.rebind"))
        self.assertIn("needs replaces", self.invoke("preview", code=2))
        record = json.loads(self.record.read_text())
        self.record.write_text(json.dumps(dict(record, replaces="Quit")))
        self.invoke("apply")
        self.lua.write_text(self.lua.read_text().replace("Test", "Changed"))
        self.assertIn("modified managed block", self.invoke("apply", code=2))
        self.assertIn("Changed", self.lua.read_text())

    def test_fail_closed_for_unsafe_pins_and_cancellation(self):
        self.app()
        app = json.loads(self.catalog.read_text())
        self.catalog.write_text(json.dumps(dict(app, revision="HEAD")))
        self.assertIn("full revision", self.invoke("install", "test-app", "--yes", code=2))
        self.catalog.write_text(json.dumps(dict(app, installer="../other.sh")))
        self.assertIn("invalid installer", self.invoke("install", "test-app", "--yes", code=2))
        self.catalog.write_text(json.dumps(app))
        self.assertIn("cancelled", self.invoke("install", "test-app", code=2))
        self.assertFalse((self.bin / "test-app").exists())

    def test_second_rollback_steps_back_through_history(self):
        self.invoke("apply")
        self.shortcut()
        self.invoke("apply")
        self.invoke("rollback")
        self.assertFalse(self.bindings.exists())
        self.assertTrue(self.agents.is_symlink())
        self.invoke("rollback")
        self.assertFalse(self.agents.is_symlink())
        self.assertFalse(self.bindings.exists())

    def test_failure_during_apply_preserves_concurrent_edit(self):
        self.shortcut()
        self.stub("omarchy", 'echo "SUPER SHIFT + Q → Quit"\necho changed > "$HOME/.config/hypr/bindings.lua"')
        self.assertIn("concurrent edit", self.invoke("apply", code=2))
        self.assertEqual(self.bindings.read_text(), "changed\n")
        self.assertFalse(self.lua.exists())
        self.assertFalse(self.agents.is_symlink())

    def test_failed_reload_restores_everything(self):
        self.shortcut("BROKEN")
        self.assertIn("bad syntax", self.invoke("apply", code=2))
        self.assertFalse(self.bindings.exists())
        self.assertFalse(self.lua.exists())
        self.assertFalse(self.agents.is_symlink())
        self.assertEqual((self.home / "log").read_text().count("reload"), 2)


if __name__ == "__main__":
    unittest.main()
