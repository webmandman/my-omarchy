#!/usr/bin/env python3
"""Plan and reconcile owner-level Omarchy integrations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

from registry import active, load, check_identity

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home().resolve()
STATE = HOME / ".local/state/my-omarchy"
HISTORY = STATE / "desktop-backups"
AGENTS = ".agents/AGENTS.md"
BINDINGS = ".config/hypr/bindings.lua"
LUA = ".config/hypr/my-omarchy.lua"
MENU = ".config/omarchy/extensions/omarchy-menu.jsonc"
ELIGIBLE = ".local/state/my-omarchy/eligible.json"
PLACEHOLDER = "<!-- Your instructions for every coding agent. Omarchy links this file into each agent harness (Claude Code, Codex, Pi, OpenCode, and the rest), so what you write here applies to all of them. -->"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def target(name):
    path = HOME / name
    if not path.parent.resolve().is_relative_to(HOME):
        raise ValueError(f"unsafe destination {name}")
    return path


def snapshot(name):
    path = target(name)
    if path.is_symlink():
        return {"link": os.readlink(path)}
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError(f"expected file at {name}")
    return {"text": path.read_bytes().decode(), "mode": path.stat().st_mode & 0o777}


def replace(name, old, new):
    path = target(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        tmp = Path(folder) / "new"
        if new is not None:
            if "link" in new:
                tmp.symlink_to(new["link"])
            else:
                tmp.write_text(new["text"])
                tmp.chmod(new["mode"])
        if snapshot(name) != old:
            raise ValueError(f"concurrent edit at {name}")
        if new is None:
            path.unlink()
        else:
            tmp.replace(path)


def managed(prefix, content):
    if not content:
        return ""
    return (f"{prefix} my-omarchy begin {digest(content)}\n"
            f"{content}{prefix} my-omarchy end\n")


def split_managed(prefix, text):
    """Keep all user bytes including comments outside a single owned block."""
    tag = re.escape(prefix) + " my-omarchy "
    match = re.search(r"^" + tag + r"begin ([\da-f]{64})\n(.*?)^" + tag + r"end\n",
                      text, re.M | re.S)
    body = ""
    if match:
        body = match[2]
        if digest(body) != match[1]:
            raise ValueError("modified managed block, review changes before applying")
        text = text[:match.start()] + text[match.end():]
    if re.search("^" + tag, text, re.M):
        raise ValueError("unexpected managed markers")
    return text, body


def unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate menu keys")
    return obj


def menu(text, apps):
    # Match Omarchy's JSONC dialect (whole-line comments and trailing commas).
    text, _ = split_managed("//", text)
    if not text and not apps:
        return ""
    text = text or "{\n}\n"
    raw = re.sub(r"^[ \t]*//[^\n]*", "", text, flags=re.M)
    raw = re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])', lambda m: m[1] or "", raw)
    existing = json.loads(raw, object_pairs_hook=unique_keys)
    if not isinstance(existing, dict):
        raise ValueError("expected a menu object")
    if not apps:
        return text
    if any(k == "install.personal" or k.startswith("install.personal.") for k in existing):
        raise ValueError("install.personal menu namespace already used")
    entries = {"install.personal": {"label": "Personal Apps"}}
    helper = shlex.join(["python3", str(ROOT / "scripts/desktop.py")])
    for key, app in sorted(apps.items()):
        if not re.fullmatch("[a-z0-9][a-z0-9_-]*", key):
            raise ValueError("invalid menu id")
        entries["install.personal." + key] = {
            "label": app["name"], "description": app["description"],
            "disabled": f"{helper} status {key}",
            "action": f"xdg-terminal-exec -e {helper} install {key} --launch",
        }
    rows = "".join(f"  {json.dumps(k)}: {json.dumps(v)},\n" for k, v in entries.items())
    start = re.search(r"^[ \t]*\{", text, re.M).end()
    if text[start:start+1] != "\n":
        text = text[:start] + "\n" + text[start:]
    return text[:start+1] + managed("//", rows) + text[start+1:]


def chord(label):
    return tuple(sorted(re.split(r"[+\s]+", label.upper().strip())))


def shortcuts(lua):
    pattern = r"""^\s*o\.(rebind|bind)\s*\(\s*['"]([^'"]+)['"]"""
    seen = {}
    for action, key in re.findall(pattern, lua, re.M):
        if chord(key) in seen:
            raise ValueError(f"duplicate managed shortcut {key}")
        seen[chord(key)] = action
    return seen


def check_keys(before, after):
    new_keys = shortcuts(after)
    old_keys = shortcuts(before)
    if not new_keys:
        return
    rows = subprocess.check_output(["omarchy", "menu", "keybindings", "--print"], text=True)
    if not rows.strip():
        raise ValueError("no live keybindings available")
    for row in rows.splitlines():
        for label in row.split("→")[0].split("/"):
            key = chord(label)
            if new_keys.get(key) == "bind" and key not in old_keys:
                raise ValueError(f"shortcut conflict: {row}")


HOOK_ROOT = ".config/omarchy/hooks"
HOOKS = {"battery-low", "font-set", "post-boot", "post-update", "pre-refresh-pacman", "theme-set"}
BOOT = HOOK_ROOT + "/post-boot.d/my-omarchy-reconcile"


def hook_path(name):
    pattern = rf"{re.escape(HOOK_ROOT)}/([a-z-]+)\.d/my-omarchy-task-[a-z][a-z0-9-]{{0,62}}"
    match = re.fullmatch(pattern, name)
    return name == BOOT or bool(match and match[1] in HOOKS)


def plan_hooks(records, enabled, apps, stage):
    wanted = {}
    cli = str(ROOT / "bin/my-omarchy")
    if apps:
        # Skip on Git errors as well as unreviewed local changes.
        wanted[BOOT] = (
            f"cd -- {shlex.quote(str(ROOT))} || exit 1\n"
            '[[ $(git rev-parse --show-toplevel) == "$PWD" ]] || exit 1\n'
            'pending=$(git status --porcelain --untracked-files=all -- '
            'AGENTS.md catalog customizations scripts bin) || exit 1\n'
            '[[ -z "$pending" ]] || exit 0\n'
            'exec bin/my-omarchy reconcile\n'
        )
    for key in sorted(enabled):
        record = records[key]
        if "hook" not in record:
            continue
        event = record["hook"]
        if (event not in HOOKS or record["category"] != "automation"
                or len(record["files"]) != 1 or not record["files"][0].endswith(".sh")):
            raise ValueError(f"invalid automation hook for {key}")
        script = ROOT / "customizations/automation" / key / record["files"][0]
        cmd = shlex.join([cli, "run", key, "--", "bash", str(script)])
        wanted[f"{HOOK_ROOT}/{event}.d/my-omarchy-task-{key}"] = f'exec {cmd} "$@"\n'

    candidates = set(wanted)
    for event in HOOKS:
        folder = target(f"{HOOK_ROOT}/{event}.d")
        if folder.is_symlink():
            if any(target(name).parent == folder for name in wanted):
                raise ValueError(f"resolve hook directory symlink before managing {folder}")
            continue
        for script in folder.glob("my-omarchy-*"):
            name = str(script.relative_to(HOME))
            if hook_path(name) and script.is_file():
                candidates.add(name)
    for name in sorted(candidates):
        old = snapshot(name)
        if old:
            text = old.get("text", "")
            if not text.startswith("#!/bin/bash\n# my-omarchy begin "):
                if name in wanted:
                    raise ValueError(f"unmanaged hook at {name}")
                continue
            rest, _ = split_managed("#", text)
            if rest != "#!/bin/bash\n":
                raise ValueError(f"modified hook at {name}")
        new = None
        if name in wanted:
            new = {"text": "#!/bin/bash\n" + managed("#", wanted[name]), "mode": 0o700}
        stage(name, old, new)


PLUGIN_ID = "webmandman.my-omarchy"
PLUGIN_FOLDER = ".config/omarchy/plugins/" + PLUGIN_ID
PLUGIN_FILES = ("BarWidget.qml", "i18n/en.json", "manifest.json")
SHELL = ".config/omarchy/shell.json"


def plan_bar(records, enabled, stage, edit):
    key = "my-omarchy-bar"
    if key not in records:
        return
    record = records[key]
    if record["category"] != "plugin" or set(record["files"]) != {PLUGIN_ID+"/"+f for f in PLUGIN_FILES}:
        raise ValueError("unexpected bar plugin layout")
    source = ROOT / "customizations/plugin" / key / PLUGIN_ID
    if json.loads((source / "manifest.json").read_text()).get("id") != PLUGIN_ID:
        raise ValueError("invalid bar plugin ID")
    if target(PLUGIN_FOLDER).is_symlink():
        raise ValueError("unexpected plugin symlink")
    def layout(text):
        if not text:
            raise ValueError("Missing Omarchy shell settings")
        cfg = json.loads(text, object_pairs_hook=unique_keys)
        sections = cfg["bar"]["layout"]
        current = [(items,item) for items in sections.values() if isinstance(items,list)
                   for item in items if isinstance(item,dict) and item.get("id")==PLUGIN_ID]
        if bool(current) == (key in enabled):
            return text
        if current:
            for items,item in current:
                items.remove(item)
        else:
            items = sections["right"]
            pos = next((i for i,item in enumerate(items) if item.get("id")=="omarchy.agents"),len(items))
            items.insert(pos,{"id":PLUGIN_ID})
        return json.dumps(cfg,indent=2,ensure_ascii=False)+"\n"

    if key in enabled:
        for filename in PLUGIN_FILES:
            name = PLUGIN_FOLDER + "/" + filename
            old = snapshot(name)
            new = {"text":(source/filename).read_text(), "mode":0o600}
            if old and old!=new:
                # Replace only files installed by the latest matching successful transaction.
                for log in sorted(HISTORY.glob("*.done"), reverse=True):
                    entry = json.loads(log.read_text()).get(name)
                    if entry:
                        if entry["after"]!=old:
                            raise ValueError(f"Modified plugin file: {name}")
                        break
                else:
                    raise ValueError(f"Unmanaged plugin file: {name}")
            stage(name,old,new)
    edit(SHELL,layout)


def plan(records, apps):
    changes = {}

    def stage(name, old, new):
        if new != old:
            changes[name] = {"before": old, "after": new}

    def edit(name, transform):
        old = snapshot(name)
        if old and "link" in old:
            raise ValueError(f"resolve symlink manually before managing {name}")
        text = transform(old["text"] if old else "")
        new = {"text": text, "mode": old["mode"] if old else 0o600}
        stage(name, old, new if text or old else None)

    src = ROOT / "AGENTS.md"
    if not src.is_file():
        raise ValueError("repository AGENTS.md missing")
    old = snapshot(AGENTS)
    if old and target(AGENTS).resolve() != src:
        if "link" in old or old["text"].strip() not in ("", PLACEHOLDER, src.read_text().strip()):
            raise ValueError("merge existing ~/.agents/AGENTS.md before linking")
    stage(AGENTS, old, {"link": str(src)})

    link = ".local/bin/my-omarchy"
    old = snapshot(link)
    wanted = {"link": str(ROOT / "bin/my-omarchy")}
    if old and old != wanted:
        raise ValueError(f"existing executable at {link}")
    stage(link, old, wanted)
    enabled = active(records, apps)
    eligible = {key: r["measurement"] for key, r in records.items()
                if key in enabled and r["measurement"] in ("activation", "automation", "launch")}
    eligible.update({key: "launch" for key, app in apps.items() if shutil.which(app["executable"])})
    edit(ELIGIBLE, lambda _: json.dumps(eligible, sort_keys=True) + "\n")
    if apps or target(MENU).exists():
        edit(MENU, lambda text: menu(text, apps))

    plan_bar(records, enabled, stage, edit)
    plan_hooks(records, enabled, apps, stage)
    snippets = []
    for key in sorted(enabled):
        record = records[key]
        if "hook" in record or key=="my-omarchy-bar":
            continue
        for filename in record["files"]:
            if not filename.endswith(".lua"):
                raise ValueError(f"unavailable desktop adapter: {filename}")
            path = ROOT / "customizations" / record["category"] / key / filename
            snippet = path.read_text()
            bindings = shortcuts(snippet)
            if "rebind" in bindings.values() and not record.get("replaces"):
                raise ValueError(f"{key}: intentional o.rebind needs replaces")
            if bindings and "shortcut" in record and chord(record["shortcut"]) not in bindings:
                raise ValueError(f"{key}: shortcut metadata differs from Lua")
            snippets.append(f"-- {key}\ndo\n{snippet}\nend\n")
    body = "".join(snippets)
    shortcuts(body)
    if body or target(LUA).exists() or (
            target(BINDINGS).is_file() and not target(BINDINGS).is_symlink()
            and "-- my-omarchy begin " in target(BINDINGS).read_text()):
        def generate(text):
            rest, _ = split_managed("--", text)
            if rest:
                raise ValueError(f"unmanaged file at {LUA}")
            return managed("--", body)

        def include(text):
            rest, _ = split_managed("--", text)
            if not body:
                return rest
            if rest and not rest.endswith("\n"):
                rest += "\n"
            return rest + managed("--", 'dofile(os.getenv("HOME") .. "/.config/hypr/my-omarchy.lua")\n')

        # Remove an include before clearing its target. Install it after writing Lua.
        edits = [(LUA, generate), (BINDINGS, include)]
        for name, fn in edits if body else reversed(edits):
            edit(name, fn)
    return changes


def errors():
    return subprocess.check_output(["hyprctl", "configerrors"], text=True).strip()


def reload_hypr(baseline):
    subprocess.run(["hyprctl", "reload"], check=True)
    current = errors()
    if current and current.lower() != "ok" and current != baseline:
        raise ValueError(f"Hyprland reported {current}")


def transact(changes, *, undo=False):
    if not changes:
        return
    hypr = changes.keys() & {LUA, BINDINGS}
    if hypr:
        change = changes.get(LUA, {})
        check_keys(*[(change.get(k) or {}).get("text", "") for k in ("before", "after")])
        baseline = errors()
    target(".local/state/my-omarchy/desktop-backups/journal")
    HISTORY.mkdir(mode=0o700, parents=True, exist_ok=True)
    entry = HISTORY / f"{time.time_ns()}.json"
    for item in changes.values():
        item["sha256"] = digest(json.dumps(item["before"], sort_keys=True))
    with open(entry, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
        json.dump(changes, stream)
        stream.flush()
        os.fsync(stream.fileno())
    applied = []
    try:
        for name, item in changes.items():
            replace(name, item["before"], item["after"])
            applied.append(name)
        if hypr:
            reload_hypr(baseline)
        entry.rename(entry.with_suffix(".inverse" if undo else ".done"))
    except (Exception, KeyboardInterrupt):
        for name in reversed(applied):
            try:
                replace(name, changes[name]["after"], changes[name]["before"])
            except (ValueError, OSError) as error:
                print(f"manual recovery needed: {error}", file=sys.stderr)
        if hypr and set(applied) & hypr:
            reload_hypr(baseline)
        raise


def rollback():
    entries = sorted(HISTORY.glob("*.done"))
    if not entries:
        raise ValueError("no previous desktop transaction")
    previous = json.loads(entries[-1].read_text())
    inverse = {}
    for name, item in reversed(previous.items()):
        if (name not in {AGENTS, BINDINGS, LUA, MENU, ELIGIBLE, ".local/bin/my-omarchy"}
                and name!=SHELL and name not in {PLUGIN_FOLDER+"/"+f for f in PLUGIN_FILES}
                and not hook_path(name)):
            raise ValueError(f"unexpected backup path {name}")
        if digest(json.dumps(item["before"], sort_keys=True)) != item["sha256"]:
            raise ValueError(f"corrupt backup for {name}")
        if snapshot(name) != item["after"]:
            raise ValueError(f"changed since restore: {name}")
        inverse[name] = {"before": item["after"], "after": item["before"]}
    transact(inverse, undo=True)
    entries[-1].rename(entries[-1].with_suffix(".undone"))


def run_app(app, operation, yes, launch):
    installing = operation == "install"
    exe = app["executable"]
    if bool(shutil.which(exe)) != installing:
        rev = app["revision"]
        print(f"{operation} {app['name']} from {app['repository']} at {rev}", flush=True)
        if not yes and input("Run this project's script? [y/N] ").lower() != "y":
            raise ValueError("cancelled")
        with tempfile.TemporaryDirectory() as folder:
            checkout = Path(folder)
            def git(*args):
                return subprocess.check_output(["git", "-C", folder, *args], text=True).strip()
            git("init", "-q")
            git("fetch", "--no-tags", "--depth=1", app["repository"], rev)
            git("checkout", "-q", "--detach", rev)
            if git("rev-parse", "HEAD") != rev:
                raise ValueError("unexpected app revision")
            script = checkout / app["installer" if installing else "uninstaller"]
            if script.resolve() != script or not script.is_file():
                raise ValueError("installer must be a regular file inside checkout")
            subprocess.run(["bash", str(script)], cwd=folder, check=True)
        if bool(shutil.which(exe)) != installing:
            raise ValueError(f"{operation} did not change availability of {exe} on PATH")
    transact(plan(*load(ROOT)))
    if installing and launch:
        subprocess.Popen([str(ROOT / "bin/my-omarchy"), "run", app["id"], "--", exe],
                         cwd=HOME, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("preview", "apply", "drift", "reconcile", "rollback"):
        commands.add_parser(name)
    for name in ("status", "install", "remove"):
        cmd = commands.add_parser(name)
        cmd.add_argument("id")
        if name != "status":
            cmd.add_argument("--yes", action="store_true")
        if name == "install":
            cmd.add_argument("--launch", action="store_true")
    args = parser.parse_args()
    if args.command == "rollback":
        rollback()
        return 0
    records, apps = load(ROOT)
    if args.command not in {"status", "drift"}:
        check_identity(ROOT, records)
    if args.command in {"status", "install", "remove"}:
        if args.id not in apps:
            raise ValueError("unknown catalog ID")
        app = apps[args.id]
        if args.command == "status":
            return 0 if shutil.which(app["executable"]) else 1
        run_app(app, args.command, args.yes, getattr(args, "launch", False))
        return 0
    changes = plan(records, apps)
    if args.command == "drift":
        print(json.dumps(list(changes)))
        return 0
    for key in sorted(records.keys() - active(records, apps)):
        print(f"Inactive: {key}")
    for path in changes:
        print(f"Change ~/{path}")
    if not changes:
        print("Desktop is current")
    elif args.command == "preview" and changes.keys() & {LUA, BINDINGS}:
        print("Live shortcut checks and Hyprland validation run on apply.")
    if args.command != "preview":
        transact(changes)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.CalledProcessError, EOFError) as error:
        print(f"desktop: {error}", file=sys.stderr)
        sys.exit(2)
