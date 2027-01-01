"""Resolve core components by reviewed commit, test and optionally install them."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]


def execute(args,cwd):
    subprocess.run(args,cwd=cwd,check=True)


def git(path,*args):
    return subprocess.check_output(['git','-C',path,*args],text=True).strip()


def source(name, local):
    if local:
        path=(Path(local).resolve()/name)
        if not (path/'.git').is_dir():
            raise ValueError(f'No source repository at {path}')
        return str(path)
    origin=git(ROOT,'config','--get','remote.origin.url')
    match=re.fullmatch(r'(?:https://github\.com/|git@github\.com:)([a-zA-Z0-9_-]+)/my-omarchy(?:\.git)?',origin)
    if not match:
        raise ValueError('Use a GitHub origin or specify a local component directory')
    return f'https://github.com/{match[1]}/{name}.git'


def main(mode,local):
    lock=json.loads((ROOT/'components.json').read_text())
    names=['my-omarchy-tracker','my-omarchy-dashboard']
    if set(lock)!=set(names) or any(not re.fullmatch('[0-9a-f]{40}',v) for v in lock.values()):
        raise ValueError('invalid component lock')
    for name in names:
        print(f"{name} at {lock[name]}",flush=True)
    print('Install the dashboard in ~/.local, tracker in /opt and systemd services for this owner.',flush=True)
    if mode=='preview':
        return
    if mode not in ('stage','apply'):
        raise ValueError('unknown installer mode')
    if mode=='apply':
        if not Path('/usr/share/omarchy').is_dir() or os.getuid()==0:
            raise ValueError('Run as the Omarchy desktop owner')
        for command in ['sudo','systemctl','omarchy']:
            if not shutil.which(command):
                raise ValueError('Missing '+command)
    with tempfile.TemporaryDirectory(prefix='my-omarchy-build-') as folder:
        base=Path(folder)
        for name in names:
            path=base/name
            path.mkdir()
            git(path,'init','-q')
            git(path,'fetch','--no-tags','--depth=1',source(name,local),lock[name])
            git(path,'checkout','--quiet','--detach',lock[name])
            if git(path,'rev-parse','HEAD')!=lock[name]:
                raise ValueError('component verification failed')
        tracker, dashboard = [base/name for name in names]
        execute([sys.executable,'-m','unittest','discover','-s','tests'],ROOT)
        execute([sys.executable,'-m','unittest','discover','-s','tests'],tracker)
        execute(['bin/test'],dashboard)
        execute([sys.executable,'tests/rehearse.py',str(tracker)],ROOT)
        prefix=base/'staged'
        execute(['cmake','--install','build','--prefix',str(prefix)],dashboard)
        if mode=='stage':
            print('All checks passed. Disposable stage only.')
            return
        import pwd
        owner=pwd.getpwuid(os.getuid()).pw_name
        execute(['sudo','./install.sh',owner],tracker)
        execute(['cmake','--install','build','--prefix',str(Path.home()/'.local')],dashboard)
        execute(['./restore.sh','--apply'],ROOT)
        if sys.stdin.isatty():
            remote=input('Private GitHub stats repository OWNER/REPO (Enter for local only): ').strip()
            if remote:
                if not re.fullmatch(r'[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+',remote):
                    raise ValueError('Invalid repository')
                if input('Create a new private repository with gh? [y/N] ').lower()=='y':
                    execute(['./setup-private.sh',remote],tracker)
                else:
                    execute(['sudo','./authorize.sh',remote],tracker)


if __name__=='__main__':
    try:
        main(*sys.argv[1:])
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
