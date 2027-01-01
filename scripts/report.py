import json
from pathlib import Path
import shutil
import subprocess
import sys
from registry import load, active, git


def history(root):
    try:
        lines = git(root,'log','--no-renames','--format=@%H %cs %s','--name-only',
                    '--','customizations','catalog').splitlines()
    except (subprocess.CalledProcessError,OSError):
        return {}
    result = {}
    for line in lines:
        if line.startswith('@'):
            sha, date, subject = (line[1:].split(' ',2)+[''])[:3]
            item = dict(commit=sha, date=date, subject=subject)
        elif line.startswith(('customizations/', 'catalog/')):
            parts = line.split('/')
            if len(parts)==2 and line.endswith('.json'):
                key = Path(line).stem
            elif len(parts)>=4:
                key = parts[2]
            else:
                continue
            items = result.setdefault(key,[])
            if not items or items[-1]!=item:
                items.append(item)
    return result


def query(filters):
    try:
        output = subprocess.run(['my-omarchy-tracker','query',*filters],
                                capture_output=True,check=True,timeout=4,text=True)
        data = json.loads(output.stdout)
        if data.get('schema_version')==1 and isinstance(data.get('records'),dict):
            return data
    except (ValueError,OSError,subprocess.SubprocessError):
        pass
    return dict(records={},status='Tracker unavailable',last_verified=None,machines=[])


def insights(row, duplicates):
    notices = []
    if row['state']!='enabled':
        return notices
    if row['effective']=='dormant':
        notices.append('Dependency unavailable. Check '+', '.join(row['depends_on']))
    if row['id'] in duplicates:
        notices.append('Also registered by '+', '.join(sorted(duplicates[row['id']])))
    usage = row['usage']
    if usage and row['effective']=='active':
        if usage.get('failures',0):
            notices.append(f"{usage['failures']} reported failures in this period")
        if row['measurement'] in ('activation','automation') and usage.get('eligible_days',0)>=90:
            notices.append(f"No recorded use for {usage['eligible_days']} fully observed days")
    return notices


def report(root,filters=(),inventory=False):
    records, apps = load(root)
    enabled = active(records,apps)
    log = history(root)
    data = {} if inventory else query(filters)
    duplicates = {}
    groups = {}
    for key, app in apps.items():
        groups.setdefault(('app',app['executable']),set()).add(key)
    for key, row in records.items():
        if key in enabled and row.get('shortcut'):
            groups.setdefault(('shortcut',row['shortcut'].lower().replace(' ','')),set()).add(key)
    for group in groups.values():
        if len(group)>1:
            for key in group:
                duplicates[key] = group-{key}
    rows = []
    for key in sorted(records.keys() | apps.keys()):
        if key in apps:
            app = apps[key]
            row = dict(id=key,name=app['name'],category='application',purpose=app['description'],
                       state='enabled',measurement='launch',depends_on=[],files=['catalog/'+key+'.json'],
                       effective='installed' if shutil.which(app['executable']) else 'available')
        else:
            row = records[key].copy()
            row['effective'] = ('active' if key in enabled else
                                'dormant' if row['state']=='enabled' else row['state'])
            row['files'] = ['customizations/'+row['category']+'/'+key+'/'+f
                            for f in ['record.json',*row['files']]]
        row['history'] = log.get(key,[])
        row['usage'] = data.get('records',{}).get(key)
        row['findings'] = insights(row,duplicates)
        rows.append(row)
    drift = []
    if not inventory:
        try:
            proc = subprocess.run([sys.executable,str(root/'scripts/desktop.py'),'drift'],
                                  capture_output=True,timeout=3,check=True,text=True)
            drift = json.loads(proc.stdout)
        except subprocess.CalledProcessError as exc:
            drift = [exc.stderr.strip()[:250] or 'Live comparison failed']
        except (OSError,ValueError,subprocess.SubprocessError):
            drift = ['Live comparison unavailable']
    try:
        changes = git(root,'status','--porcelain','--untracked-files=all','--','customizations','catalog').splitlines()
    except (OSError,subprocess.CalledProcessError):
        changes = []
    return dict(schema_version=1,records=rows,machines=data.get('machines',[]),drift=drift,
                changes=changes,sync=dict(status=data.get('status','Offline inventory'),
                                          last_verified=data.get('last_verified')))
