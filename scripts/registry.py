"""Offline registry. Only read declarative files here, never run a catalog entry."""
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

ID = r'[a-z][a-z0-9-]{0,62}'
METRICS = {'activation','launch','automation','unknown','always-on'}
STATES = {'enabled','disabled','retired'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def object_fields(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f'duplicate key {key}')
        obj[key] = value
    return obj


def check_path(path, base):
    require(path.is_relative_to(base), f'outside registry: {path}')
    for part in path.relative_to(base).parts:
        base = base / part
        require(not base.is_symlink(), f'unexpected symlink: {base}')


def read(path, root, fields, optional=()):
    check_path(path, root)
    row = json.loads(path.read_text(), object_pairs_hook=object_fields)
    require(isinstance(row, dict), f'{path}: expected object')
    require(set(fields) <= row.keys() <= set(fields) | set(optional),
            f'{path}: missing or unknown fields')
    require(type(row.get('schema_version', 1)) is int and row.get('schema_version', 1) == 1,
            f'{path}: unsupported version')
    for key in row:
        value = row[key]
        if key in ('files','depends_on','related'):
            require(isinstance(value,list) and all(isinstance(v,str) for v in value)
                    and len(value)==len(set(value)), f'{path}: invalid {key}')
        elif key!='schema_version':
            require(isinstance(value,str) and value.strip() and value.isprintable(),
                    f'{path}: invalid {key}')
    require(re.fullmatch(ID,row['id']), f'{path}: invalid id')
    return row


def load(root):
    root = Path(root).resolve()
    records, apps = {}, {}
    for directory in ('customizations','catalog'):
        check_path(root/directory, root)
        for p in (root/directory).rglob('*'):
            check_path(p, root)
            if p.name == 'record.json' or (directory=='catalog' and p.suffix=='.json'):
                require(len(p.relative_to(root).parts)==(2 if directory=='catalog' else 4),
                        f'{p}: misplaced entry')
    for path in sorted((root/'catalog').glob('*.json')):
        a = read(path,root,'id name description repository revision installer uninstaller executable'.split(),('schema_version',))
        key = a['id']
        require(key==path.stem, f'{path}: id must match filename')
        repo = a['repository']
        require(re.fullmatch(r'https://github\.com/[A-Za-z0-9_-]+/[A-Za-z0-9_][A-Za-z0-9_.-]*',repo)
                or (os.getenv('MY_OMARCHY_TEST')=='1' and Path(repo).is_absolute()),
                f'{key}: expected a GitHub HTTPS repository')
        require(re.fullmatch('[0-9a-f]{40}',a['revision']), f'{key}: pin a full revision')
        for k in ('installer','uninstaller','executable'):
            pattern = r'[A-Za-z0-9_][A-Za-z0-9_.+-]*'
            require(re.fullmatch(pattern if k=='executable' else f'{pattern}(/'+pattern+')*',a[k]),
                    f'{key}: invalid {k}')
        apps[key] = a
    for path in sorted((root/'customizations').glob('*/*/record.json')):
        r = read(path,root,'schema_version id name purpose category state created files depends_on measurement'.split(),('related','shortcut','replaces','hook'))
        key = r['id']
        require(key not in apps and key not in records, f'duplicate id {key}')
        require(re.fullmatch(ID,r['category']) and path.parts[-3:-1]==(r['category'],key),
                f'{key}: unexpected record path')
        require(datetime.date.fromisoformat(r['created']).isoformat()==r['created'],f'{key}: bad date')
        require(r['state'] in STATES and r['measurement'] in METRICS,f'{key}: bad state or metric')
        for name in r['files']:
            require(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.+-]*(/[A-Za-z0-9_][A-Za-z0-9_.+-]*)*',name)
                    and name!='record.json' and (path.parent/name).is_file(), f'{key}: invalid file {name}')
        if 'hook' in r:
            require(r['hook'] in ('post-boot','post-update','theme-set','font-set','battery-low','pre-refresh-pacman')
                    and r['category']=='automation' and len(r['files'])==1
                    and r['files'][0].endswith('.sh') and r['measurement'] in ('automation','unknown'),
                    f'{key}: invalid hook configuration')
        records[key] = r
    visited = set()
    def visit(key,stack):
        require(key not in stack, f'cycle involving {key}')
        if key in visited:
            return
        row = records[key]
        for dep in row.get('related',[])+row['depends_on']:
            require((dep.startswith('app:') and dep[4:] in apps) or dep in records,
                    f'{key}: unresolved reference {dep}')
        for dep in row['depends_on']:
            if dep in records:
                visit(dep, stack | {key})
        visited.add(key)
    for key in records:
        visit(key,set())
    return records,apps


def active(records, apps):
    ready = {'app:'+key for key,a in apps.items() if shutil.which(a['executable'])}
    while True:
        more = {k for k,r in records.items() if r['state']=='enabled'
                and set(r['depends_on']) <= ready} - ready
        if not more:
            return ready & records.keys()
        ready.update(more)


def git(root,*args):
    return subprocess.run(['git','-C',str(root),*args],text=True,capture_output=True,check=True).stdout


def check_identity(root, records):
    # Retired records remain in the tree. Changing identity requires a new ID.
    try:
        names = git(root,'ls-tree','-r','--name-only','HEAD','--','customizations').splitlines()
    except (OSError,subprocess.CalledProcessError):
        return
    for name in names:
        if name.endswith('/record.json'):
            old = json.loads(git(root,'show','HEAD:'+name))
            key = old['id']
            require(key in records and old['created']==records[key]['created'],
                    f'{key}: retain the original record and creation date, retire instead of deleting')
