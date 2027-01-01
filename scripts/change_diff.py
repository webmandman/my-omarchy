"""Read-only, bounded unified patches for dashboard selections."""
import re
import subprocess


def waiting(info, git):
    if not info['ahead']:
        return []
    raw = git('log','--max-count=200','--format=%H%x00%s',info['base']+'..'+info['head'])
    result = []
    for entry in raw.split(b'\n'):
        if entry:
            oid,_,subject = entry.partition(b'\0')
            result.append(dict(id=oid.decode(),label=subject.decode('utf8','replace')[:160] or oid[:10].decode()))
    return result


def patch(root, env, args, no_index=False):
    cmd=['git','-C',root,*args]
    with subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
        data=proc.stdout.read(2_000_001)
        if len(data)>2_000_000:
            proc.kill()
            return None
        if proc.wait(timeout=10) not in ((0,1) if no_index else (0,)):
            raise ValueError('diff failed')
        return data.decode('utf-8','replace')


def parse(parts):
    files=[]
    budget=16000
    for section,raw in parts:
        if raw is None:
            return dict(error='large')
        current=None
        hunk=False
        for line in raw.split('\n'):
            if not line:
                continue
            budget-=1
            if budget<0 or len(line)>32000:
                return dict(error='large')
            if line.startswith('diff --git '):
                name=line[11:]
                if name.startswith('a/'):
                    name=name[2:(len(name)-1)//2]
                current=dict(path=name,section=section,lines=[],added=0,removed=0)
                files.append(current)
                hunk=False
                continue
            if current is None:
                continue
            if not hunk and line.startswith(('index ','--- ','+++ ')):
                continue
            left=right=None
            match=re.match(r'^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@',line)
            if match:
                old,new=map(int,match.groups())
                hunk=True
                kind='hunk'
            elif hunk and line[0] in ' +-':
                kind={'+':'added','-':'removed',' ':'context'}[line[0]]
                if kind!='added':
                    left=old
                    old+=1
                if kind!='removed':
                    right=new
                    new+=1
                if kind!='context':
                    current[kind]+=1
            else:
                kind='meta'
            current['lines'].append(dict(kind=kind,text=line,left=left,right=right))
    return dict(files=files)


def read(key, scan, git, root, env):
    info=scan()
    options=['--no-color','--no-ext-diff','--no-textconv','--no-renames','--unified=3',
             '--src-prefix=a/','--dst-prefix=b/']
    prefix=['-c','core.quotePath=false']
    parts=[]
    if key in info['rows']:
        row=info['rows'][key]
        title=row['label']
        commit=''
        paths=row['paths']
        if len(paths)>200:
            return dict(error='large')
        for path in paths:
            target=root/path
            if target.is_symlink() or target.resolve()!=target or (target.exists() and
                (not target.is_file() or target.stat().st_size>2_000_000)):
                return dict(error='large')
        # Use separate comparisons for partially staged edits, even when the
        # combined working copy would cancel the staged change.
        indexed=git('diff','--cached','--name-only','-z','--',*paths)
        if indexed:
            parts.append(('index',patch(root,env,prefix+['diff',*options,'--cached',info['head'],'--',*paths])))
        parts.append(('work',patch(root,env,prefix+['diff',*options,'--',*paths])))
        unknown=git('ls-files','--others','--exclude-standard','-z','--',*paths)
        for name in filter(None,unknown.split(b'\0')):
            path=name.decode()
            if path not in paths:
                return dict(error='stale')
            parts.append(('work',patch(root,env,prefix+['diff','--no-index',*options,'--','/dev/null',path],True)))
            if sum(len(part or '') for _,part in parts)>2_000_000:
                return dict(error='large')
        if key not in scan()['rows']:
            return dict(error='stale')
    else:
        selected=next((r for r in waiting(info,git) if r['id']==key),None)
        if not selected:
            return dict(error='stale')
        commit=key
        title=selected['label']
        parts.append(('commit',patch(root,env,prefix+['show','--format=','--root',
                                                       '--diff-merges=first-parent',*options,key,'--'])))
    return dict(schema_version=1,title=title,commit=commit,**parse(parts))
